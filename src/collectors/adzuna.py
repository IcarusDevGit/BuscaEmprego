"""Coletor para a API de vagas da Adzuna (Brasil)."""

import logging
import os
from typing import List, Optional
import httpx
from src.collectors.base import BaseCollector
from src.models import VagaRaw
from src.utils import load_env

logger = logging.getLogger(__name__)

ADZUNA_BASE_URL = "https://api.adzuna.com/v1/api/jobs/br/search"


class AdzunaCollector(BaseCollector):
    """Coletor que consome a API da Adzuna Brasil."""

    def __init__(
        self,
        app_id: Optional[str] = None,
        app_key: Optional[str] = None,
        client: Optional[httpx.Client] = None,
        load_dotenv: bool = True
    ):
        super().__init__(nome_fonte="adzuna")
        if load_dotenv:
            load_env()
        self.app_id = app_id if app_id is not None else os.environ.get("ADZUNA_APP_ID")
        self.app_key = app_key if app_key is not None else os.environ.get("ADZUNA_APP_KEY")
        self.client = client or httpx.Client(timeout=10.0)

    def coletar(
        self,
        termos: List[str],
        limite_por_termo: int = 15,
        where: Optional[str] = None
    ) -> List[VagaRaw]:
        if not self.app_id or not self.app_key:
            logger.info("Adzuna: Credenciais (ADZUNA_APP_ID / ADZUNA_APP_KEY) não configuradas. Pulando coleta.")
            return []

        vagas_coletadas: List[VagaRaw] = []
        ids_vistos = set()

        for termo in termos:
            try:
                url = f"{ADZUNA_BASE_URL}/1"
                params = {
                    "app_id": self.app_id,
                    "app_key": self.app_key,
                    "what": termo,
                    "results_per_page": min(limite_por_termo, 50),
                    "content-type": "application/json"
                }
                if where:
                    params["where"] = where
                if self.max_dias_publicacao is not None and self.max_dias_publicacao > 0:
                    params["max_days_old"] = self.max_dias_publicacao

                response = self.client.get(url, params=params)
                if response.status_code != 200:
                    logger.warning("Falha ao consultar Adzuna para '%s': status %d", termo, response.status_code)
                    continue

                data = response.json()
                results = data.get("results", [])

                for item in results:
                    item_id = str(item.get("id"))
                    if item_id in ids_vistos:
                        continue
                    ids_vistos.add(item_id)

                    company_info = item.get("company", {})
                    company_name = company_info.get("display_name", "Empresa Confidencial") if isinstance(company_info, dict) else "Empresa Confidencial"

                    location_info = item.get("location", {})
                    location_name = location_info.get("display_name", "Brasil") if isinstance(location_info, dict) else "Brasil"

                    desc = item.get("description", "")
                    title = item.get("title", "")
                    texto_completo = f"{title} {desc}".lower()
                    if any(term in texto_completo for term in ["remot", "home office", "teletrabalho", "anywhere"]):
                        modalidade = "REMOTO"
                    elif any(term in texto_completo for term in ["hibrid", "híbrid"]):
                        modalidade = "HIBRIDO"
                    else:
                        modalidade = "PRESENCIAL"

                    sal_min = item.get("salary_min")
                    sal_max = item.get("salary_max")
                    sal_texto = None
                    if sal_min or sal_max:
                        sal_texto = f"R$ {sal_min or 0:.2f} a R$ {sal_max or 0:.2f}"

                    vaga_raw = VagaRaw(
                        fonte=self.nome_fonte,
                        id_externo=item_id,
                        titulo=item.get("title", "Sem Título"),
                        empresa=company_name,
                        localizacao=location_name,
                        modalidade=modalidade,
                        salario_bruto_texto=sal_texto,
                        salario_min=float(sal_min) if sal_min is not None else None,
                        salario_max=float(sal_max) if sal_max is not None else None,
                        link=item.get("redirect_url", ""),
                        descricao=desc,
                        data_publicacao=item.get("created"),
                        atributos_extras={
                            "categoria_adzuna": item.get("category", {}).get("label") if isinstance(item.get("category"), dict) else None,
                            "latitude": item.get("latitude"),
                            "longitude": item.get("longitude")
                        }
                    )
                    if not self._esta_encerrada(vaga_raw):
                        vagas_coletadas.append(vaga_raw)

            except Exception as e:
                logger.error("Erro inesperado na coleta da Adzuna para o termo '%s': %s", termo, e)

        return vagas_coletadas
