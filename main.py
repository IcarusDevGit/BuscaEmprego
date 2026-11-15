"""Ponto de entrada CLI para o sistema BuscaEmprego."""

import argparse
import logging
from typing import List

from src.collectors.adzuna import AdzunaCollector
from src.collectors.github_jobs import GitHubJobsCollector
from src.collectors.google_jobs import GoogleJobsCollector
from src.collectors.gupy import GupyCollector
from src.collectors.jooble import JoobleCollector
from src.collectors.remotive import RemotiveCollector
from src.database import DatabaseManager
from src.filter_engine import FilterEngine
from src.models import Vaga, VagaRaw
from src.report_generator import ReportGenerator
from src.utils import load_env

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
    datefmt="%H:%M:%S"
)
logger = logging.getLogger("BuscaEmprego")


def executar_pipeline(
    config_path: str = "config/filtros.yaml",
    db_path: str = "vagas.db",
    termos_customizados: List[str] = None,
    limite_por_termo: int = 50,
    max_paginas_gupy: int = 3,
    dry_run: bool = False
):
    """Executa o pipeline completo: Coleta -> Filtros -> Banco -> Relatório."""
    logger.info("=== Iniciando BuscaEmprego Pipeline ===")

    # 1. Carregar variáveis de ambiente e inicializar componentes
    load_env()
    engine = FilterEngine(config_path=config_path)
    db = DatabaseManager(db_path=db_path)
    report_gen = ReportGenerator(output_dir="relatorios")

    # 2. Definir termos de pesquisa segmentados
    if termos_customizados:
        termos_ti = termos_customizados
        termos_geral = []
    else:
        # Prioriza termos de entrada em dados, estágios e TI
        termos_ti = [
            t for t in engine.termos_ti
            if any(k in t for k in ["estágio", "estagio", "banco de dados", "sql", "analista de dados", "engenharia de dados", "dba"])
        ]
        if not termos_ti:
            termos_ti = engine.termos_ti[:6] if engine.termos_ti else ["banco de dados", "sql"]

        termos_geral = engine.termos_geral[:4] if engine.termos_geral else [
            "operador de telemarketing", "telemarketing", "operador de atendimento"
        ]

    termos_completos = list(dict.fromkeys(termos_ti + termos_geral))
    logger.info("Termos de busca de TI (P1): %s", termos_ti)
    logger.info("Termos de busca Geral/Telemarketing (P2): %s", termos_geral)

    # 3. Executar coletores ativos
    coletores = [
        GupyCollector(max_paginas=max_paginas_gupy),
        GitHubJobsCollector(),
        RemotiveCollector(),
        AdzunaCollector(),
        JoobleCollector(),
        GoogleJobsCollector()
    ]

    vagas_brutas: List[VagaRaw] = []
    for coletor in coletores:
        logger.info("Consultando fonte '%s'...", coletor.nome_fonte)
        if coletor.nome_fonte == "adzuna":
            # Para proteger a cota gratuita (limite de 25 chamadas de teste),
            # selecionamos os termos mais amplos e consolidados: 4 para TI e 2 para Geral Rio (apenas 6 chamadas)
            if termos_customizados:
                novas_brutas = coletor.coletar(termos=termos_customizados, limite_por_termo=limite_por_termo)
            else:
                adzuna_ti = ["banco de dados", "analista de dados", "estagio ti", "estagio dados"]
                adzuna_geral = ["telemarketing", "operador de atendimento"]
                logger.info("Adzuna (cota protegida): 6 chamadas consolidadas %s (RJ: %s)", adzuna_ti, adzuna_geral)
                novas_geral = coletor.coletar(termos=adzuna_geral, limite_por_termo=limite_por_termo, where="Rio de Janeiro")
                novas_ti = coletor.coletar(termos=adzuna_ti, limite_por_termo=limite_por_termo)
                novas_brutas = novas_geral + novas_ti
        elif coletor.nome_fonte == "jooble":
            if termos_customizados:
                novas_brutas = coletor.coletar(termos=termos_customizados, limite_por_termo=limite_por_termo)
            else:
                jooble_ti = ["banco de dados", "analista de dados", "estagio ti", "estagio dados"]
                jooble_geral = ["telemarketing", "operador de atendimento"]
                novas_geral = coletor.coletar(termos=jooble_geral, limite_por_termo=limite_por_termo, location="Rio de Janeiro")
                novas_ti = coletor.coletar(termos=jooble_ti, limite_por_termo=limite_por_termo, location="Brasil")
                novas_brutas = novas_geral + novas_ti
        elif coletor.nome_fonte == "google_jobs":
            if termos_customizados:
                novas_brutas = coletor.coletar(termos=termos_customizados, limite_por_termo=limite_por_termo)
            else:
                gj_ti = ["banco de dados", "analista de dados", "estagio dados"]
                gj_geral = ["telemarketing", "operador de atendimento"]
                novas_geral = coletor.coletar(termos=gj_geral, limite_por_termo=limite_por_termo, location="Rio de Janeiro, Brazil")
                novas_ti = coletor.coletar(termos=gj_ti, limite_por_termo=limite_por_termo, location="Brazil")
                novas_brutas = novas_geral + novas_ti
        else:
            novas_brutas = coletor.coletar(termos=termos_completos, limite_por_termo=limite_por_termo)

        logger.info("Fonte '%s' retornou %d vagas.", coletor.nome_fonte, len(novas_brutas))
        vagas_brutas.extend(novas_brutas)

    logger.info("Total acumulado de vagas brutas coletadas: %d", len(vagas_brutas))

    # 4. Avaliar com o motor de filtros
    vagas_processadas: List[Vaga] = []
    novas_aprovadas: List[Vaga] = []
    descartadas_count = 0

    for raw in vagas_brutas:
        vaga = engine.avaliar(raw)
        vagas_processadas.append(vaga)
        if vaga.status == "NOVA":
            novas_aprovadas.append(vaga)
        else:
            descartadas_count += 1

    logger.info("Triagem concluída: %d aprovadas (NOVA), %d descartadas.", len(novas_aprovadas), descartadas_count)

    # 5. Persistência e Relatório
    if dry_run:
        logger.info("[DRY-RUN] Simulação concluída com sucesso (sem alterações no banco).")
        print("\n" + "="*60)
        print(f"🔍 [DRY-RUN] {len(novas_aprovadas)} vagas aprovadas pelo motor de filtros:")
        for idx, v in enumerate(novas_aprovadas[:15], 1):
            prioridade_icone = "🎯 [P1: TI/Dados]" if v.prioridade == 1 else "💼 [P2: Geral]"
            print(f" {idx}. {prioridade_icone} {v.titulo} ({v.empresa}) - {v.localizacao} [{v.modalidade}]")
        if len(novas_aprovadas) > 15:
            print(f" ... e mais {len(novas_aprovadas) - 15} vagas aprovadas!")
        print("="*60 + "\n")
        return novas_aprovadas

    novas_inseridas = 0
    for vaga in vagas_processadas:
        inserido = db.salvar_vaga(vaga)
        if inserido and vaga.status == "NOVA":
            novas_inseridas += 1

    logger.info("Banco de dados atualizado: %d novas vagas registradas.", novas_inseridas)

    # Buscar todas as vagas com status NOVA para compor o relatório diário
    todas_novas = db.listar_vagas(status="NOVA")
    caminho_relatorio = report_gen.gerar_relatorio(todas_novas)
    logger.info("Relatório gerado com sucesso: %s", caminho_relatorio)

    print("\n" + "="*50)
    print(f"🎉 Pipeline finalizado com sucesso!")
    print(f"📄 Relatório disponível em: {caminho_relatorio}")
    print(f"⭐ Novas vagas no radar hoje: {novas_inseridas}")
    print("="*50 + "\n")

    return todas_novas


def main():
    parser = argparse.ArgumentParser(description="BuscaEmprego - Automação pessoal de busca e triagem de vagas")
    parser.add_argument("--config", default="config/filtros.yaml", help="Caminho do arquivo de configuração de filtros")
    parser.add_argument("--db", default="vagas.db", help="Caminho do arquivo de banco de dados SQLite/Turso")
    parser.add_argument("--termo", action="append", dest="termos", help="Termo de pesquisa específico (pode repetir: --termo sql --termo dba)")
    parser.add_argument("--limite", type=int, default=50, help="Limite de vagas por termo em cada fonte")
    parser.add_argument("--paginas-gupy", type=int, default=3, help="Número de páginas para varrer na Gupy")
    parser.add_argument("--dry-run", action="store_true", help="Executa a coleta e filtragem sem salvar no banco ou gerar arquivo")

    args = parser.parse_args()

    executar_pipeline(
        config_path=args.config,
        db_path=args.db,
        termos_customizados=args.termos,
        limite_por_termo=args.limite,
        max_paginas_gupy=args.paginas_gupy,
        dry_run=args.dry_run
    )


if __name__ == "__main__":
    main()
