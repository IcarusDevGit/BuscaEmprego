"""Testes para os utilitários de sanitização e hashing."""

import os
import pytest
from src.utils import (
    sanitize_url,
    normalize_text,
    generate_hash_uid,
    load_env,
    clean_job_description,
)


def test_sanitize_url_removes_utm_and_tracking():
    dirty_url = "https://empresa.gupy.io/vaga/10?utm_source=linkedin&utm_medium=feed&ref=newsletter&cargo=dba"
    clean_url = sanitize_url(dirty_url)
    assert "utm_source" not in clean_url
    assert "utm_medium" not in clean_url
    assert "ref" not in clean_url
    assert "cargo=dba" in clean_url


def test_sanitize_url_without_params():
    url = "https://empresa.gupy.io/vaga/10"
    assert sanitize_url(url) == url


def test_generate_hash_uid_consistency():
    hash1 = generate_hash_uid("Tech Corp", "DBA Júnior", "https://vagas.com/123?utm_source=x")
    hash2 = generate_hash_uid("tech corp ", "dba júnior", "https://vagas.com/123?utm_campaign=y")
    assert hash1 == hash2


def test_generate_hash_uid_different_jobs():
    hash1 = generate_hash_uid("Tech Corp", "DBA Júnior", "123")
    hash2 = generate_hash_uid("Tech Corp", "DBA Pleno", "124")
    assert hash1 != hash2


def test_load_env_reads_file_and_sets_environ(tmp_path):
    env_file = tmp_path / ".env.test"
    env_file.write_text("ADZUNA_APP_ID=test_id_123\nADZUNA_APP_KEY='test_key_456'\n# Comentário\nOUTRA_VAR=\"valor_789\"\n", encoding="utf-8")
    
    # Remove se já existia
    os.environ.pop("ADZUNA_APP_ID", None)
    os.environ.pop("ADZUNA_APP_KEY", None)
    os.environ.pop("OUTRA_VAR", None)

    loaded = load_env(str(env_file))
    assert loaded["ADZUNA_APP_ID"] == "test_id_123"
    assert loaded["ADZUNA_APP_KEY"] == "test_key_456"
    assert loaded["OUTRA_VAR"] == "valor_789"
    assert os.environ.get("ADZUNA_APP_ID") == "test_id_123"
    assert os.environ.get("ADZUNA_APP_KEY") == "test_key_456"


def test_load_env_missing_file():
    loaded = load_env("arquivo_inexistente_12345.env")
    assert loaded == {}


def test_clean_job_description_strips_html_and_preserves_lists():
    raw = (
        "<h3>Requisitos&nbsp;Obrigat&oacute;rios</h3>"
        "<ul><li>Python 3.11+</li><li>SQL &amp; PostgreSQL</li></ul>"
        "<p>Desej&aacute;vel:<br/>Experi&ecirc;ncia com APIs.</p>"
    )
    cleaned = clean_job_description(raw)
    assert cleaned is not None
    assert "<h3>" not in cleaned
    assert "<li>" not in cleaned
    assert "Requisitos Obrigatórios" in cleaned
    assert "- Python 3.11+" in cleaned
    assert "- SQL & PostgreSQL" in cleaned
    assert "Desejável:\nExperiência com APIs." in cleaned


def test_clean_job_description_empty_returns_none():
    assert clean_job_description(None) is None
    assert clean_job_description("   <p><br/></p>  ") is None
    assert clean_job_description("") is None

