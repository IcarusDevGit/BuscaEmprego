"""Coletor para repositórios comunitários de vagas no GitHub (Brasil Tech)."""

import logging
import re
from typing import List, Optional
import httpx
from src.collectors.base import BaseCollector
from src.models import VagaRaw

logger = logging.getLogger(__name__)

REPOS_VAGAS = [
    "backend-br/vagas",
    "frontendbr/vagas",
    "datascience-br/vagas",
    "react-brasil/vagas",
    "php-brasil/vagas",
    "dotnet-brasil/vagas",
    "qa-brasil/vagas"
]


class GitHubJobsCollector(BaseCollector):
    """Coletor que extrai vagas de tecnologia dos principais repositórios abertos do Brasil no GitHub."""

    def __init__(self, client: Optional[httpx.Client] = None, repos: Optional[List[str]] = None):
        super().__init__(nome_fonte="github_brasil")
        self.repos = repos or REPOS_VAGAS
        self.client = client or httpx.Client(
            timeout=15.0,
            headers={
                "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64)",
                "Accept": "application/vnd.github.v3+json"
            }
        )

    def coletar(self, termos: List[str], limite_por_termo: int = 25) -> List[VagaRaw]:
        vagas_coletadas: List[VagaRaw] = []
        ids_vistos = set()
        termos_lower = [t.lower() for t in termos]

        for repo in self.repos:
            try:
                url = f"https://api.github.com/repos/{repo}/issues"
                params = {"state": "open", "per_page": min(limite_por_termo * 2, 50)}
                response = self.client.get(url, params=params)

                if response.status_code != 200:
                    logger.warning("GitHub (%s): Falha na requisição: status %d", repo, response.status_code)
                    continue

                issues = response.json()
                for issue in issues:
                    # Ignora se for Pull Request em vez de Issue de vaga ou se já estiver fechada
                    if "pull_request" in issue:
                        continue
                    issue_state = (issue.get("state") or "open").lower()
                    if issue_state != "open":
                        continue

                    issue_id = f"{repo}_{issue.get('id')}"
                    if issue_id in ids_vistos:
                        continue

                    raw_title = issue.get("title", "")
                    body = issue.get("body", "") or ""
                    labels = [lbl.get("name", "") for lbl in issue.get("labels", []) if isinstance(lbl, dict)]
                    texto_busca = f"{raw_title} {body} {' '.join(labels)}".lower()

                    # Verifica se corresponde a algum termo procurado
                    if not any(t in texto_busca for t in termos_lower):
                        continue

                    ids_vistos.add(issue_id)

                    # Modalidade baseada em labels e título
                    modalidade = "PRESENCIAL"
                    if any("remot" in l.lower() for l in labels) or "remoto" in raw_title.lower():
                        modalidade = "REMOTO"
                    elif any("hibrid" in l.lower() or "híbrid" in l.lower() for l in labels) or "híbrido" in raw_title.lower():
                        modalidade = "HIBRIDO"

                    # Extração de empresa a partir do título no formato "[Cidade/Remoto] Cargo na Empresa" ou "[Empresa] Cargo"
                    empresa = "Empresa via GitHub"
                    match_empresa = re.search(r"[-–|]\s*([^–\-|\[\]]+)$", raw_title)
                    if match_empresa:
                        empresa = match_empresa.group(1).strip()

                    vaga_raw = VagaRaw(
                        fonte=self.nome_fonte,
                        id_externo=issue_id,
                        titulo=raw_title,
                        empresa=empresa,
                        localizacao="Remoto" if modalidade == "REMOTO" else "Brasil",
                        modalidade=modalidade,
                        salario_bruto_texto=None,
                        salario_min=None,
                        salario_max=None,
                        link=issue.get("html_url", ""),
                        descricao=body[:2000],
                        data_publicacao=issue.get("created_at"),
                        atributos_extras={
                            "repo": repo,
                            "labels": labels,
                            "status_vaga": issue_state,
                        }
                    )
                    if not self._esta_encerrada(vaga_raw):
                        vagas_coletadas.append(vaga_raw)

            except Exception as e:
                logger.error("GitHub (%s): Erro na coleta: %s", repo, e)

        return vagas_coletadas

