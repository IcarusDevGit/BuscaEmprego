"""Testes unitários para proteção de status FAVORITA e DESCARTADA no banco de dados."""

from src.database import DatabaseManager
from src.models import Vaga


def _make_vaga(hash_uid="uid_1", status="NOVA", motivo=None):
    return Vaga(
        hash_uid=hash_uid,
        titulo="Analista de Banco de Dados Jr",
        empresa="DataTech",
        localizacao="Rio de Janeiro",
        modalidade="PRESENCIAL",
        categoria="TI_BANCO_DADOS",
        prioridade=1,
        link="https://exemplo.com/vaga/1",
        fonte="gupy",
        status=status,
        motivo_descarte=motivo,
    )


def test_database_protects_favorita_and_descartada_on_reingestion(tmp_path):
    db = DatabaseManager(db_path=str(tmp_path / "test.db"))

    vaga_fav = _make_vaga(hash_uid="hash_fav")
    vaga_del = _make_vaga(hash_uid="hash_del")

    assert db.salvar_vaga(vaga_fav) is True
    assert db.salvar_vaga(vaga_del) is True

    # Usuário favorita uma e descarta outra
    assert db.atualizar_status("hash_fav", "FAVORITA") is True
    assert db.atualizar_status("hash_del", "DESCARTADA", motivo_descarte="Descartada manualmente pelo usuário") is True

    # Nova coleta tenta reinserir as mesmas vagas como NOVA
    assert db.salvar_vaga(_make_vaga(hash_uid="hash_fav", status="NOVA")) is False
    assert db.salvar_vaga(_make_vaga(hash_uid="hash_del", status="NOVA")) is False

    # Status e motivo devem permanecer intactos
    fav_salvas = db.listar_vagas(status="FAVORITA")
    assert len(fav_salvas) == 1
    assert fav_salvas[0].hash_uid == "hash_fav"

    del_salvas = db.listar_vagas(status="DESCARTADA")
    assert len(del_salvas) == 1
    assert del_salvas[0].hash_uid == "hash_del"
    assert del_salvas[0].motivo_descarte == "Descartada manualmente pelo usuário"


def test_database_restores_discarded_vaga_to_nova(tmp_path):
    db = DatabaseManager(db_path=str(tmp_path / "restore.db"))
    vaga = _make_vaga(hash_uid="hash_r")
    db.salvar_vaga(vaga)
    db.atualizar_status("hash_r", "DESCARTADA", motivo_descarte="Descartada manualmente pelo usuário")

    # Restaura
    assert db.atualizar_status("hash_r", "NOVA", motivo_descarte=None) is True
    novas = db.listar_vagas(status="NOVA")
    assert len(novas) == 1
    assert novas[0].motivo_descarte is None
