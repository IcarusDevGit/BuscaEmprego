"""Coletor para a API pública de busca de vagas da Gupy."""

from concurrent.futures import ThreadPoolExecutor, as_completed
import logging
import threading
from typing import List, Optional
import httpx
from src.collectors.base import BaseCollector
from src.models import VagaRaw

logger = logging.getLogger(__name__)

GUPY_API_URL = "https://portal.gupy.io/api/job-search/jobs"


class GupyCollector(BaseCollector):
    """Coletor que consome a API de busca de vagas do portal Gupy com suporte a paginação."""

    def __init__(self, client: Optional[httpx.Client] = None, max_paginas: int = 4, max_workers: int = 4):
        super().__init__(nome_fonte="gupy")
        self.max_paginas = max_paginas
        self.max_workers = max_workers
        self.client = client or httpx.Client(
            timeout=15.0,
            headers={
                "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
                "Accept": "application/json, text/plain, */*",
            },
        )

    def _coletar_por_termo(
        self,
        termo: str,
        limite_por_termo: int,
        state: Optional[str],
        city: Optional[str],
        workplace_type: Optional[str],
        ids_vistos: set[str],
        lock: threading.Lock,
    ) -> List[VagaRaw]:
        vagas_termo: List[VagaRaw] = []
        page_size = min(limite_por_termo, 50)
        for pagina in range(self.max_paginas):
            offset = pagina * page_size
            try:
                params = {
                    "jobName": termo,
                    "limit": page_size,
                    "offset": offset,
                }
                if state:
                    params["state"] = state
                if city:
                    params["city"] = city
                if workplace_type:
                    params["workplaceType"] = workplace_type
                    if workplace_type == "remote":
                        params["isRemoteWork"] = "true"
                response = self.client.get(GUPY_API_URL, params=params)
                if response.status_code != 200:
                    logger.warning("Gupy: Falha na página %d para '%s': status %d", pagina, termo, response.status_code)
                    break

                data = response.json()
                itens = data.get("data", [])
                if not itens:
                    break

                for item in itens:
                    item_id = str(item.get("id"))
                    with lock:
                        if item_id in ids_vistos:
                            continue
                        ids_vistos.add(item_id)

                    # Preserva o parâmetro `workplace_type` da chamada ao mapear cada item
                    item_workplace = (item.get("workplaceType") or "").lower()
                    is_remote = item.get("isRemoteWork", False) or item_workplace == "remote"

                    if is_remote:
                        modalidade = "REMOTO"
                    elif item_workplace == "hybrid":
                        modalidade = "HIBRIDO"
                    elif item_workplace == "on-site":
                        modalidade = "PRESENCIAL"
                    else:
                        modalidade = "NAO_INFORMADO"

                    cidade = item.get("city", "")
                    estado = item.get("state", "")
                    localizacao = f"{cidade}, {estado}".strip(", ") if (cidade or estado) else ("Remoto" if is_remote else "Brasil")
                    link = item.get("jobUrl") or f"https://portal.gupy.io/job/{item_id}"

                    vaga_raw = VagaRaw(
                        fonte=self.nome_fonte,
                        id_externo=item_id,
                        titulo=item.get("name", "Sem Título"),
                        empresa=item.get("careerPageName", "Empresa Confidencial"),
                        localizacao=localizacao,
                        modalidade=modalidade,
                        salario_bruto_texto=None,
                        salario_min=None,
                        salario_max=None,
                        link=link,
                        descricao=item.get("description", ""),
                        data_publicacao=item.get("publishedDate"),
                        atributos_extras={
                            "tipo_contrato": item.get("type"),
                            "aceita_pcd": item.get("disabilities"),
                            "workplace_type": item_workplace,
                            "department": item.get("department"),
                            "application_deadline": item.get("applicationDeadline"),
                            "status_vaga": item.get("status"),
                        },
                    )
                    if not self._esta_encerrada(vaga_raw):
                        vagas_termo.append(vaga_raw)

                if len(itens) < page_size:
                    break

            except Exception as e:
                logger.error("Gupy: Erro na página %d para termo '%s': %s", pagina, termo, e)
                break

        return vagas_termo

    def coletar(
        self,
        termos: List[str],
        limite_por_termo: int = 50,
        state: Optional[str] = None,
        city: Optional[str] = None,
        workplace_type: Optional[str] = None,
    ) -> List[VagaRaw]:
        termos_limpos = [t.strip() for t in termos if t and t.strip()]
        if not termos_limpos:
            return []

        vagas_coletadas: List[VagaRaw] = []
        ids_vistos: set[str] = set()
        lock = threading.Lock()

        if len(termos_limpos) == 1 or self.max_workers <= 1:
            for termo in termos_limpos:
                vagas_coletadas.extend(
                    self._coletar_por_termo(termo, limite_por_termo, state, city, workplace_type, ids_vistos, lock)
                )
            return vagas_coletadas

        workers = min(self.max_workers, len(termos_limpos))
        with ThreadPoolExecutor(max_workers=workers) as executor:
            futures = [
                executor.submit(
                    self._coletar_por_termo,
                    termo,
                    limite_por_termo,
                    state,
                    city,
                    workplace_type,
                    ids_vistos,
                    lock,
                )
                for termo in termos_limpos
            ]
            for future in as_completed(futures):
                vagas_coletadas.extend(future.result())

        return vagas_coletadas
