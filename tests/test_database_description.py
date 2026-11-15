"""Testes unitários para persistência e migração retrocompatível de descrição de vagas."""

import sqlite3
from app import format_description_state
from src.database import DatabaseManager
from src.models import Vaga


def _make_vaga(
    hash_uid: str = "uid_desc_1",
    titulo: str = "Analista de Dados",
    empresa: str = "DataTech",
    descricao: str | None = "Requisitos:\n- SQL\n- Python",
    status: str = "NOVA",
    motivo_descarte: str | None = None,
) -> Vaga:
    return Vaga(
        hash_uid=hash_uid,
        titulo=titulo,
        empresa=empresa,
        localizacao="Rio de Janeiro, RJ",
        modalidade="HIBRIDO",
        categoria="TI_BANCO_DADOS",
        prioridade=1,
        link=f"https://example.com/vagas/{hash_uid}",
        fonte="gupy",
        descricao=descricao,
        status=status,
        motivo_descarte=motivo_descarte,
    )


def test_salvar_e_listar_vaga_com_descricao(tmp_path):
    db = DatabaseManager(db_path=str(tmp_path / "vagas.db"))
    vaga = _make_vaga(descricao="Requisitos:\n- Python\n- PostgreSQL")

    assert db.salvar_vaga(vaga) is True
    vagas = db.listar_vagas()
    assert len(vagas) == 1
    assert vagas[0].descricao == "Requisitos:\n- Python\n- PostgreSQL"


def test_migracao_automatica_banco_legado_sem_coluna_descricao(tmp_path):
    db_file = str(tmp_path / "legado.db")
    with sqlite3.connect(db_file) as conn:
        conn.executescript(
            """
            CREATE TABLE vagas (
                id               INTEGER PRIMARY KEY AUTOINCREMENT,
                hash_uid         TEXT UNIQUE NOT NULL,
                titulo           TEXT NOT NULL,
                empresa          TEXT NOT NULL,
                localizacao      TEXT,
                modalidade       TEXT,
                salario_min      REAL,
                salario_max      REAL,
                salario_texto    TEXT,
                categoria        TEXT NOT NULL,
                prioridade       INTEGER NOT NULL,
                link             TEXT NOT NULL,
                fonte            TEXT NOT NULL,
                data_publicacao  TEXT,
                data_coleta      TEXT DEFAULT CURRENT_TIMESTAMP,
                status           TEXT DEFAULT 'NOVA',
                motivo_descarte  TEXT,
                atributos_extras TEXT
            );
            INSERT INTO vagas (hash_uid, titulo, empresa, categoria, prioridade, link, fonte, status)
            VALUES ('old_1', 'DBA Júnior', 'Banco Antigo', 'TI_BANCO_DADOS', 1, 'https://old/1', 'gupy', 'FAVORITA');
            """
        )

    db = DatabaseManager(db_path=db_file)
    vagas = db.listar_vagas()
    assert len(vagas) == 1
    assert vagas[0].hash_uid == "old_1"
    assert vagas[0].status == "FAVORITA"
    assert vagas[0].descricao is None


def test_recoleta_preenche_descricao_ausente_sem_alterar_triagem(tmp_path):
    db = DatabaseManager(db_path=str(tmp_path / "triagem.db"))

    fav_sem_desc = _make_vaga(hash_uid="fav_1", descricao=None)
    desc_sem_desc = _make_vaga(hash_uid="desc_1", descricao=None)
    db.salvar_vaga(fav_sem_desc)
    db.salvar_vaga(desc_sem_desc)
    db.atualizar_status("fav_1", "FAVORITA")
    db.atualizar_status("desc_1", "DESCARTADA", motivo_descarte="Salário baixo")

    # Recoleta traz descrição, porém status NOVA não deve sobrescrever FAVORITA/DESCARTADA
    assert db.salvar_vaga(_make_vaga(hash_uid="fav_1", descricao="Requisitos: SQL avançado", status="NOVA")) is False
    assert db.salvar_vaga(_make_vaga(hash_uid="desc_1", descricao="Requisitos: Excel", status="NOVA")) is False

    vagas_por_id = {v.hash_uid: v for v in db.listar_vagas()}
    assert vagas_por_id["fav_1"].status == "FAVORITA"
    assert vagas_por_id["fav_1"].descricao == "Requisitos: SQL avançado"

    assert vagas_por_id["desc_1"].status == "DESCARTADA"
    assert vagas_por_id["desc_1"].motivo_descarte == "Salário baixo"
    assert vagas_por_id["desc_1"].descricao == "Requisitos: Excel"


def test_format_description_state_oculta_dropdown_quando_indisponivel():
    vaga_sem_desc = _make_vaga(descricao=None)
    mostrar, texto = format_description_state(vaga_sem_desc)
    assert mostrar is False
    assert "Requisitos indisponíveis" in texto

    vaga_com_desc = _make_vaga(descricao="Salário R$ 5.000 a R$ 7.000")
    mostrar2, texto2 = format_description_state(vaga_com_desc)
    assert mostrar2 is True
    assert r"R\$ 5.000" in texto2
