"""Serviço de busca sob demanda desacoplado da interface e do pipeline diário."""

from concurrent.futures import ThreadPoolExecutor, as_completed
import logging
from typing import Any, Callable, Dict, List, Optional, Tuple

from src.collectors.adzuna import AdzunaCollector
from src.collectors.github_jobs import GitHubJobsCollector
from src.collectors.google_jobs import GoogleJobsCollector
from src.collectors.gupy import GupyCollector
from src.collectors.jooble import JoobleCollector
from src.database import DatabaseManager
from src.models import Vaga, VagaRaw
from src.utils import convert_raw_to_vaga, is_vaga_encerrada

logger = logging.getLogger(__name__)

WORKPLACE_MAP = {
    "REMOTO": "remote",
    "HIBRIDO": "hybrid",
    "PRESENCIAL": "on-site",
}


class SearchService:
    """Orquestrador de buscas sob demanda acionadas pela interface gráfica."""

    def __init__(
        self,
        db: Optional[DatabaseManager] = None,
        gupy_collector: Optional[GupyCollector] = None,
        adzuna_collector: Optional[AdzunaCollector] = None,
        jooble_collector: Optional[JoobleCollector] = None,
        github_collector: Optional[GitHubJobsCollector] = None,
        google_jobs_collector: Optional[GoogleJobsCollector] = None,
        max_dias_publicacao: Optional[int] = 60,
        max_workers: int = 4,
    ):
        self.db = db or DatabaseManager("vagas.db")
        self.gupy = gupy_collector or GupyCollector(max_paginas=2)
        self.adzuna = adzuna_collector
        self.jooble = jooble_collector
        self.github = github_collector
        self.google_jobs = google_jobs_collector
        self.max_dias_publicacao = max_dias_publicacao
        self.max_workers = max_workers

    def _converter_raw_para_vaga(self, raw: VagaRaw, categoria: str = "SOB_DEMANDA") -> Vaga:
        """Converte VagaRaw em Vaga normalizada pronta para persistência."""
        titulo_l = (raw.titulo or "").lower()
        is_ti = any(
            k in titulo_l
            for k in [
                "dados", "banco de dados", "sql", "dba", "ti", "desenvolvedor",
                "programador", "software", "bi", "analytics", "python", "java",
                "qa", "devops", "cloud",
            ]
        )
        prioridade = 1 if is_ti else 2
        return convert_raw_to_vaga(
            raw,
            categoria=categoria,
            prioridade=prioridade,
            status="NOVA",
            motivo_descarte=None,
            clean_description=True,
        )

    def buscar_sob_demanda(
        self,
        termos: List[str],
        localizacao: Optional[str] = None,
        modalidade: Optional[str] = None,
        categoria: str = "SOB_DEMANDA",
        use_gupy: bool = True,
        use_adzuna: bool = False,
        use_jooble: bool = False,
        use_github: bool = False,
        use_google_jobs: bool = False,
        limite_por_termo: int = 30,
    ) -> Dict[str, Any]:
        """
        Executa busca sob demanda nos coletores habilitados em paralelo, deduplica e salva em lote.
        Por padrão utiliza apenas fontes gratuitas sem cota restrita (Gupy).
        """
        termos_limpos = [t.strip() for t in termos if t and t.strip()]
        if not termos_limpos:
            return {
                "coletadas": 0,
                "novas_salvas": 0,
                "duplicadas": 0,
                "fontes_consultadas": [],
                "vagas": [],
            }

        loc_filtrada = localizacao.strip() if localizacao and localizacao.strip() not in ("", "Todas", "Brasil") else None
        workplace = WORKPLACE_MAP.get((modalidade or "").upper())

        tarefas: List[Tuple[str, Callable[[], List[VagaRaw]]]] = []
        if use_gupy:
            tarefas.append((
                "gupy",
                lambda: self.gupy.coletar(
                    termos=termos_limpos,
                    limite_por_termo=limite_por_termo,
                    city=loc_filtrada,
                    workplace_type=workplace,
                ),
            ))
        if use_jooble:
            if self.jooble is None:
                self.jooble = JoobleCollector()
            tarefas.append((
                "jooble",
                lambda: self.jooble.coletar(
                    termos=termos_limpos,
                    limite_por_termo=limite_por_termo,
                    location=loc_filtrada or "Brasil",
                ),
            ))
        if use_github:
            if self.github is None:
                self.github = GitHubJobsCollector()
            tarefas.append((
                "github_brasil",
                lambda: self.github.coletar(
                    termos=termos_limpos,
                    limite_por_termo=limite_por_termo,
                ),
            ))
        if use_google_jobs:
            if self.google_jobs is None:
                self.google_jobs = GoogleJobsCollector()
            gj_loc = f"{loc_filtrada}, Brazil" if loc_filtrada else "Brazil"
            tarefas.append((
                "google_jobs",
                lambda: self.google_jobs.coletar(
                    termos=termos_limpos,
                    limite_por_termo=limite_por_termo,
                    location=gj_loc,
                ),
            ))
        if use_adzuna:
            if self.adzuna is None:
                self.adzuna = AdzunaCollector()
            tarefas.append((
                "adzuna",
                lambda: self.adzuna.coletar(
                    termos=termos_limpos,
                    limite_por_termo=limite_por_termo,
                    where=loc_filtrada,
                ),
            ))

        fontes_consultadas = [nome for nome, _ in tarefas]
        resultados_por_fonte: Dict[str, List[VagaRaw]] = {nome: [] for nome in fontes_consultadas}

        if len(tarefas) <= 1 or self.max_workers <= 1:
            for nome, fn in tarefas:
                try:
                    resultados_por_fonte[nome] = fn()
                except Exception as exc:
                    logger.error("SearchService: Falha ao consultar '%s': %s", nome, exc)
        else:
            workers = min(self.max_workers, len(tarefas))
            with ThreadPoolExecutor(max_workers=workers) as executor:
                future_map = {executor.submit(fn): nome for nome, fn in tarefas}
                for future in as_completed(future_map):
                    nome = future_map[future]
                    try:
                        resultados_por_fonte[nome] = future.result()
                    except Exception as exc:
                        logger.error("SearchService: Falha ao consultar '%s': %s", nome, exc)

        vagas_brutas: List[VagaRaw] = []
        for nome in fontes_consultadas:
            vagas_brutas.extend(resultados_por_fonte[nome])

        vagas_convertidas: List[Vaga] = []
        for raw in vagas_brutas:
            encerrada, _ = is_vaga_encerrada(
                titulo=raw.titulo,
                descricao=raw.descricao,
                data_publicacao=raw.data_publicacao,
                atributos_extras=raw.atributos_extras,
                max_dias_publicacao=self.max_dias_publicacao,
            )
            if encerrada:
                continue
            if modalidade and modalidade not in ("Todas", "QUALQUER") and raw.modalidade != modalidade:
                continue
            vagas_convertidas.append(self._converter_raw_para_vaga(raw, categoria=categoria))

        res_lote = self.db.salvar_vagas_lote(vagas_convertidas)
        return {
            "coletadas": len(vagas_convertidas),
            "novas_salvas": res_lote["inseridas"],
            "duplicadas": res_lote["duplicadas"],
            "fontes_consultadas": fontes_consultadas,
            "vagas": vagas_convertidas,
        }
