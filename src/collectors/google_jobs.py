"""Coletor para vagas agregadas do Google Jobs (via SerpApi)."""

import logging
import os
from typing import List, Optional
import httpx

from src.collectors.base import BaseCollector
from src.models import VagaRaw
from src.salary_parser import parse_salary
from src.utils import load_env, sanitize_url

logger = logging.getLogger(__name__)

SERPAPI_SEARCH_URL = "https://serpapi.com/search.json"


class GoogleJobsCollector(BaseCollector):
    """Coletor que consome vagas indexadas pelo Google Jobs via SerpApi."""

    def __init__(
        self,
        api_key: Optional[str] = None,
        client: Optional[httpx.Client] = None,
        load_dotenv: bool = True
    ):
        super().__init__(nome_fonte="google_jobs")
        if load_dotenv:
            load_env()
        self.api_key = api_key if api_key is not None else os.environ.get("SERPAPI_API_KEY")
        self.client = client or httpx.Client(timeout=15.0)

    def coletar(
        self,
        termos: List[str],
        limite_por_termo: int = 15,
        location: str = "Brazil"
    ) -> List[VagaRaw]:
        if not self.api_key:
            logger.info("GoogleJobs: Credencial (SERPAPI_API_KEY) não configurada. Pulando coleta.")
            return []

        vagas_coletadas: List[VagaRaw] = []
        ids_vistos = set()

        for termo in termos:
            try:
                params = {
                    "engine": "google_jobs",
                    "q": termo,
                    "location": location,
                    "hl": "pt",
                    "gl": "br",
                    "api_key": self.api_key
                }
                response = self.client.get(SERPAPI_SEARCH_URL, params=params)
                if response.status_code != 200:
                    logger.warning("GoogleJobs: Falha ao consultar '%s': status %d", termo, response.status_code)
                    continue

                data = response.json()
                results = data.get("jobs_results", [])[:limite_por_termo]

                for item in results:
                    item_id = str(item.get("job_id") or "")
                    if not item_id:
                        item_id = f"{item.get('title', '')}_{item.get('company_name', '')}"
                    if item_id in ids_vistos:
                        continue
                    ids_vistos.add(item_id)

                    titulo = item.get("title") or "Sem Título"
                    empresa = item.get("company_name") or "Empresa Confidencial"
                    local = item.get("location") or location or "Brasil"
                    desc = item.get("description") or ""
                    extensions = item.get("detected_extensions") or {}

                    # Extrai melhor link disponível
                    raw_link = ""
                    apply_options = item.get("apply_options") or []
                    if apply_options and isinstance(apply_options, list) and isinstance(apply_options[0], dict):
                        raw_link = apply_options[0].get("link", "")
                    if not raw_link:
                        raw_link = item.get("share_link", "")
                    clean_link = sanitize_url(raw_link)

                    # Extrai salário
                    raw_salary = extensions.get("salary") or ""
                    sal_min, sal_max, sal_texto = parse_salary(salario_texto=raw_salary)

                    # Detecta modalidade
                    is_remote = extensions.get("work_from_home", False)
                    texto_completo = f"{titulo} {desc} {local}".lower()
                    if is_remote or any(t in texto_completo for t in ["remot", "home office", "teletrabalho"]):
                        modalidade = "REMOTO"
                    elif any(t in texto_completo for t in ["hibrid", "híbrid"]):
                        modalidade = "HIBRIDO"
                    else:
                        modalidade = "PRESENCIAL"

                    vaga_raw = VagaRaw(
                        fonte=self.nome_fonte,
                        id_externo=item_id,
                        titulo=titulo,
                        empresa=empresa,
                        localizacao=local,
                        modalidade=modalidade,
                        salario_bruto_texto=sal_texto or (raw_salary if raw_salary else None),
                        salario_min=sal_min,
                        salario_max=sal_max,
                        link=clean_link or raw_link,
                        descricao=desc[:2000],
                        data_publicacao=extensions.get("posted_at"),
                        atributos_extras={
                            "via": item.get("via"),
                            "schedule_type": extensions.get("schedule_type")
                        }
                    )
                    if not self._esta_encerrada(vaga_raw):
                        vagas_coletadas.append(vaga_raw)

            except Exception as e:
                logger.error("GoogleJobs: Erro inesperado na coleta para o termo '%s': %s", termo, e)

        return vagas_coletadas
