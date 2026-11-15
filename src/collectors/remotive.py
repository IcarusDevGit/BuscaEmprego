"""Coletor para a API pública da Remotive (Vagas Remotas Internacionais e LatAm)."""

import logging
from typing import List, Optional
import httpx
from src.collectors.base import BaseCollector
from src.models import VagaRaw

logger = logging.getLogger(__name__)

REMOTIVE_API_URL = "https://remotive.com/api/remote-jobs"


class RemotiveCollector(BaseCollector):
    """Coletor de vagas de tecnologia remotas da Remotive."""

    def __init__(self, client: Optional[httpx.Client] = None):
        super().__init__(nome_fonte="remotive")
        self.client = client or httpx.Client(
            timeout=15.0,
            headers={"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64)"}
        )

    def coletar(self, termos: List[str], limite_por_termo: int = 20) -> List[VagaRaw]:
        vagas_coletadas: List[VagaRaw] = []
        ids_vistos = set()

        for termo in termos:
            try:
                params = {"search": termo}
                response = self.client.get(REMOTIVE_API_URL, params=params)
                if response.status_code != 200:
                    logger.warning("Remotive: Falha na consulta para '%s': status %d", termo, response.status_code)
                    continue

                data = response.json()
                jobs = data.get("jobs", [])

                for job in jobs[:limite_por_termo]:
                    job_id = str(job.get("id"))
                    if job_id in ids_vistos:
                        continue
                    ids_vistos.add(job_id)

                    location = job.get("candidate_required_location") or "Remoto (Mundial)"
                    salary_txt = job.get("salary") or None

                    vaga_raw = VagaRaw(
                        fonte=self.nome_fonte,
                        id_externo=job_id,
                        titulo=job.get("title", "Sem Título"),
                        empresa=job.get("company_name", "Empresa Confidencial"),
                        localizacao=location,
                        modalidade="REMOTO",
                        salario_bruto_texto=salary_txt,
                        salario_min=None,
                        salario_max=None,
                        link=job.get("url", ""),
                        descricao=job.get("description", ""),
                        data_publicacao=job.get("publication_date"),
                        atributos_extras={
                            "categoria": job.get("category"),
                            "tags": job.get("tags", []),
                            "job_type": job.get("job_type")
                        }
                    )
                    if not self._esta_encerrada(vaga_raw):
                        vagas_coletadas.append(vaga_raw)

            except Exception as e:
                logger.error("Remotive: Erro na busca do termo '%s': %s", termo, e)

        return vagas_coletadas

