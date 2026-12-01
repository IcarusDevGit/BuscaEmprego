"""Testes para o gerenciador de banco de dados dual (SQLite e PostgreSQL)."""

import sys
import types
import pytest
from src.models import Vaga
from src import database as db_module
from src.database import DatabaseManager


@pytest.fixture
def temp_db(tmp_path):
    db_file = tmp_path / "test_vagas.db"
    return DatabaseManager(db_path=str(db_file))


def _make_vaga(
    hash_uid: str,
    titulo: str = "Analista SQL",
    status: str = "NOVA",
    descricao: str | None = "Requisitos: SQL",
    prioridade: int = 1,
) -> Vaga:
    return Vaga(
        hash_uid=hash_uid,
        titulo=titulo,
        empresa="DataLabs",
        localizacao="Remoto",
        modalidade="REMOTO",
        categoria="TI_BANCO_DADOS",
        prioridade=prioridade,
        link=f"https://datalabs.com/vaga/{hash_uid}",
        fonte="gupy",
        descricao=descricao,
        status=status,
    )


def test_init_db_and_insert_vaga(temp_db):
    vaga = Vaga(
        hash_uid="hash_001",
        titulo="Estágio em Administração de Banco de Dados",
        empresa="DataLabs",
        localizacao="Remoto",
        modalidade="REMOTO",
        salario_min=1800.0,
        salario_max=2000.0,
        salario_texto="R$ 1.800 a R$ 2.000",
        categoria="TI_BANCO_DADOS",
        prioridade=1,
        link="https://datalabs.com/vaga/1",
        fonte="gupy",
        atributos_extras={"skills": ["SQL", "Postgres"]},
    )

    assert temp_db.salvar_vaga(vaga) is True
    assert temp_db.salvar_vaga(vaga) is False

    vagas = temp_db.listar_vagas(status="NOVA")
    assert len(vagas) == 1
    assert vagas[0].hash_uid == "hash_001"
    assert vagas[0].atributos_extras["skills"] == ["SQL", "Postgres"]


def test_update_status(temp_db):
    vaga = Vaga(
        hash_uid="hash_002",
        titulo="Assistente Administrativo",
        empresa="Empresa X",
        link="https://empresax.com/vaga/2",
        fonte="adzuna",
    )
    temp_db.salvar_vaga(vaga)

    assert temp_db.atualizar_status("hash_002", "CANDIDATADO") is True
    assert temp_db.atualizar_status("inexistente", "FAVORITA") is False

    vagas = temp_db.listar_vagas(status="CANDIDATADO")
    assert len(vagas) == 1
    assert vagas[0].hash_uid == "hash_002"


def test_salvar_vagas_lote_misto_preserva_status_e_ia(temp_db):
    v_nova = _make_vaga("u-nova", status="NOVA", descricao=None)
    v_fav = _make_vaga("u-fav", status="NOVA", descricao=None)
    assert temp_db.salvar_vagas_lote([v_nova, v_fav]) == {
        "inseridas": 2,
        "novas_inseridas": 2,
        "duplicadas": 0,
    }
    assert temp_db.atualizar_status("u-fav", "FAVORITA") is True
    assert temp_db.salvar_analise_ia(
        hash_uid="u-nova",
        compatibilidade="ALTA",
        score=91,
        resumo="Ótima aderência.",
        pontos_fortes=["SQL"],
        gaps=[],
        perfil_hash="ph-1",
    )

    lote = [
        _make_vaga("u-inedita", titulo="DBA Jr", status="NOVA"),
        _make_vaga("u-inedita", titulo="DBA Jr", status="NOVA"),  # duplicata intra-lote
        _make_vaga("u-nova", titulo="Analista SQL", status="NOVA", descricao="SQL + Python"),
        _make_vaga("u-fav", titulo="Analista SQL", status="NOVA", descricao="SQL Avançado"),
    ]
    res = temp_db.salvar_vagas_lote(lote)
    assert res == {"inseridas": 1, "novas_inseridas": 1, "duplicadas": 3}

    por_id = {v.hash_uid: v for v in temp_db.listar_vagas()}
    assert set(por_id.keys()) == {"u-nova", "u-fav", "u-inedita"}
    assert por_id["u-nova"].ia_compatibilidade == "ALTA"
    assert por_id["u-nova"].ia_score == 91
    assert por_id["u-nova"].descricao == "SQL + Python"
    assert por_id["u-fav"].status == "FAVORITA"
    assert por_id["u-fav"].descricao == "SQL Avançado"


def test_salvar_analises_lote_e_atualizar_status_lote(temp_db):
    temp_db.salvar_vagas_lote([
        _make_vaga("a1"),
        _make_vaga("a2"),
        _make_vaga("a3"),
    ])

    res_ia = temp_db.salvar_analises_lote(
        [
            {
                "hash_uid": "a1",
                "compatibilidade": "ALTA",
                "score": 88,
                "resumo": "Excelente",
                "pontos_fortes": ["Python"],
                "gaps": [],
            },
            {
                "hash_uid": "nao-existe",
                "compatibilidade": "BAIXA",
                "score": 10,
                "resumo": "N/A",
            },
        ],
        perfil_hash="hash-p1",
    )
    assert res_ia == {"salvos": 1, "nao_encontrados": ["nao-existe"]}

    qtd_status = temp_db.atualizar_status_lote([
        ("a1", "FAVORITA", None),
        ("a2", "DESCARTADA", "Expirada"),
        ("a3", "NOVA", None),
    ])
    assert qtd_status == 3

    por_id = {v.hash_uid: v for v in temp_db.listar_vagas()}
    assert por_id["a1"].status == "FAVORITA"
    assert por_id["a1"].ia_compatibilidade == "ALTA"
    assert por_id["a2"].status == "DESCARTADA"
    assert por_id["a2"].motivo_descarte == "Expirada"


def test_database_url_postgres_dialect_and_init_once(monkeypatch):
    executed_sql = []

    class FakeCursor:
        def __init__(self):
            self._rows = []
            self.rowcount = 0

        def __enter__(self):
            return self

        def __exit__(self, exc_type, exc, tb):
            return False

        def execute(self, sql, params=None):
            executed_sql.append((sql.strip(), params))
            if "information_schema.columns" in sql:
                self._rows = [{"column_name": c} for c, _ in db_module._MIGRATION_COLUMNS]
            else:
                self._rows = []

        def executemany(self, sql, seq):
            executed_sql.append((sql.strip(), list(seq)))
            self.rowcount = len(seq)

        def fetchall(self):
            return list(self._rows)

    class FakeConn:
        def __init__(self):
            self.committed = False

        def cursor(self):
            return FakeCursor()

        def commit(self):
            self.committed = True

        def rollback(self):
            pass

        def close(self):
            pass

    fake_psycopg = types.ModuleType("psycopg")
    fake_rows = types.ModuleType("psycopg.rows")
    fake_rows.dict_row = object()
    fake_psycopg.rows = fake_rows
    fake_psycopg.connect = lambda url, row_factory=None, connect_timeout=10: FakeConn()

    monkeypatch.setitem(sys.modules, "psycopg", fake_psycopg)
    monkeypatch.setitem(sys.modules, "psycopg.rows", fake_rows)
    db_url = "postgresql://user:pass@ep-demo.neon.tech/neondb?sslmode=require"
    monkeypatch.setenv("DATABASE_URL", db_url)
    db_module._INITIALIZED_POSTGRES_URLS.discard(db_url)

    db1 = DatabaseManager()
    assert db1.is_postgres is True
    assert db1.backend == "postgres"
    ddl_count_after_first = len(executed_sql)
    assert any("BIGINT GENERATED BY DEFAULT AS IDENTITY" in sql for sql, _ in executed_sql)
    assert any("information_schema.columns" in sql for sql, _ in executed_sql)

    # Segunda instanciação no mesmo processo não repete DDL
    db2 = DatabaseManager()
    assert db2.is_postgres is True
    assert len(executed_sql) == ddl_count_after_first

    # Verifica tradução de placeholder ? -> %s em listar_vagas
    db2.listar_vagas(status="NOVA", tipo_oportunidade="EMPREGO")
    last_query, last_params = executed_sql[-1]
    assert "%s" in last_query
    assert "?" not in last_query
    assert last_params == ("NOVA", "EMPREGO")


def test_database_url_invalida_levanta_erro():
    with pytest.raises(ValueError):
        DatabaseManager(database_url="mysql://localhost/db")
