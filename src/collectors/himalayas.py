"""Coletor de contratos freelance e part-time remotos da API pública do Himalayas."""

from datetime import datetime, timezone
import logging
import re
from typing import Any, Dict, List, Optional

import httpx

from src.collectors.base import BaseCollector
from src.models import VagaRaw
from src.utils import clean_job_description, sanitize_url

logger = logging.getLogger(__name__)

HIMALAYAS_API_URL = "https://himalayas.app/jobs/api"

ALLOWED_EMPLOYMENT_TYPES = {"contractor", "part time", "part-time", "freelance", "contract"}
_COMPATIBLE_LOCATION_RE = re.compile(
    r"^(?:remote|worldwide|global|anywhere)$|\b(?:worldwide|global|anywhere|brazil|brasil|latam|latin\s+america|south\s+america|americas)\b",
    re.IGNORECASE,
)


def _timestamp_to_iso(value: Any) -> Optional[str]:
    """Converte timestamp Unix ou string ISO em ISO-8601 UTC."""
    if value is None:
        return None
    if isinstance(value, (int, float)) and value > 0:
        try:
            return datetime.fromtimestamp(float(value), tz=timezone.utc).isoformat()
        except (ValueError, OSError):
            return None
    if isinstance(value, str) and value.strip():
        return value.strip()
    return None


def _is_compatible_location(restrictions: Any) -> bool:
    """Valida se `locationRestrictions` permite atuação remota a partir do Brasil."""
    if not restrictions:
        return True
    if not isinstance(restrictions, list):
        return False
    limpas = [str(r).strip() for r in restrictions if str(r).strip()]
    if not limpas:
        return True
    return any(_COMPATIBLE_LOCATION_RE.search(loc) is not None for loc in limpas)


def _format_himalayas_salary(job: Dict[str, Any]) -> tuple[Optional[float], Optional[float], Optional[str]]:
    """Formata salário/taxa de contrato preservando moeda e período do Himalayas."""
    raw_min = job.get("minSalary")
    raw_max = job.get("maxSalary")
    s_min = float(raw_min) if isinstance(raw_min, (int, float)) and raw_min > 0 else None
    s_max = float(raw_max) if isinstance(raw_max, (int, float)) and raw_max > 0 else None
    if s_min is None and s_max is None:
        return None, None, None

    currency = (job.get("currency") or "USD").upper()
    period = (job.get("salaryPeriod") or "").lower()
    period_suffix = {
        "hourly": " /h",
        "hour": " /h",
        "monthly": " /mês",
        "month": " /mês",
        "yearly": " /ano",
        "annual": " /ano",
        "year": " /ano",
    }.get(period, f" ({period})" if period else "")

    def _fmt(v: float) -> str:
        return f"{int(v)}" if v.is_integer() else f"{v:.2f}"

    if s_min is not None and s_max is not None and s_min != s_max:
        texto = f"{currency} {_fmt(s_min)} - {_fmt(s_max)}{period_suffix}"
    else:
        val = s_min if s_min is not None else s_max
        texto = f"{currency} {_fmt(val)}{period_suffix}"  # type: ignore[arg-type]

    return s_min, s_max, texto


class HimalayasCollector(BaseCollector):
    """Coletor de contratos `Contractor` / `Part Time` da API do Himalayas."""

    def __init__(self, client: Optional[httpx.Client] = None, max_dias_publicacao: Optional[int] = 14):
        super().__init__(nome_fonte="himalayas", max_dias_publicacao=max_dias_publicacao)
        self.client = client or httpx.Client(
            timeout=15.0,
            follow_redirects=True,
            headers={"User-Agent": "BuscaEmprego-Freelance/1.0", "Accept": "application/json"},
        )

    def coletar(self, termos: List[str], limite_por_termo: int = 20) -> List[VagaRaw]:
        termos_norm = [t.strip().lower() for t in termos if t and t.strip()]
        vagas_coletadas: List[VagaRaw] = []
        ids_vistos: set[str] = set()
        api_limit = max(limite_por_termo * 2, 50)

        try:
            response = self.client.get(HIMALAYAS_API_URL, params={"limit": api_limit})
            if response.status_code != 200:
                logger.warning("Himalayas: Falha na consulta à API: status %d", response.status_code)
                return []

            jobs = (response.json() or {}).get("jobs") or []
        except Exception as e:
            logger.error("Himalayas: Erro ao consultar API: %s", e)
            return []

        for job in jobs:
            emp_type = str(job.get("employmentType") or "").strip().lower()
            if emp_type not in ALLOWED_EMPLOYMENT_TYPES:
                continue

            restrictions = job.get("locationRestrictions") or []
            if not _is_compatible_location(restrictions):
                continue

            titulo = (job.get("title") or "").strip()
            if not titulo:
                continue

            desc_limpa = clean_job_description(job.get("description") or job.get("excerpt"))
            categories = job.get("categories") or []
            tags = job.get("tags") or []

            if termos_norm:
                corpus = " ".join(
                    [titulo, desc_limpa or "", " ".join(map(str, categories)), " ".join(map(str, tags))]
                ).lower()
                if not any(termo in corpus for termo in termos_norm):
                    continue

            raw_link = (job.get("applicationLink") or job.get("guid") or "").strip()
            link = sanitize_url(raw_link)
            if not link:
                continue

            job_id = str(job.get("guid") or link)
            if job_id in ids_vistos:
                continue

            sal_min, sal_max, sal_texto = _format_himalayas_salary(job)
            loc_str = ", ".join(map(str, restrictions)) if restrictions else "Remoto (Worldwide)"
            expiry_iso = _timestamp_to_iso(job.get("expiryDate"))
            pub_iso = _timestamp_to_iso(job.get("pubDate"))

            extras: Dict[str, Any] = {
                "employmentType": job.get("employmentType"),
                "locationRestrictions": restrictions,
                "categories": categories,
                "seniority": job.get("seniority"),
            }
            if expiry_iso:
                extras["expires_at"] = expiry_iso

            vaga_raw = VagaRaw(
                fonte=self.nome_fonte,
                id_externo=job_id,
                titulo=titulo,
                empresa=(job.get("companyName") or "Empresa Confidencial").strip(),
                localizacao=loc_str,
                modalidade="REMOTO",
                salario_bruto_texto=sal_texto,
                salario_min=sal_min,
                salario_max=sal_max,
                link=link,
                descricao=desc_limpa,
                data_publicacao=pub_iso,
                tipo_oportunidade="FREELANCE",
                atributos_extras=extras,
            )
            if not self._esta_encerrada(vaga_raw):
                ids_vistos.add(job_id)
                vagas_coletadas.append(vaga_raw)

        return vagas_coletadas
