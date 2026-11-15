"""Testes para o coletor de vagas do GitHub Brasil."""

import pytest
import httpx
from src.collectors.github_jobs import GitHubJobsCollector, REPOS_VAGAS


def test_github_jobs_collector_success():
    mock_issues = [
        {
            "id": 5551,
            "title": "[Remoto] Desenvolvedor Backend Júnior - SQL & Python - StartupTech",
            "body": "Requisitos: conhecimento em SQL e modelagem de dados.",
            "html_url": "https://github.com/backend-br/vagas/issues/5551",
            "created_at": "2026-11-12T12:00:00Z",
            "labels": [{"name": "Remoto"}, {"name": "Júnior"}]
        }
    ]

    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, json=mock_issues)

    transport = httpx.MockTransport(handler)
    client = httpx.Client(transport=transport)
    collector = GitHubJobsCollector(client=client, repos=["backend-br/vagas"])

    vagas = collector.coletar(["sql"])
    assert len(vagas) == 1
    assert "5551" in vagas[0].id_externo
    assert vagas[0].modalidade == "REMOTO"
    assert "StartupTech" in vagas[0].empresa or "GitHub" in vagas[0].empresa
    assert "SQL & Python" in vagas[0].titulo


def test_github_jobs_collector_default_repositories_expanded():
    assert "datascience-br/vagas" in REPOS_VAGAS
    assert "react-brasil/vagas" in REPOS_VAGAS
    assert "php-brasil/vagas" in REPOS_VAGAS
    assert "dotnet-brasil/vagas" in REPOS_VAGAS
    assert "qa-brasil/vagas" in REPOS_VAGAS


def test_github_jobs_collector_iterates_multiple_repos():
    requested_urls = []

    def handler(request: httpx.Request) -> httpx.Response:
        requested_urls.append(str(request.url))
        if "datascience-br" in str(request.url):
            return httpx.Response(200, json=[{
                "id": 777,
                "title": "[Remoto] Analista de Dados Júnior - DataCorp",
                "body": "Conhecimento em Python e SQL.",
                "html_url": "https://github.com/datascience-br/vagas/issues/777",
                "created_at": "2026-11-15T10:00:00Z",
                "labels": [{"name": "Remoto"}]
            }])
        return httpx.Response(200, json=[{
            "id": 888,
            "title": "[São Paulo] QA Engineer - QATech",
            "body": "Automação de testes.",
            "html_url": "https://github.com/qa-brasil/vagas/issues/888",
            "created_at": "2026-11-15T10:00:00Z",
            "labels": []
        }])

    transport = httpx.MockTransport(handler)
    client = httpx.Client(transport=transport)
    collector = GitHubJobsCollector(client=client, repos=["datascience-br/vagas", "qa-brasil/vagas"])

    vagas = collector.coletar(["dados", "qa"])
    assert len(requested_urls) == 2
    assert len(vagas) == 2
    repos_found = {v.atributos_extras["repo"] for v in vagas}
    assert repos_found == {"datascience-br/vagas", "qa-brasil/vagas"}
