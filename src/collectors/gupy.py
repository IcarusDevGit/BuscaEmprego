"""Coletor para a API pública de busca de vagas da Gupy."""

import logging
from typing import List, Optional
import httpx
from src.collectors.base import BaseCollector
from src.models import VagaRaw

logger = logging.getLogger(__name__)

GUPY_API_URL = "https://portal.gupy.io/api/job-search/jobs"


class GupyCollector(BaseCollector):
    """Coletor que consome a API de busca de vagas do portal Gupy com suporte a paginação."""

    def __init__(self, client: Optional[httpx.Client] = None, max_paginas: int = 4):
        super().__init__(nome_fonte="gupy")
        self.max_paginas = max_paginas
        self.client = client or httpx.Client(
            timeout=15.0,
            headers={
                "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
                "Accept": "application/json, text/plain, */*"
            }
        )

    def coletar(
        self,
        termos: List[str],
        limite_por_termo: int = 50,
        state: Optional[str] = None,
        city: Optional[str] = None,
        workplace_type: Optional[str] = None
    ) -> List[VagaRaw]:
        vagas_coletadas: List[VagaRaw] = []
        ids_vistos = set()

        for termo in termos:
            page_size = min(limite_por_termo, 50)
            for pagina in range(self.max_paginas):
                offset = pagina * page_size
                try:
                    params = {
                        "jobName": termo,
                        "limit": page_size,
                        "offset": offset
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
                        if item_id in ids_vistos:
                            continue
                        ids_vistos.add(item_id)

                        # Mapeamento de modalidade
                        workplace_type = (item.get("workplaceType") or "").lower()
                        is_remote = item.get("isRemoteWork", False) or workplace_type == "remote"

                        if is_remote:
                            modalidade = "REMOTO"
                        elif workplace_type == "hybrid":
                            modalidade = "HIBRIDO"
                        elif workplace_type == "on-site":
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
                                "workplace_type": workplace_type,
                                "department": item.get("department"),
                                "application_deadline": item.get("applicationDeadline"),
                                "status_vaga": item.get("status"),
                            }
                        )
                        if not self._esta_encerrada(vaga_raw):
                            vagas_coletadas.append(vaga_raw)

                    # Se a página retornou menos itens que o limite, atingiu o fim
                    if len(itens) < page_size:
                        break

                except Exception as e:
                    logger.error("Gupy: Erro na página %d para termo '%s': %s", pagina, termo, e)
                    break

        return vagas_coletadas
