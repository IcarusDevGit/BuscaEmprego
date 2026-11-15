"""Testes unitários com mock para o coletor do Google Jobs."""

import pytest
import httpx
from src.collectors.google_jobs import GoogleJobsCollector


def test_google_jobs_collector_without_credentials_skips_cleanly():
    collector = GoogleJobsCollector(api_key="", load_dotenv=False)
    vagas = collector.coletar(["analista de dados"])
    assert vagas == []


def test_google_jobs_collector_success():
    captured_requests = []
    mock_payload = {
        "jobs_results": [
            {
                "job_id": "gj_abc123",
                "title": "Estágio em Banco de Dados",
                "company_name": "DataCloud Brasil",
                "location": "Rio de Janeiro, RJ",
                "via": "via LinkedIn",
                "description": "Apoio em SQL e modelagem.",
                "detected_extensions": {
                    "posted_at": "há 2 dias",
                    "schedule_type": "Estágio",
                    "salary": "R$ 1.800,00",
                    "work_from_home": True
                },
                "apply_options": [
                    {
                        "title": "Candidatar-se no LinkedIn",
                        "link": "https://br.linkedin.com/jobs/view/123?utm_source=google_jobs"
                    }
                ]
            }
        ]
    }

    def handler(request: httpx.Request) -> httpx.Response:
        captured_requests.append(request)
        return httpx.Response(200, json=mock_payload)

    transport = httpx.MockTransport(handler)
    mock_client = httpx.Client(transport=transport)

    collector = GoogleJobsCollector(api_key="fake_serp_key", client=mock_client, load_dotenv=False)
    vagas = collector.coletar(["banco de dados"], location="Rio de Janeiro, Brazil")

    assert len(vagas) == 1
    assert len(captured_requests) == 1
    params = captured_requests[0].url.params
    assert params["engine"] == "google_jobs"
    assert params["q"] == "banco de dados"
    assert params["api_key"] == "fake_serp_key"

    vaga = vagas[0]
    assert vaga.fonte == "google_jobs"
    assert vaga.id_externo == "gj_abc123"
    assert vaga.titulo == "Estágio em Banco de Dados"
    assert vaga.empresa == "DataCloud Brasil"
    assert vaga.modalidade == "REMOTO"
    assert vaga.salario_min == 1800.0
    assert "utm_source" not in vaga.link
    assert vaga.atributos_extras["via"] == "via LinkedIn"


def test_google_jobs_collector_handles_http_error():
    def error_handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(500, text="Internal Server Error")

    transport = httpx.MockTransport(error_handler)
    mock_client = httpx.Client(transport=transport)

    collector = GoogleJobsCollector(api_key="fake_key", client=mock_client, load_dotenv=False)
    vagas = collector.coletar(["sql"])
    assert vagas == []
