"""Testes unitários de persistência para segregação EMPREGO vs FREELANCE."""

import sqlite3
from src.database import DatabaseManager
from src.models import Vaga, VagaRaw


def _criar_vaga(hash_uid: str, titulo: str, tipo_oportunidade: str = "EMPREGO", fonte: str = "gupy") -> Vaga:
    return Vaga(
        hash_uid=hash_uid,
        titulo=titulo,
        empresa="Empresa Teste",
        localizacao="Remoto",
        modalidade="REMOTO",
        categoria="TI_BANCO_DADOS",
        prioridade=1,
        link=f"https://example.com/{hash_uid}",
        fonte=fonte,
        tipo_oportunidade=tipo_oportunidade,
    )


def test_modelos_possuem_default_emprego():
    raw = VagaRaw(fonte="gupy", id_externo="1", titulo="Dev", empresa="ACME", link="https://acme.com/1")
    vaga = _criar_vaga("u1", "Dev")
    assert raw.tipo_oportunidade == "EMPREGO"
    assert vaga.tipo_oportunidade == "EMPREGO"


def test_migracao_banco_legado_preserva_vagas_como_emprego(tmp_path):
    db_file = tmp_path / "legado.db"
    with sqlite3.connect(db_file) as conn:
        conn.execute(
            """
            CREATE TABLE vagas (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                hash_uid TEXT UNIQUE NOT NULL,
                titulo TEXT NOT NULL,
                empresa TEXT NOT NULL,
                localizacao TEXT,
                modalidade TEXT,
                salario_min REAL,
                salario_max REAL,
                salario_texto TEXT,
                categoria TEXT NOT NULL,
                prioridade INTEGER NOT NULL,
                link TEXT NOT NULL,
                fonte TEXT NOT NULL,
                data_publicacao TEXT,
                data_coleta TEXT DEFAULT CURRENT_TIMESTAMP,
                status TEXT DEFAULT 'NOVA',
                motivo_descarte TEXT,
                atributos_extras TEXT
            )
            """
        )
        conn.execute(
            """
            INSERT INTO vagas (hash_uid, titulo, empresa, categoria, prioridade, link, fonte, status)
            VALUES ('legacy-1', 'DBA Júnior', 'Banco X', 'TI_BANCO_DADOS', 1, 'https://example.com/legacy', 'gupy', 'NOVA')
            """
        )

    db = DatabaseManager(str(db_file))
    vagas_emprego = db.listar_vagas(tipo_oportunidade="EMPREGO")
    vagas_freela = db.listar_vagas(tipo_oportunidade="FREELANCE")

    assert len(vagas_emprego) == 1
    assert vagas_emprego[0].hash_uid == "legacy-1"
    assert vagas_emprego[0].tipo_oportunidade == "EMPREGO"
    assert vagas_freela == []


def test_salvar_e_listar_filtrado_por_tipo_oportunidade(tmp_path):
    db = DatabaseManager(str(tmp_path / "vagas.db"))
    vaga_emprego = _criar_vaga("emp-1", "Analista SQL", tipo_oportunidade="EMPREGO", fonte="gupy")
    vaga_freela = _criar_vaga("frl-1", "Automação Python Scraping", tipo_oportunidade="FREELANCE", fonte="99freelas")

    assert db.salvar_vaga(vaga_emprego) is True
    assert db.salvar_vaga(vaga_freela) is True

    todas = db.listar_vagas()
    somente_emprego = db.listar_vagas(tipo_oportunidade="EMPREGO")
    somente_freela = db.listar_vagas(tipo_oportunidade="FREELANCE")

    assert {v.hash_uid for v in todas} == {"emp-1", "frl-1"}
    assert [v.hash_uid for v in somente_emprego] == ["emp-1"]
    assert [v.hash_uid for v in somente_freela] == ["frl-1"]
    assert somente_freela[0].tipo_oportunidade == "FREELANCE"
