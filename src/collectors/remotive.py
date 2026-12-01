"""Coletor para a API pública da Remotive (Vagas Remotas Internacionais e LatAm)."""

from concurrent.futures import ThreadPoolExecutor, as_completed
import logging
import threading
from typing import List, Optional
import httpx
from src.collectors.base import BaseCollector
from src.models import VagaRaw

logger = logging.getLogger(__name__)

REMOTIVE_API_URL = "https://remotive.com/api/remote-jobs"


class RemotiveCollector(BaseCollector):
    """Coletor de vagas de tecnologia remotas da Remotive."""

    def __init__(self, client: Optional[httpx.Client] = None, max_workers: int = 4):
        super().__init__(nome_fonte="remotive")
        self.max_workers = max_workers
        self.client = client or httpx.Client(
            timeout=15.0,
            headers={"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64)"},
        )

    def _coletar_termo(
        self,
        termo: str,
        limite_por_termo: int,
        ids_vistos: set[str],
        lock: threading.Lock,
    ) -> List[VagaRaw]:
        vagas_termo: List[VagaRaw] = []
        try:
            response = self.client.get(REMOTIVE_API_URL, params={"search": termo})
            if response.status_code != 200:
                logger.warning("Remotive: Falha na consulta para '%s': status %d", termo, response.status_code)
                return []

            data = response.json()
            jobs = data.get("jobs", [])

            for job in jobs[:limite_por_termo]:
                job_id = str(job.get("id"))
                with lock:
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
                        "job_type": job.get("job_type"),
                    },
                )
                if not self._esta_encerrada(vaga_raw):
                    vagas_termo.append(vaga_raw)

        except Exception as e:
            logger.error("Remotive: Erro na busca do termo '%s': %s", termo, e)

        return vagas_termo

    def coletar(self, termos: List[str], limite_por_termo: int = 20) -> List[VagaRaw]:
        termos_limpos = [t.strip() for t in termos if t and t.strip()]
        if not termos_limpos:
            return []

        vagas_coletadas: List[VagaRaw] = []
        ids_vistos: set[str] = set()
        lock = threading.Lock()

        if len(termos_limpos) == 1 or self.max_workers <= 1:
            for termo in termos_limpos:
                vagas_coletadas.extend(self._coletar_termo(termo, limite_por_termo, ids_vistos, lock))
            return vagas_coletadas

        workers = min(self.max_workers, len(termos_limpos))
        with ThreadPoolExecutor(max_workers=workers) as executor:
            futures = [
                executor.submit(self._coletar_termo, termo, limite_por_termo, ids_vistos, lock)
                for termo in termos_limpos
            ]
            for future in as_completed(futures):
                vagas_coletadas.extend(future.result())

        return vagas_coletadas
