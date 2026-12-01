"""Testes unitários para o handler diário AWS Lambda."""

from unittest.mock import MagicMock
import pytest

from src.database import DatabaseManager
from src.lambda_handler import handler


def test_lambda_handler_exige_database_url(monkeypatch):
    monkeypatch.delenv("DATABASE_URL", raising=False)
    monkeypatch.delenv("DATABASE_URL_SSM_PARAM", raising=False)
    with pytest.raises(RuntimeError, match="DATABASE_URL"):
        handler()


def test_lambda_handler_resolve_database_url_via_ssm_secure_string(tmp_path, monkeypatch):
    monkeypatch.delenv("DATABASE_URL", raising=False)
    monkeypatch.setenv("DATABASE_URL_SSM_PARAM", "/buscaemprego/database-url")

    fake_ssm = MagicMock()
    fake_ssm.get_parameter.return_value = {
        "Parameter": {"Value": "postgresql://user:pass@ep-demo.neon.tech/neondb"}
    }
    captured_urls = []
    db_mock = DatabaseManager(db_path=str(tmp_path / "ssm_test.db"), database_url="")

    def fake_db_factory(url: str) -> DatabaseManager:
        captured_urls.append(url)
        return db_mock

    fake_freela = MagicMock()
    fake_freela.buscar_sob_demanda.return_value = {
        "coletadas": 0, "novas_salvas": 0, "duplicadas": 0, "expiradas": 0, "erros_por_fonte": {}
    }

    res = handler(
        db_factory=fake_db_factory,
        pipeline_fn=lambda **kwargs: [],
        freelance_service_factory=lambda target_db: fake_freela,
        cleanup_fn=lambda target_db: 0,
        ssm_client=fake_ssm,
    )

    assert res["statusCode"] == 200
    fake_ssm.get_parameter.assert_called_once_with(
        Name="/buscaemprego/database-url",
        WithDecryption=True,
    )
    assert captured_urls == ["postgresql://user:pass@ep-demo.neon.tech/neondb"]


def test_lambda_handler_desabilita_adzuna_e_google_jobs_por_padrao(tmp_path, monkeypatch):
    monkeypatch.setenv("DATABASE_URL", "postgresql://user:pass@ep-demo.neon.tech/neondb")
    monkeypatch.delenv("ENABLE_ADZUNA", raising=False)
    monkeypatch.delenv("ENABLE_GOOGLE_JOBS", raising=False)
    monkeypatch.delenv("ENABLE_JOOBLE", raising=False)

    db_mock = DatabaseManager(db_path=str(tmp_path / "lambda_test.db"), database_url="")
    captured_pipeline_kwargs = {}

    def fake_pipeline(**kwargs):
        captured_pipeline_kwargs.update(kwargs)
        return []

    fake_freela = MagicMock()
    fake_freela.buscar_sob_demanda.return_value = {
        "coletadas": 3,
        "novas_salvas": 2,
        "duplicadas": 1,
        "expiradas": 0,
        "erros_por_fonte": {},
    }

    res = handler(
        db_factory=lambda url: db_mock,
        pipeline_fn=fake_pipeline,
        freelance_service_factory=lambda target_db: fake_freela,
        cleanup_fn=lambda target_db: 4,
    )

    assert res["statusCode"] == 200
    assert captured_pipeline_kwargs["incluir_adzuna"] is False
    assert captured_pipeline_kwargs["incluir_google_jobs"] is False
    assert captured_pipeline_kwargs["incluir_jooble"] is True
    assert captured_pipeline_kwargs["gerar_relatorio"] is False
    assert res["freelance"]["novas_salvas"] == 2
    assert res["encerradas_descartadas"] == 4


def test_lambda_handler_respeita_flags_e_isola_falha_parcial(tmp_path, monkeypatch):
    monkeypatch.setenv("DATABASE_URL", "postgresql://user:pass@ep-demo.neon.tech/neondb")
    monkeypatch.setenv("ENABLE_ADZUNA", "true")
    monkeypatch.setenv("ENABLE_GOOGLE_JOBS", "1")
    monkeypatch.setenv("ENABLE_JOOBLE", "false")

    db_mock = DatabaseManager(db_path=str(tmp_path / "lambda_partial.db"), database_url="")
    captured = {}

    def failing_pipeline(**kwargs):
        captured.update(kwargs)
        raise RuntimeError("Erro simulado em Empregos")

    fake_freela = MagicMock()
    fake_freela.buscar_sob_demanda.return_value = {
        "coletadas": 1,
        "novas_salvas": 1,
        "duplicadas": 0,
        "expiradas": 0,
        "erros_por_fonte": {},
    }

    res = handler(
        db_factory=lambda url: db_mock,
        pipeline_fn=failing_pipeline,
        freelance_service_factory=lambda target_db: fake_freela,
        cleanup_fn=lambda target_db: 1,
    )

    assert captured["incluir_adzuna"] is True
    assert captured["incluir_google_jobs"] is True
    assert captured["incluir_jooble"] is False
    assert res["statusCode"] == 200
    assert "empregos" in res["erros"]
    assert res["freelance"]["ok"] is True
    assert res["freelance"]["novas_salvas"] == 1
    assert res["encerradas_descartadas"] == 1
