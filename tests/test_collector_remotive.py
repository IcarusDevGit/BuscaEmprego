"""Testes para o coletor da Remotive."""

import pytest
import httpx
from src.collectors.remotive import RemotiveCollector


def test_remotive_collector_success():
    mock_payload = {
        "jobs": [
            {
                "id": 101,
                "title": "Database Reliability Engineer",
                "company_name": "DataScale Ltd",
                "candidate_required_location": "Worldwide",
                "url": "https://remotive.com/jobs/101",
                "salary": "$60,000 - $80,000",
                "description": "Maintain PostgreSQL databases and queries.",
                "publication_date": "2026-11-10T00:00:00",
                "category": "Data",
                "tags": ["postgres", "sql"]
            }
        ]
    }

    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, json=mock_payload)

    transport = httpx.MockTransport(handler)
    client = httpx.Client(transport=transport)
    collector = RemotiveCollector(client=client)

    vagas = collector.coletar(["sql"])
    assert len(vagas) == 1
    assert vagas[0].id_externo == "101"
    assert vagas[0].titulo == "Database Reliability Engineer"
    assert vagas[0].modalidade == "REMOTO"
    assert vagas[0].salario_bruto_texto == "$60,000 - $80,000"

