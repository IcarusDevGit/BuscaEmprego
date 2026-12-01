"""Testes automatizados para migração idempotente de SQLite local para banco remoto."""

import pytest

from scripts.migrate_sqlite_to_postgres import migrate_sqlite_to_postgres
from src.database import DatabaseManager
from src.models import Vaga


def _vaga_teste(uid: str, status: str = "NOVA", com_ia: bool = False) -> Vaga:
    return Vaga(
        hash_uid=uid,
        titulo=f"Vaga {uid}",
        empresa="Empresa Teste",
        localizacao="Remoto",
        modalidade="REMOTO",
        categoria="TI_BANCO_DADOS",
        prioridade=1,
        link=f"https://example.com/{uid}",
        fonte="gupy",
        descricao="SQL e Python",
        status=status,
        motivo_descarte="Motivo manual" if status == "DESCARTADA" else None,
        ia_compatibilidade="ALTA" if com_ia else None,
        ia_score=90 if com_ia else None,
        ia_resumo="Aderente" if com_ia else None,
        ia_pontos_fortes=["SQL"] if com_ia else [],
        ia_gaps=["Docker"] if com_ia else [],
        ia_perfil_hash="hash-1" if com_ia else None,
    )


def test_migracao_sqlite_para_destino_idempotente(tmp_path):
    src_path = str(tmp_path / "origem.db")
    dst_path = str(tmp_path / "destino.db")

    src_db = DatabaseManager(db_path=src_path, database_url="")
    src_db.salvar_vagas_lote([
        _vaga_teste("v1", status="NOVA", com_ia=True),
        _vaga_teste("v2", status="FAVORITA", com_ia=True),
        _vaga_teste("v3", status="DESCARTADA", com_ia=False),
    ])

    dst_db = DatabaseManager(db_path=dst_path, database_url="")

    # Primeira execução migra os 3 registros preservando status e IA
    res1 = migrate_sqlite_to_postgres(sqlite_path=src_path, batch_size=2, target_db=dst_db)
    assert res1 == {"total_origem": 3, "inseridas": 3, "ja_existentes": 0}

    migradas = {v.hash_uid: v for v in dst_db.listar_vagas()}
    assert migradas["v1"].status == "NOVA"
    assert migradas["v1"].ia_compatibilidade == "ALTA"
    assert migradas["v1"].ia_score == 90
    assert migradas["v2"].status == "FAVORITA"
    assert migradas["v3"].status == "DESCARTADA"
    assert migradas["v3"].motivo_descarte == "Motivo manual"

    # Segunda execução não duplica nem sobrescreve status manuais
    res2 = migrate_sqlite_to_postgres(sqlite_path=src_path, batch_size=2, target_db=dst_db)
    assert res2 == {"total_origem": 3, "inseridas": 0, "ja_existentes": 3}
    assert len(dst_db.listar_vagas()) == 3


def test_migracao_falha_sem_database_url(tmp_path, monkeypatch):
    monkeypatch.delenv("DATABASE_URL", raising=False)
    monkeypatch.chdir(tmp_path)
    with pytest.raises(ValueError, match="DATABASE_URL"):
        migrate_sqlite_to_postgres(sqlite_path=str(tmp_path / "origem.db"), database_url=None)
