"""Testes unitários com mock para o coletor da Adzuna."""

import pytest
import httpx
from src.collectors.adzuna import AdzunaCollector


def test_adzuna_collector_without_credentials_skips_cleanly():
    collector = AdzunaCollector(app_id="", app_key="", load_dotenv=False)
    vagas = collector.coletar(["sql"])
    assert vagas == []


def test_adzuna_collector_success():
    mock_payload = {
        "results": [
            {
                "id": "8882",
                "title": "Administrador de Banco de Dados Júnior",
                "company": {"display_name": "CloudDB"},
                "location": {"display_name": "Rio de Janeiro, RJ"},
                "description": "Vaga remota para suporte a Postgres e MySQL.",
                "salary_min": 2800.0,
                "salary_max": 3500.0,
                "redirect_url": "https://adzuna.com.br/ad/8882?utm_medium=jobboard",
                "created": "2026-11-11T12:00:00Z",
                "category": {"label": "TI & Software"}
            }
        ]
    }

    def custom_handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, json=mock_payload)

    transport = httpx.MockTransport(custom_handler)
    mock_client = httpx.Client(transport=transport)

    collector = AdzunaCollector(app_id="fake_id", app_key="fake_key", client=mock_client)
    vagas = collector.coletar(["dba"])

    assert len(vagas) == 1
    vaga = vagas[0]
    assert vaga.id_externo == "8882"
    assert vaga.titulo == "Administrador de Banco de Dados Júnior"
    assert vaga.empresa == "CloudDB"
    assert vaga.salario_min == 2800.0
    assert vaga.modalidade == "REMOTO"
    assert vaga.atributos_extras["categoria_adzuna"] == "TI & Software"


def test_adzuna_collector_with_where_parameter():
    captured_requests = []

    def custom_handler(request: httpx.Request) -> httpx.Response:
        captured_requests.append(request)
        return httpx.Response(200, json={"results": []})

    transport = httpx.MockTransport(custom_handler)
    mock_client = httpx.Client(transport=transport)

    collector = AdzunaCollector(app_id="fake_id", app_key="fake_key", client=mock_client)
    collector.coletar(["telemarketing"], where="Rio de Janeiro")

    assert len(captured_requests) == 1
    req_url = str(captured_requests[0].url)
    assert "where=Rio+de+Janeiro" in req_url or "where=Rio%20de%20Janeiro" in req_url
    assert "what=telemarketing" in req_url


def test_adzuna_collector_loads_credentials_from_dotenv(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    env_file = tmp_path / ".env"
    env_file.write_text("ADZUNA_APP_ID=auto_env_id\nADZUNA_APP_KEY=auto_env_key\n", encoding="utf-8")
    
    monkeypatch.delenv("ADZUNA_APP_ID", raising=False)
    monkeypatch.delenv("ADZUNA_APP_KEY", raising=False)

    collector = AdzunaCollector()
    assert collector.app_id == "auto_env_id"
    assert collector.app_key == "auto_env_key"

