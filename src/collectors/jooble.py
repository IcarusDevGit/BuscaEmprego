"""Coletor para a API REST oficial do Jooble Brasil."""

import logging
import os
from typing import List, Optional
import httpx

from src.collectors.base import BaseCollector
from src.models import VagaRaw
from src.salary_parser import parse_salary
from src.utils import load_env, sanitize_url

logger = logging.getLogger(__name__)

JOOBLE_API_URL_TEMPLATE = "https://br.jooble.org/api/{api_key}"


class JoobleCollector(BaseCollector):
    """Coletor que consome a API REST oficial do Jooble Brasil."""

    def __init__(
        self,
        api_key: Optional[str] = None,
        client: Optional[httpx.Client] = None,
        load_dotenv: bool = True
    ):
        super().__init__(nome_fonte="jooble")
        if load_dotenv:
            load_env()
        self.api_key = api_key if api_key is not None else os.environ.get("JOOBLE_API_KEY")
        self.client = client or httpx.Client(timeout=10.0)

    def coletar(
        self,
        termos: List[str],
        limite_por_termo: int = 20,
        location: str = "Brasil"
    ) -> List[VagaRaw]:
        if not self.api_key:
            logger.info("Jooble: Credencial (JOOBLE_API_KEY) não configurada. Pulando coleta.")
            return []

        vagas_coletadas: List[VagaRaw] = []
        ids_vistos = set()
        url = JOOBLE_API_URL_TEMPLATE.format(api_key=self.api_key)

        for termo in termos:
            try:
                payload = {
                    "keywords": termo,
                    "location": location,
                    "page": 1,
                    "ResultOnPage": min(limite_por_termo, 50)
                }
                response = self.client.post(
                    url,
                    json=payload,
                    headers={"Content-Type": "application/json"}
                )
                if response.status_code != 200:
                    logger.warning("Jooble: Falha ao consultar '%s': status %d", termo, response.status_code)
                    continue

                data = response.json()
                jobs = data.get("jobs", [])

                for item in jobs:
                    raw_link = item.get("link", "")
                    clean_link = sanitize_url(raw_link)
                    item_id = str(item.get("id") or clean_link)
                    if not item_id or item_id in ids_vistos:
                        continue
                    ids_vistos.add(item_id)

                    titulo = item.get("title") or "Sem Título"
                    empresa = item.get("company") or "Empresa Confidencial"
                    local = item.get("location") or location or "Brasil"
                    snippet = item.get("snippet") or ""
                    raw_salary = item.get("salary") or ""

                    sal_min, sal_max, sal_texto = parse_salary(salario_texto=raw_salary)

                    texto_completo = f"{titulo} {snippet} {local}".lower()
                    if any(t in texto_completo for t in ["remot", "home office", "teletrabalho", "anywhere"]):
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
                        descricao=snippet,
                        data_publicacao=item.get("updated"),
                        atributos_extras={
                            "source_portal": item.get("source"),
                            "type": item.get("type")
                        }
                    )
                    if not self._esta_encerrada(vaga_raw):
                        vagas_coletadas.append(vaga_raw)

            except Exception as e:
                logger.error("Jooble: Erro inesperado na coleta para o termo '%s': %s", termo, e)

        return vagas_coletadas
