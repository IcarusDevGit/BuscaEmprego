"""Testes dos helpers de interface para a aba `🛠️ Vagas Freelance`."""

import app
from app import (
    FREELANCE_FONTES,
    carregar_vagas_por_tipo,
    filtrar_vagas_freelance,
    format_description_state,
)
from src.database import DatabaseManager
from src.models import Vaga
from src.utils import format_batch_jobs


def _make_vaga(
    uid: str,
    titulo: str,
    fonte: str = "99freelas",
    tipo: str = "FREELANCE",
    status: str = "NOVA",
    salario: str = "USD 300 (Fixo)",
    descricao: str = None,
) -> Vaga:
    return Vaga(
        hash_uid=uid,
        titulo=titulo,
        empresa="Cliente Teste",
        localizacao="Remoto",
        modalidade="REMOTO",
        salario_texto=salario,
        categoria="FREELANCE" if tipo == "FREELANCE" else "TI_BANCO_DADOS",
        prioridade=1,
        link=f"https://example.com/{uid}",
        fonte=fonte,
        descricao=descricao,
        status=status,
        tipo_oportunidade=tipo,
    )


def test_carregar_vagas_isola_emprego_e_freelance(tmp_path):
    db = DatabaseManager(str(tmp_path / "ui.db"))
    db.salvar_vaga(_make_vaga("emp-1", "DBA SQL", fonte="gupy", tipo="EMPREGO"))
    db.salvar_vaga(_make_vaga("frl-1", "Scraper Python", fonte="99freelas", tipo="FREELANCE"))

    empregos = carregar_vagas_por_tipo(db, "EMPREGO")
    freelances = carregar_vagas_por_tipo(db, "FREELANCE")

    assert [v.hash_uid for v in empregos] == ["emp-1"]
    assert [v.hash_uid for v in freelances] == ["frl-1"]


def test_filtrar_vagas_freelance_por_status_fonte_e_texto():
    vagas = [
        _make_vaga("f1", "Automação Web com Python", fonte="99freelas", status="NOVA", descricao="Selenium e APIs"),
        _make_vaga("f2", "FastAPI Microservice", fonte="freelancer", status="FAVORITA", descricao="PostgreSQL"),
        _make_vaga("f3", "Bot Discord", fonte="reddit", status="DESCARTADA", descricao="Python"),
        _make_vaga("e1", "Estágio Python CLT", fonte="gupy", tipo="EMPREGO", status="NOVA"),
    ]

    ativas = filtrar_vagas_freelance(vagas, status_visao="ATIVAS")
    assert [v.hash_uid for v in ativas] == ["f1", "f2"]

    favoritas = filtrar_vagas_freelance(vagas, status_visao="FAVORITAS")
    assert [v.hash_uid for v in favoritas] == ["f2"]

    descartadas = filtrar_vagas_freelance(vagas, status_visao="DESCARTADAS")
    assert [v.hash_uid for v in descartadas] == ["f3"]

    por_fonte = filtrar_vagas_freelance(vagas, fontes_filtro=["freelancer"], status_visao="ATIVAS")
    assert [v.hash_uid for v in por_fonte] == ["f2"]

    por_texto = filtrar_vagas_freelance(vagas, texto_busca="automacao, postgresql", status_visao="ATIVAS")
    assert [v.hash_uid for v in por_texto] == ["f1", "f2"]


def test_freelance_descricao_e_copia_em_lote():
    v_com_desc = _make_vaga("f1", "ETL Pipeline", salario="USD 500 (Fixo)", descricao="Budget $500 via API")
    v_sem_desc = _make_vaga("f2", "SQL Fix", salario="GBP 30 /h", descricao=None)

    has_desc, desc_fmt = format_description_state(v_com_desc)
    assert has_desc is True
    assert "\\$500" in desc_fmt

    has_empty, fallback = format_description_state(v_sem_desc)
    assert has_empty is False
    assert "indisponíveis" in fallback

    lote = format_batch_jobs([v_com_desc, v_sem_desc])
    assert "USD 500 (Fixo)" in lote
    assert "GBP 30 /h" in lote
    assert set(FREELANCE_FONTES) == {"99freelas", "freelancer", "reddit", "himalayas"}
    assert callable(app.main)
