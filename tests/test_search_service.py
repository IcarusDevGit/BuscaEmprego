"""Testes unitários para o serviço de busca sob demanda."""

import httpx
from src.collectors.adzuna import AdzunaCollector
from src.collectors.gupy import GupyCollector
from src.database import DatabaseManager
from src.services.search_service import SearchService


def test_search_service_on_demand_persists_and_deduplicates(tmp_path):
    db_file = str(tmp_path / "test_vagas.db")
    db = DatabaseManager(db_path=db_file)

    mock_gupy_payload = {
        "data": [
            {
                "id": 1001,
                "name": "Auxiliar de Almoxarifado",
                "careerPageName": "Logística Express",
                "city": "Rio de Janeiro",
                "state": "RJ",
                "isRemoteWork": False,
                "workplaceType": "on-site",
                "jobUrl": "https://logexpress.gupy.io/job/1001",
                "description": "Controle de estoque."
            }
        ]
    }

    def gupy_handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, json=mock_gupy_payload)

    gupy_client = httpx.Client(transport=httpx.MockTransport(gupy_handler))
    gupy_collector = GupyCollector(client=gupy_client, max_paginas=1)

    adzuna_calls = []

    def adzuna_handler(request: httpx.Request) -> httpx.Response:
        adzuna_calls.append(request)
        return httpx.Response(200, json={"results": []})

    adzuna_client = httpx.Client(transport=httpx.MockTransport(adzuna_handler))
    adzuna_collector = AdzunaCollector(app_id="fake", app_key="fake", client=adzuna_client, load_dotenv=False)

    service = SearchService(
        db=db,
        gupy_collector=gupy_collector,
        adzuna_collector=adzuna_collector,
    )

    # 1ª busca: Adzuna desativada por padrão, Gupy retorna 1 vaga nova
    res1 = service.buscar_sob_demanda(
        termos=["almoxarife"],
        localizacao="Rio de Janeiro",
        use_gupy=True,
        use_adzuna=False,
    )
    assert res1["coletadas"] == 1
    assert res1["novas_salvas"] == 1
    assert res1["duplicadas"] == 0
    assert res1["fontes_consultadas"] == ["gupy"]
    assert len(adzuna_calls) == 0

    # 2ª busca com mesmos dados: deduplicada no banco
    res2 = service.buscar_sob_demanda(
        termos=["almoxarife"],
        localizacao="Rio de Janeiro",
        use_gupy=True,
        use_adzuna=False,
    )
    assert res2["coletadas"] == 1
    assert res2["novas_salvas"] == 0
    assert res2["duplicadas"] == 1

    # Confirma que está salva no banco como NOVA
    vagas_salvas = db.listar_vagas(status="NOVA")
    assert len(vagas_salvas) == 1
    assert vagas_salvas[0].titulo == "Auxiliar de Almoxarifado"
    assert vagas_salvas[0].descricao == "Controle de estoque."


def test_search_service_calls_adzuna_only_when_explicitly_enabled(tmp_path):
    db = DatabaseManager(db_path=str(tmp_path / "test_adzuna.db"))

    gupy_client = httpx.Client(transport=httpx.MockTransport(lambda req: httpx.Response(200, json={"data": []})))
    gupy_collector = GupyCollector(client=gupy_client, max_paginas=1)

    adzuna_calls = []

    def adzuna_handler(request: httpx.Request) -> httpx.Response:
        adzuna_calls.append(request)
        return httpx.Response(200, json={
            "results": [
                {
                    "id": "ad50",
                    "title": "Enfermeiro Plantonista",
                    "company": {"display_name": "Hospital Rio"},
                    "location": {"display_name": "Rio de Janeiro"},
                    "description": "Atendimento presencial.",
                    "salary_min": 4500.0,
                    "salary_max": 5000.0,
                    "redirect_url": "https://adzuna.com.br/50"
                }
            ]
        })

    adzuna_client = httpx.Client(transport=httpx.MockTransport(adzuna_handler))
    adzuna_collector = AdzunaCollector(app_id="fake", app_key="fake", client=adzuna_client, load_dotenv=False)

    service = SearchService(
        db=db,
        gupy_collector=gupy_collector,
        adzuna_collector=adzuna_collector,
    )

    res = service.buscar_sob_demanda(
        termos=["enfermeiro"],
        localizacao="Rio de Janeiro",
        use_gupy=False,
        use_adzuna=True,
    )
    assert len(adzuna_calls) == 1
    assert res["fontes_consultadas"] == ["adzuna"]
    assert res["novas_salvas"] == 1
    assert res["vagas"][0].salario_min == 4500.0


def test_search_service_execucao_paralela_isola_falha_de_fonte(tmp_path):
    db = DatabaseManager(db_path=str(tmp_path / "parallel.db"))

    gupy_client = httpx.Client(
        transport=httpx.MockTransport(
            lambda req: httpx.Response(
                200,
                json={
                    "data": [
                        {
                            "id": 2001,
                            "name": "Estágio em SQL",
                            "careerPageName": "DataRio",
                            "city": "Rio de Janeiro",
                            "state": "RJ",
                            "workplaceType": "remote",
                            "isRemoteWork": True,
                            "jobUrl": "https://datario.gupy.io/job/2001",
                        }
                    ]
                },
            )
        )
    )

    class BrokenCollector:
        def coletar(self, **kwargs):
            raise RuntimeError("Timeout simulado")

    service = SearchService(
        db=db,
        gupy_collector=GupyCollector(client=gupy_client, max_paginas=1),
        github_collector=BrokenCollector(),
    )
    res = service.buscar_sob_demanda(
        termos=["sql"],
        use_gupy=True,
        use_github=True,
    )
    assert res["coletadas"] == 1
    assert res["novas_salvas"] == 1
    assert res["fontes_consultadas"] == ["gupy", "github_brasil"]
