"""Coletor para projetos freelance públicos da API do Freelancer.com."""

from datetime import datetime, timezone
import logging
import os
from typing import Any, Dict, List, Optional

import httpx

from src.collectors.base import BaseCollector
from src.models import VagaRaw
from src.utils import clean_job_description, sanitize_url

logger = logging.getLogger(__name__)

FREELANCER_API_URL = "https://www.freelancer.com/api/projects/0.1/projects/active/"


def _format_freelancer_budget(project: Dict[str, Any]) -> tuple[Optional[float], Optional[float], Optional[str]]:
    """Formata faixa de orçamento do Freelancer.com preservando moeda e modalidade (Fixo ou /h)."""
    budget = project.get("budget") or {}
    currency = project.get("currency") or {}
    currency_code = (currency.get("code") or "USD").upper()
    ptype = (project.get("type") or "fixed").lower()

    raw_min = budget.get("minimum")
    raw_max = budget.get("maximum")
    b_min = float(raw_min) if isinstance(raw_min, (int, float)) and raw_min > 0 else None
    b_max = float(raw_max) if isinstance(raw_max, (int, float)) and raw_max > 0 else None

    if b_min is None and b_max is None:
        return None, None, None

    def _fmt_num(val: float) -> str:
        return f"{int(val)}" if val.is_integer() else f"{val:.2f}"

    if b_min is not None and b_max is not None and b_min != b_max:
        faixa = f"{currency_code} {_fmt_num(b_min)} - {_fmt_num(b_max)}"
    else:
        unico = b_min if b_min is not None else b_max
        faixa = f"{currency_code} {_fmt_num(unico)}"  # type: ignore[arg-type]

    sufixo = " /h" if ptype == "hourly" else " (Fixo)"
    return b_min, b_max, f"{faixa}{sufixo}"


class FreelancerCollector(BaseCollector):
    """Coletor de projetos ativos na API pública do Freelancer.com."""

    def __init__(
        self,
        client: Optional[httpx.Client] = None,
        oauth_token: Optional[str] = None,
        max_dias_publicacao: Optional[int] = 14,
    ):
        super().__init__(nome_fonte="freelancer", max_dias_publicacao=max_dias_publicacao)
        self.oauth_token = oauth_token or os.environ.get("FREELANCER_OAUTH_TOKEN")
        headers = {
            "User-Agent": "BuscaEmprego-Freelance/1.0",
            "Accept": "application/json",
        }
        if self.oauth_token:
            headers["Authorization"] = f"Bearer {self.oauth_token}"

        self.client = client or httpx.Client(timeout=15.0, headers=headers)

    def coletar(self, termos: List[str], limite_por_termo: int = 15) -> List[VagaRaw]:
        vagas_coletadas: List[VagaRaw] = []
        ids_vistos: set[str] = set()

        for termo in termos:
            termo_limpo = (termo or "").strip()
            if not termo_limpo:
                continue
            try:
                params = {
                    "query": termo_limpo,
                    "limit": limite_por_termo,
                    "full_description": "true",
                }
                response = self.client.get(FREELANCER_API_URL, params=params)
                if response.status_code != 200:
                    logger.warning("Freelancer.com: Falha na consulta para '%s': status %d", termo_limpo, response.status_code)
                    continue

                payload = response.json() or {}
                projects = (payload.get("result") or {}).get("projects") or []

                for proj in projects[:limite_por_termo]:
                    proj_id = str(proj.get("id") or "").strip()
                    if not proj_id or proj_id in ids_vistos:
                        continue
                    ids_vistos.add(proj_id)

                    titulo = (proj.get("title") or "").strip()
                    if not titulo:
                        continue

                    seo_url = (proj.get("seo_url") or "").lstrip("/")
                    raw_link = (
                        f"https://www.freelancer.com/projects/{seo_url}"
                        if seo_url
                        else f"https://www.freelancer.com/projects/{proj_id}"
                    )
                    link = sanitize_url(raw_link)

                    submit_ts = proj.get("submitdate")
                    data_pub = None
                    if isinstance(submit_ts, (int, float)) and submit_ts > 0:
                        data_pub = datetime.fromtimestamp(submit_ts, tz=timezone.utc).isoformat()

                    sal_min, sal_max, sal_texto = _format_freelancer_budget(proj)
                    descricao = clean_job_description(proj.get("description") or proj.get("preview_description"))
                    owner_id = proj.get("owner_id")
                    empresa = f"Cliente Freelancer.com (#{owner_id})" if owner_id else "Cliente Freelancer.com"

                    currency_code = ((proj.get("currency") or {}).get("code") or "USD").upper()
                    ptype = (proj.get("type") or "fixed").lower()

                    vaga_raw = VagaRaw(
                        fonte=self.nome_fonte,
                        id_externo=proj_id,
                        titulo=titulo,
                        empresa=empresa,
                        localizacao="Global (Remoto)",
                        modalidade="REMOTO",
                        salario_bruto_texto=sal_texto,
                        salario_min=sal_min,
                        salario_max=sal_max,
                        link=link,
                        descricao=descricao,
                        data_publicacao=data_pub,
                        tipo_oportunidade="FREELANCE",
                        atributos_extras={
                            "moeda": currency_code,
                            "tipo_projeto": ptype,
                            "status_api": proj.get("status"),
                            "bid_stats": proj.get("bid_stats") or {},
                            "termo_busca": termo_limpo,
                        },
                    )
                    if not self._esta_encerrada(vaga_raw):
                        vagas_coletadas.append(vaga_raw)

            except Exception as e:
                logger.error("Freelancer.com: Erro ao consultar termo '%s': %s", termo_limpo, e)

        return vagas_coletadas
