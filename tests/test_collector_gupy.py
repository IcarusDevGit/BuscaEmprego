"""Testes unitários com mock para o coletor da Gupy."""

import pytest
import httpx
from src.collectors.gupy import GupyCollector


def test_gupy_collector_success():
    mock_payload = {
        "data": [
            {
                "id": 9991,
                "name": "Estágio em Engenharia de Dados",
                "careerPageName": "BigData Corp",
                "city": "Curitiba",
                "state": "PR",
                "isRemoteWork": True,
                "jobUrl": "https://bigdata.gupy.io/job/9991?utm_source=feed",
                "description": "Atuar com queries SQL e modelagem de dados.",
                "publishedDate": "2026-11-12T10:00:00.000Z",
                "department": "Dados"
            }
        ],
        "pagination": {"total": 1}
    }

    def custom_handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, json=mock_payload)

    transport = httpx.MockTransport(custom_handler)
    mock_client = httpx.Client(transport=transport)

    collector = GupyCollector(client=mock_client)
    vagas = collector.coletar(["banco de dados"])

    assert len(vagas) == 1
    vaga = vagas[0]
    assert vaga.id_externo == "9991"
    assert vaga.titulo == "Estágio em Engenharia de Dados"
    assert vaga.empresa == "BigData Corp"
    assert vaga.modalidade == "REMOTO"
    assert vaga.localizacao == "Curitiba, PR"
    assert vaga.atributos_extras["department"] == "Dados"


def test_gupy_collector_handles_http_error():
    def error_handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(500, text="Internal Server Error")

    transport = httpx.MockTransport(error_handler)
    mock_client = httpx.Client(transport=transport)

    collector = GupyCollector(client=mock_client)
    vagas = collector.coletar(["sql"])
    assert vagas == []


def test_gupy_collector_pagination_with_batch_50():
    requests_made = []

    def pagination_handler(request: httpx.Request) -> httpx.Response:
        requests_made.append(request)
        offset = int(request.url.params.get("offset", 0))
        limit = int(request.url.params.get("limit", 50))
        
        # Página 1 (offset 0): 50 itens
        # Página 2 (offset 50): 10 itens (atinge o fim)
        if offset == 0:
            itens = [{"id": i, "name": f"Vaga {i}", "careerPageName": "Corp", "isRemoteWork": True} for i in range(50)]
        else:
            itens = [{"id": i, "name": f"Vaga {i}", "careerPageName": "Corp", "isRemoteWork": True} for i in range(50, 60)]
            
        return httpx.Response(200, json={"data": itens})

    transport = httpx.MockTransport(pagination_handler)
    mock_client = httpx.Client(transport=transport)

    collector = GupyCollector(client=mock_client, max_paginas=3)
    vagas = collector.coletar(["estágio dados"], limite_por_termo=50)

    assert len(vagas) == 60
    assert len(requests_made) == 2
    assert requests_made[0].url.params["limit"] == "50"
    assert requests_made[0].url.params["offset"] == "0"
    assert requests_made[1].url.params["offset"] == "50"


def test_gupy_collector_optional_filters():
    captured_requests = []

    def handler(request: httpx.Request) -> httpx.Response:
        captured_requests.append(request)
        return httpx.Response(200, json={"data": []})

    transport = httpx.MockTransport(handler)
    mock_client = httpx.Client(transport=transport)

    collector = GupyCollector(client=mock_client, max_paginas=1)
    collector.coletar(["almoxarife"], state="Rio de Janeiro", city="Rio de Janeiro", workplace_type="on-site")

    assert len(captured_requests) == 1
    params = captured_requests[0].url.params
    assert params["state"] == "Rio de Janeiro"
    assert params["city"] == "Rio de Janeiro"
    assert params["workplaceType"] == "on-site"


def test_gupy_collector_preserves_workplace_type_across_pages():
    captured_requests = []

    def handler(request: httpx.Request) -> httpx.Response:
        captured_requests.append(request)
        offset = int(request.url.params.get("offset", 0))
        if offset == 0:
            itens = [
                {"id": i, "name": f"Vaga {i}", "careerPageName": "Corp", "workplaceType": "on-site"}
                for i in range(50)
            ]
        else:
            itens = []
        return httpx.Response(200, json={"data": itens})

    client = httpx.Client(transport=httpx.MockTransport(handler))
    collector = GupyCollector(client=client, max_paginas=2)
    collector.coletar(["sql"], workplace_type=None)

    assert len(captured_requests) == 2
    assert "workplaceType" not in captured_requests[0].url.params
    assert "workplaceType" not in captured_requests[1].url.params


