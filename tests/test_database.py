"""Testes para o gerenciador de banco de dados híbrido."""

import os
import pytest
from src.models import Vaga
from src.database import DatabaseManager


@pytest.fixture
def temp_db(tmp_path):
    db_file = tmp_path / "test_vagas.db"
    return DatabaseManager(db_path=str(db_file))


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
        atributos_extras={"skills": ["SQL", "Postgres"]}
    )

    # Primeira inserção deve retornar True
    inserido = temp_db.salvar_vaga(vaga)
    assert inserido is True

    # Inserção duplicada deve retornar False (idempotente)
    inserido_novamente = temp_db.salvar_vaga(vaga)
    assert inserido_novamente is False

    # Consulta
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
        fonte="adzuna"
    )
    temp_db.salvar_vaga(vaga)

    atualizado = temp_db.atualizar_status("hash_002", "CANDIDATADO")
    assert atualizado is True

    vagas = temp_db.listar_vagas(status="CANDIDATADO")
    assert len(vagas) == 1
    assert vagas[0].hash_uid == "hash_002"

