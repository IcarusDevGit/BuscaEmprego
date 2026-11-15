"""Testes unitários para bloqueio e filtragem de vagas encerradas/expiradas."""

from datetime import datetime, timezone
import httpx

from src.collectors.adzuna import AdzunaCollector
from src.collectors.github_jobs import GitHubJobsCollector
from src.collectors.gupy import GupyCollector
from src.database import DatabaseManager
from src.filter_engine import FilterEngine
from src.models import Vaga, VagaRaw
from src.services.description_enrichment import descartar_vagas_encerradas_no_banco
from src.services.search_service import SearchService
from src.utils import is_vaga_encerrada


def test_is_vaga_encerrada_detecta_status_labels_texto_e_prazo():
    ref = datetime(2026, 11, 15, 12, 0, tzinfo=timezone.utc)

    assert is_vaga_encerrada(atributos_extras={"status_vaga": "closed"}, referencia=ref)[0] is True
    assert is_vaga_encerrada(atributos_extras={"labels": ["Remoto", "Vaga Encerrada"]}, referencia=ref)[0] is True
    assert is_vaga_encerrada(titulo="[ENCERRADA] Analista SQL", referencia=ref)[0] is True
    assert is_vaga_encerrada(descricao="Infelizmente esta vaga já foi preenchida.", referencia=ref)[0] is True
    assert is_vaga_encerrada(
        atributos_extras={"application_deadline": "2026-11-10T00:00:00Z"},
        referencia=ref,
    )[0] is True

    # Vaga antiga sem prazo futuro expira por idade
    assert is_vaga_encerrada(
        titulo="DBA",
        data_publicacao="2025-01-10T10:00:00Z",
        max_dias_publicacao=60,
        referencia=ref,
    )[0] is True

    # Banco de talentos antigo com prazo futuro explícito continua válido
    assert is_vaga_encerrada(
        titulo="Banco de Talentos - Dados",
        data_publicacao="2024-01-10T10:00:00Z",
        atributos_extras={"application_deadline": "2027-01-15T00:00:00Z"},
        max_dias_publicacao=60,
        referencia=ref,
    )[0] is False


def test_gupy_e_github_collectors_ignoram_vagas_encerradas():
    gupy_payload = {
        "data": [
            {
                "id": 1,
                "name": "Analista SQL Aberta",
                "careerPageName": "Tech",
                "publishedDate": "2026-11-12T10:00:00Z",
                "applicationDeadline": "2026-12-30T00:00:00Z",
                "description": "Requisitos SQL",
            },
            {
                "id": 2,
                "name": "Analista SQL Expirada",
                "careerPageName": "Tech",
                "publishedDate": "2026-11-01T10:00:00Z",
                "applicationDeadline": "2026-11-05T00:00:00Z",
                "description": "Requisitos SQL",
            },
            {
                "id": 3,
                "name": "Analista SQL 2023",
                "careerPageName": "Tech",
                "publishedDate": "2023-03-01T10:00:00Z",
                "description": "Antiga",
            },
        ]
    }
    gupy_client = httpx.Client(transport=httpx.MockTransport(lambda req: httpx.Response(200, json=gupy_payload)))
    gupy_res = GupyCollector(client=gupy_client, max_paginas=1).coletar(["sql"])
    assert [v.id_externo for v in gupy_res] == ["1"]

    gh_payload = [
        {
            "id": 10,
            "title": "[Remoto] Dev Python",
            "state": "open",
            "labels": [{"name": "Remoto"}],
            "created_at": "2026-11-12T10:00:00Z",
            "html_url": "https://github.com/backend-br/vagas/issues/10",
            "body": "Vaga aberta para Python.",
        },
        {
            "id": 11,
            "title": "[ENCERRADA] Dev Python",
            "state": "open",
            "labels": [{"name": "Encerrada"}],
            "created_at": "2026-11-12T10:00:00Z",
            "html_url": "https://github.com/backend-br/vagas/issues/11",
            "body": "Python",
        },
        {
            "id": 12,
            "title": "[Remoto] Dev Python 2024",
            "state": "open",
            "labels": [],
            "created_at": "2024-02-01T10:00:00Z",
            "html_url": "https://github.com/backend-br/vagas/issues/12",
            "body": "Python antigo",
        },
    ]
    gh_client = httpx.Client(transport=httpx.MockTransport(lambda req: httpx.Response(200, json=gh_payload)))
    gh_res = GitHubJobsCollector(client=gh_client, repos=["backend-br/vagas"]).coletar(["python"])
    assert len(gh_res) == 1
    assert gh_res[0].titulo == "[Remoto] Dev Python"


def test_adzuna_envia_max_days_old_e_filter_engine_e_search_service_descartam_encerradas(tmp_path):
    captured_params = {}

    def adzuna_handler(request: httpx.Request) -> httpx.Response:
        captured_params.update(dict(request.url.params))
        return httpx.Response(200, json={"results": []})

    adzuna_client = httpx.Client(transport=httpx.MockTransport(adzuna_handler))
    AdzunaCollector(app_id="a", app_key="b", client=adzuna_client, load_dotenv=False).coletar(["sql"])
    assert captured_params.get("max_days_old") == "60"

    engine = FilterEngine(config_dict={"piso_salarial_minimo": 1500, "dias_maximos_publicacao": 60})
    vaga_antiga = VagaRaw(
        fonte="gupy",
        id_externo="antiga_1",
        titulo="Analista de Dados",
        empresa="Empresa Antiga",
        localizacao="Rio de Janeiro, RJ",
        data_publicacao="2023-05-01T10:00:00Z",
        link="https://example.com/antiga_1",
    )
    avaliada = engine.avaliar(vaga_antiga)
    assert avaliada.status == "DESCARTADA"
    assert "expirada" in (avaliada.motivo_descarte or "").lower()

    # SearchService também não salva vaga encerrada
    class FakeCollector:
        def coletar(self, **kwargs):
            return [vaga_antiga]

    db = DatabaseManager(db_path=str(tmp_path / "search_closed.db"))
    svc = SearchService(db=db, gupy_collector=FakeCollector())
    res = svc.buscar_sob_demanda(termos=["dados"], use_gupy=True)
    assert res["coletadas"] == 0
    assert res["novas_salvas"] == 0
    assert db.listar_vagas() == []

    # Limpeza no banco descarta apenas NOVA expirada, preservando FAVORITA
    db.salvar_vaga(Vaga(
        hash_uid="n_old", titulo="Antiga", empresa="X", link="https://x/1", fonte="gupy",
        data_publicacao="2023-01-01T00:00:00Z", status="NOVA",
    ))
    db.salvar_vaga(Vaga(
        hash_uid="fav_old", titulo="Fav Antiga", empresa="X", link="https://x/2", fonte="gupy",
        data_publicacao="2023-01-01T00:00:00Z", status="FAVORITA",
    ))
    assert descartar_vagas_encerradas_no_banco(db, max_dias_publicacao=60) == 1
    por_id = {v.hash_uid: v for v in db.listar_vagas()}
    assert por_id["n_old"].status == "DESCARTADA"
    assert por_id["fav_old"].status == "FAVORITA"
