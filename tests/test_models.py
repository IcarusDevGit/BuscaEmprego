"""Testes para os modelos Pydantic de vagas."""

import pytest
from src.models import VagaRaw, Vaga


def test_vaga_raw_instantiation():
    raw = VagaRaw(
        fonte="gupy",
        id_externo="12345",
        titulo="Estágio em Banco de Dados",
        empresa="Tech Solutions",
        localizacao="São Paulo, SP",
        modalidade="HIBRIDO",
        salario_bruto_texto="R$ 1.800,00",
        salario_min=1800.0,
        salario_max=1800.0,
        link="https://empresa.gupy.io/job/12345",
        descricao="Conhecimentos em SQL e PostgreSQL",
        atributos_extras={"department": "TI"}
    )
    assert raw.fonte == "gupy"
    assert raw.titulo == "Estágio em Banco de Dados"
    assert raw.salario_min == 1800.0
    assert raw.atributos_extras["department"] == "TI"


def test_vaga_instantiation_defaults():
    vaga = Vaga(
        hash_uid="abc123hash",
        titulo="Analista de Dados Júnior",
        empresa="DataCorp",
        link="https://datacorp.com/vaga/1",
        fonte="adzuna"
    )
    assert vaga.status == "NOVA"
    assert vaga.prioridade == 2
    assert vaga.categoria == "GERAL"
    assert vaga.motivo_descarte is None
    assert vaga.descricao is None
    assert vaga.atributos_extras == {}

