"""Testes unitários com mock para o coletor do Jooble Brasil."""

import json
import pytest
import httpx
from src.collectors.jooble import JoobleCollector


def test_jooble_collector_without_credentials_skips_cleanly():
    collector = JoobleCollector(api_key="", load_dotenv=False)
    vagas = collector.coletar(["sql"])
    assert vagas == []


def test_jooble_collector_success():
    captured_requests = []
    mock_payload = {
        "totalCount": 2,
        "jobs": [
            {
                "id": 987654,
                "title": "Analista de Banco de Dados Júnior",
                "location": "Rio de Janeiro, RJ",
                "snippet": "Experiência com PostgreSQL e SQL Server. Trabalho remoto.",
                "salary": "R$ 3.200,00 - R$ 4.000,00",
                "source": "portal.com.br",
                "type": "Full-time",
                "link": "https://br.jooble.org/j/987654?utm_source=api&utm_medium=cpc",
                "company": "TechRio Dados",
                "updated": "2026-11-15T10:00:00Z"
            }
        ]
    }

    def handler(request: httpx.Request) -> httpx.Response:
        captured_requests.append(request)
        return httpx.Response(200, json=mock_payload)

    transport = httpx.MockTransport(handler)
    mock_client = httpx.Client(transport=transport)

    collector = JoobleCollector(api_key="test_jooble_key", client=mock_client, load_dotenv=False)
    vagas = collector.coletar(["banco de dados"], location="Rio de Janeiro")

    assert len(vagas) == 1
    assert len(captured_requests) == 1
    assert captured_requests[0].method == "POST"
    assert "test_jooble_key" in str(captured_requests[0].url)

    body = json.loads(captured_requests[0].content.decode("utf-8"))
    assert body["keywords"] == "banco de dados"
    assert body["location"] == "Rio de Janeiro"

    vaga = vagas[0]
    assert vaga.fonte == "jooble"
    assert vaga.id_externo == "987654"
    assert vaga.titulo == "Analista de Banco de Dados Júnior"
    assert vaga.empresa == "TechRio Dados"
    assert vaga.localizacao == "Rio de Janeiro, RJ"
    assert vaga.modalidade == "REMOTO"
    assert vaga.salario_min == 3200.0
    assert vaga.salario_max == 4000.0
    assert "utm_source" not in vaga.link


def test_jooble_collector_handles_network_or_http_error():
    def error_handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(403, text="Forbidden")

    transport = httpx.MockTransport(error_handler)
    mock_client = httpx.Client(transport=transport)

    collector = JoobleCollector(api_key="invalid_key", client=mock_client, load_dotenv=False)
    vagas = collector.coletar(["almoxarife"])
    assert vagas == []
