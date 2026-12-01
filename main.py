"""Ponto de entrada CLI e orquestração do pipeline BuscaEmprego."""

import argparse
from concurrent.futures import ThreadPoolExecutor, as_completed
import logging
from typing import Any, Dict, List, Optional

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
from src.services.freelance_service import DEFAULT_FREELANCE_TERMS, FreelanceSearchService
from src.utils import load_env

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
    datefmt="%H:%M:%S",
)
logger = logging.getLogger("BuscaEmprego")


def _coletar_de_fonte(
    coletor: Any,
    termos_ti: List[str],
    termos_geral: List[str],
    termos_completos: List[str],
    termos_customizados: Optional[List[str]],
    limite_por_termo: int,
) -> List[VagaRaw]:
    """Executa a coleta de um único coletor aplicando regras específicas de cota/localização."""
    logger.info("Consultando fonte '%s'...", coletor.nome_fonte)
    if coletor.nome_fonte == "adzuna":
        if termos_customizados:
            return coletor.coletar(termos=termos_customizados, limite_por_termo=limite_por_termo)
        adzuna_ti = ["banco de dados", "analista de dados", "estagio ti", "estagio dados"]
        adzuna_geral = ["telemarketing", "operador de atendimento"]
        logger.info("Adzuna (cota protegida): 6 chamadas consolidadas %s (RJ: %s)", adzuna_ti, adzuna_geral)
        novas_geral = coletor.coletar(termos=adzuna_geral, limite_por_termo=limite_por_termo, where="Rio de Janeiro")
        novas_ti = coletor.coletar(termos=adzuna_ti, limite_por_termo=limite_por_termo)
        return novas_geral + novas_ti

    if coletor.nome_fonte == "jooble":
        if termos_customizados:
            return coletor.coletar(termos=termos_customizados, limite_por_termo=limite_por_termo)
        jooble_ti = ["banco de dados", "analista de dados", "estagio ti", "estagio dados"]
        jooble_geral = ["telemarketing", "operador de atendimento"]
        novas_geral = coletor.coletar(termos=jooble_geral, limite_por_termo=limite_por_termo, location="Rio de Janeiro")
        novas_ti = coletor.coletar(termos=jooble_ti, limite_por_termo=limite_por_termo, location="Brasil")
        return novas_geral + novas_ti

    if coletor.nome_fonte == "google_jobs":
        if termos_customizados:
            return coletor.coletar(termos=termos_customizados, limite_por_termo=limite_por_termo)
        gj_ti = ["banco de dados", "analista de dados", "estagio dados"]
        gj_geral = ["telemarketing", "operador de atendimento"]
        novas_geral = coletor.coletar(termos=gj_geral, limite_por_termo=limite_por_termo, location="Rio de Janeiro, Brazil")
        novas_ti = coletor.coletar(termos=gj_ti, limite_por_termo=limite_por_termo, location="Brazil")
        return novas_geral + novas_ti

    return coletor.coletar(termos=termos_completos, limite_por_termo=limite_por_termo)


def executar_pipeline(
    config_path: str = "config/filtros.yaml",
    db_path: str = "vagas.db",
    termos_customizados: Optional[List[str]] = None,
    limite_por_termo: int = 50,
    max_paginas_gupy: int = 3,
    dry_run: bool = False,
    incluir_adzuna: bool = True,
    incluir_google_jobs: bool = True,
    incluir_jooble: bool = True,
    gerar_relatorio: bool = True,
    db: Optional[DatabaseManager] = None,
    max_workers: int = 4,
):
    """Executa o pipeline completo de empregos: Coleta paralela -> Filtros -> Lote no Banco -> Relatório."""
    logger.info("=== Iniciando BuscaEmprego Pipeline ===")

    load_env()
    engine = FilterEngine(config_path=config_path)
    db_mgr = db or DatabaseManager(db_path=db_path)

    if termos_customizados:
        termos_ti = termos_customizados
        termos_geral = []
    else:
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

    coletores: List[Any] = [
        GupyCollector(max_paginas=max_paginas_gupy),
        GitHubJobsCollector(),
        RemotiveCollector(),
    ]
    if incluir_adzuna:
        coletores.append(AdzunaCollector())
    if incluir_jooble:
        coletores.append(JoobleCollector())
    if incluir_google_jobs:
        coletores.append(GoogleJobsCollector())

    resultados_por_fonte: Dict[str, List[VagaRaw]] = {c.nome_fonte: [] for c in coletores}
    if len(coletores) <= 1 or max_workers <= 1:
        for coletor in coletores:
            try:
                resultados_por_fonte[coletor.nome_fonte] = _coletar_de_fonte(
                    coletor, termos_ti, termos_geral, termos_completos, termos_customizados, limite_por_termo
                )
            except Exception as exc:
                logger.error("Falha na fonte '%s': %s", coletor.nome_fonte, exc)
    else:
        workers = min(max_workers, len(coletores))
        with ThreadPoolExecutor(max_workers=workers) as executor:
            future_map = {
                executor.submit(
                    _coletar_de_fonte,
                    coletor,
                    termos_ti,
                    termos_geral,
                    termos_completos,
                    termos_customizados,
                    limite_por_termo,
                ): coletor.nome_fonte
                for coletor in coletores
            }
            for future in as_completed(future_map):
                nome_fonte = future_map[future]
                try:
                    resultados_por_fonte[nome_fonte] = future.result()
                except Exception as exc:
                    logger.error("Falha na fonte '%s': %s", nome_fonte, exc)

    vagas_brutas: List[VagaRaw] = []
    for coletor in coletores:
        novas_brutas = resultados_por_fonte[coletor.nome_fonte]
        logger.info("Fonte '%s' retornou %d vagas.", coletor.nome_fonte, len(novas_brutas))
        vagas_brutas.extend(novas_brutas)

    logger.info("Total acumulado de vagas brutas coletadas: %d", len(vagas_brutas))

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

    if dry_run:
        logger.info("[DRY-RUN] Simulação concluída com sucesso (sem alterações no banco).")
        print("\n" + "=" * 60)
        print(f"🔍 [DRY-RUN] {len(novas_aprovadas)} vagas aprovadas pelo motor de filtros:")
        for idx, v in enumerate(novas_aprovadas[:15], 1):
            prioridade_icone = "🎯 [P1: TI/Dados]" if v.prioridade == 1 else "💼 [P2: Geral]"
            print(f" {idx}. {prioridade_icone} {v.titulo} ({v.empresa}) - {v.localizacao} [{v.modalidade}]")
        if len(novas_aprovadas) > 15:
            print(f" ... e mais {len(novas_aprovadas) - 15} vagas aprovadas!")
        print("=" * 60 + "\n")
        return novas_aprovadas

    res_lote = db_mgr.salvar_vagas_lote(vagas_processadas)
    novas_inseridas = res_lote["novas_inseridas"]
    logger.info("Banco de dados atualizado: %d novas vagas registradas.", novas_inseridas)

    todas_novas = db_mgr.listar_vagas(status="NOVA", tipo_oportunidade="EMPREGO")
    if gerar_relatorio:
        report_gen = ReportGenerator(output_dir="relatorios")
        caminho_relatorio = report_gen.gerar_relatorio(todas_novas)
        logger.info("Relatório gerado com sucesso: %s", caminho_relatorio)
        print("\n" + "=" * 50)
        print("🎉 Pipeline finalizado com sucesso!")
        print(f"📄 Relatório disponível em: {caminho_relatorio}")
        print(f"⭐ Novas vagas no radar hoje: {novas_inseridas}")
        print("=" * 50 + "\n")

    return todas_novas


def executar_freelance(
    db_path: str = "vagas.db",
    termos_customizados: Optional[List[str]] = None,
    limite_por_termo: int = 20,
    dry_run: bool = False,
    db: Optional[DatabaseManager] = None,
):
    """Executa busca freelance sob demanda nas fontes abertas sem rodar o pipeline de empregos."""
    load_env()
    db_mgr = db or DatabaseManager(db_path=db_path)
    service = FreelanceSearchService(db=db_mgr)
    termos = termos_customizados or list(DEFAULT_FREELANCE_TERMS)

    logger.info("=== Iniciando Busca Freelance Sob Demanda: %s ===", termos)
    res = service.buscar_sob_demanda(
        termos=termos,
        limite_por_termo=limite_por_termo,
        dry_run=dry_run,
    )

    print("\n" + "=" * 55)
    print("🛠️ Busca Freelance finalizada!")
    print(f"🌐 Fontes consultadas: {', '.join(res['fontes_consultadas'])}")
    print(
        f"📦 Coletadas: {res['coletadas']} | "
        f"🆕 Novas salvas: {res['novas_salvas']} | "
        f"♻️ Duplicadas: {res['duplicadas']} | "
        f"⌛ Expiradas: {res['expiradas']}"
    )
    if res["erros_por_fonte"]:
        print(f"⚠️ Erros por fonte: {res['erros_por_fonte']}")
    print("=" * 55 + "\n")
    return res


def _parse_cli_termos(termos_repetidos: Optional[List[str]] = None, termos_csv: Optional[str] = None) -> List[str]:
    """Combina argumentos `--termo` repetidos e `--termos` separados por vírgula."""
    combinados: List[str] = []
    for item in termos_repetidos or []:
        for parte in item.split(","):
            if parte.strip():
                combinados.append(parte.strip())
    if termos_csv:
        for parte in termos_csv.split(","):
            if parte.strip():
                combinados.append(parte.strip())
    return list(dict.fromkeys(combinados))


def main():
    parser = argparse.ArgumentParser(description="BuscaEmprego - Automação pessoal de busca e triagem de vagas")
    parser.add_argument("--config", default="config/filtros.yaml", help="Caminho do arquivo de configuração de filtros")
    parser.add_argument("--db", default="vagas.db", help="Caminho do arquivo de banco de dados SQLite/PostgreSQL")
    parser.add_argument("--termo", action="append", dest="termos", help="Termo de pesquisa específico (pode repetir: --termo sql --termo dba)")
    parser.add_argument("--termos", dest="termos_csv", help="Lista de termos separados por vírgula (ex: 'python, scraping, automação')")
    parser.add_argument("--freelance", action="store_true", help="Executa coleta sob demanda nas plataformas freelance (99Freelas, Freelancer.com, Reddit, Himalayas)")
    parser.add_argument("--limite", type=int, default=50, help="Limite de vagas por termo em cada fonte")
    parser.add_argument("--paginas-gupy", type=int, default=3, help="Número de páginas para varrer na Gupy")
    parser.add_argument("--dry-run", action="store_true", help="Executa a coleta e filtragem sem salvar no banco ou gerar arquivo")

    args = parser.parse_args()
    termos_combinados = _parse_cli_termos(args.termos, args.termos_csv)

    if args.freelance:
        executar_freelance(
            db_path=args.db,
            termos_customizados=termos_combinados or None,
            limite_por_termo=args.limite,
            dry_run=args.dry_run,
        )
        return

    executar_pipeline(
        config_path=args.config,
        db_path=args.db,
        termos_customizados=termos_combinados or None,
        limite_por_termo=args.limite,
        max_paginas_gupy=args.paginas_gupy,
        dry_run=args.dry_run,
    )


if __name__ == "__main__":
    main()
