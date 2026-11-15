"""Serviço de busca sob demanda desacoplado da interface e do pipeline diário."""

import logging
from typing import Any, Dict, List, Optional

from src.collectors.adzuna import AdzunaCollector
from src.collectors.github_jobs import GitHubJobsCollector
from src.collectors.google_jobs import GoogleJobsCollector
from src.collectors.gupy import GupyCollector
from src.collectors.jooble import JoobleCollector
from src.database import DatabaseManager
from src.models import Vaga, VagaRaw
from src.salary_parser import parse_salary
from src.utils import clean_job_description, generate_hash_uid, is_vaga_encerrada, sanitize_url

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
    ):
        self.db = db or DatabaseManager("vagas.db")
        self.gupy = gupy_collector or GupyCollector(max_paginas=2)
        self.adzuna = adzuna_collector
        self.jooble = jooble_collector
        self.github = github_collector
        self.google_jobs = google_jobs_collector
        self.max_dias_publicacao = max_dias_publicacao

    def _converter_raw_para_vaga(self, raw: VagaRaw, categoria: str = "SOB_DEMANDA") -> Vaga:
        """Converte VagaRaw em Vaga normalizada pronta para persistência."""
        clean_url = sanitize_url(raw.link)
        hash_uid = generate_hash_uid(raw.empresa, raw.titulo, clean_url or raw.id_externo)
        sal_min, sal_max, sal_texto = parse_salary(
            raw.salario_bruto_texto,
            raw.salario_min,
            raw.salario_max,
        )

        # Atribui prioridade 1 se o cargo parecer de TI/Dados, senão 2
        titulo_l = (raw.titulo or "").lower()
        is_ti = any(
            k in titulo_l
            for k in ["dados", "banco de dados", "sql", "dba", "ti", "desenvolvedor", "programador", "software", "bi", "analytics", "python", "java", "qa", "devops", "cloud"]
        )
        prioridade = 1 if is_ti else 2

        return Vaga(
            hash_uid=hash_uid,
            titulo=raw.titulo,
            empresa=raw.empresa,
            localizacao=raw.localizacao,
            modalidade=raw.modalidade,
            salario_min=sal_min,
            salario_max=sal_max,
            salario_texto=sal_texto,
            categoria=categoria,
            prioridade=prioridade,
            link=clean_url or raw.link,
            fonte=raw.fonte,
            descricao=clean_job_description(raw.descricao),
            data_publicacao=raw.data_publicacao,
            status="NOVA",
            motivo_descarte=None,
            atributos_extras=raw.atributos_extras,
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
        Executa busca sob demanda nos coletores habilitados, deduplica e salva em vagas.db.
        Por padrão utiliza apenas fontes gratuitas sem cota restrita (Gupy).
        Adzuna permanece desativada a menos que use_adzuna=True seja explicitamente informado.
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

        vagas_brutas: List[VagaRaw] = []
        fontes_consultadas: List[str] = []

        if use_gupy:
            fontes_consultadas.append("gupy")
            vagas_brutas.extend(
                self.gupy.coletar(
                    termos=termos_limpos,
                    limite_por_termo=limite_por_termo,
                    city=loc_filtrada,
                    workplace_type=workplace,
                )
            )

        if use_jooble:
            if self.jooble is None:
                self.jooble = JoobleCollector()
            fontes_consultadas.append("jooble")
            vagas_brutas.extend(
                self.jooble.coletar(
                    termos=termos_limpos,
                    limite_por_termo=limite_por_termo,
                    location=loc_filtrada or "Brasil",
                )
            )

        if use_github:
            if self.github is None:
                self.github = GitHubJobsCollector()
            fontes_consultadas.append("github_brasil")
            vagas_brutas.extend(
                self.github.coletar(
                    termos=termos_limpos,
                    limite_por_termo=limite_por_termo,
                )
            )

        if use_google_jobs:
            if self.google_jobs is None:
                self.google_jobs = GoogleJobsCollector()
            fontes_consultadas.append("google_jobs")
            gj_loc = f"{loc_filtrada}, Brazil" if loc_filtrada else "Brazil"
            vagas_brutas.extend(
                self.google_jobs.coletar(
                    termos=termos_limpos,
                    limite_por_termo=limite_por_termo,
                    location=gj_loc,
                )
            )

        if use_adzuna:
            if self.adzuna is None:
                self.adzuna = AdzunaCollector()
            fontes_consultadas.append("adzuna")
            vagas_brutas.extend(
                self.adzuna.coletar(
                    termos=termos_limpos,
                    limite_por_termo=limite_por_termo,
                    where=loc_filtrada,
                )
            )

        vagas_convertidas: List[Vaga] = []
        novas_salvas = 0
        duplicadas = 0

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
            # Se modalidade específica foi pedida e fonte não filtrou na API (ex: Adzuna/Jooble)
            if modalidade and modalidade not in ("Todas", "QUALQUER") and raw.modalidade != modalidade:
                continue
            vaga = self._converter_raw_para_vaga(raw, categoria=categoria)
            vagas_convertidas.append(vaga)
            if self.db.salvar_vaga(vaga):
                novas_salvas += 1
            else:
                duplicadas += 1

        return {
            "coletadas": len(vagas_convertidas),
            "novas_salvas": novas_salvas,
            "duplicadas": duplicadas,
            "fontes_consultadas": fontes_consultadas,
            "vagas": vagas_convertidas,
        }
