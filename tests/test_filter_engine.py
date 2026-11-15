"""Testes unitários para o motor de filtros e classificação."""

import pytest
from src.models import VagaRaw
from src.filter_engine import FilterEngine


@pytest.fixture
def engine():
    return FilterEngine(config_path="config/filtros.yaml")


def test_eliminatorio_titulo_descarta(engine):
    vaga_raw = VagaRaw(
        fonte="gupy",
        id_externo="1",
        titulo="Desenvolvedor Python Sênior",
        empresa="Empresa A",
        localizacao="Rio de Janeiro, RJ",
        link="https://site.com/1"
    )
    vaga = engine.avaliar(vaga_raw)
    assert vaga.status == "DESCARTADA"
    assert "termo eliminatório" in vaga.motivo_descarte.lower()
    assert "sênior" in vaga.motivo_descarte.lower()


def test_eliminatorio_descricao_contextual_aceita_mentoria(engine):
    # Deve aceitar porque "sênior" aqui é apenas menção de mentoria, não requisito de X anos
    vaga_raw = VagaRaw(
        fonte="gupy",
        id_externo="2",
        titulo="Estagiário de Banco de Dados",
        empresa="Empresa B",
        localizacao="São Paulo, SP",  # TI aceita qualquer estado do Brasil
        descricao="Você terá mentoria próxima com desenvolvedores seniores da equipe e aprenderá SQL.",
        link="https://site.com/2"
    )
    vaga = engine.avaliar(vaga_raw)
    assert vaga.status == "NOVA"
    assert vaga.categoria == "TI_BANCO_DADOS"
    assert vaga.prioridade == 1


def test_eliminatorio_descricao_contextual_descarta_anos_experiencia(engine):
    vaga_raw = VagaRaw(
        fonte="gupy",
        id_externo="3",
        titulo="Analista de Dados Júnior",
        empresa="Empresa C",
        localizacao="Rio de Janeiro, RJ",
        descricao="Requisitos obrigatórios: mínimo de 5 anos de experiência comprovada com Postgres.",
        link="https://site.com/3"
    )
    vaga = engine.avaliar(vaga_raw)
    assert vaga.status == "DESCARTADA"
    assert "padrão impeditivo" in vaga.motivo_descarte.lower()


def test_piso_salarial_valida_corretamente(engine):
    # Abaixo do piso (R$ 1500)
    vaga_baixa = VagaRaw(
        fonte="adzuna",
        id_externo="4",
        titulo="Auxiliar de Escritório",
        empresa="Empresa D",
        localizacao="Rio de Janeiro, RJ",
        salario_min=1200.0,
        salario_max=1200.0,
        link="https://site.com/4"
    )
    vaga1 = engine.avaliar(vaga_baixa)
    assert vaga1.status == "DESCARTADA"
    assert "abaixo do piso" in vaga1.motivo_descarte.lower()

    # Acima do piso (R$ 1800) e no RJ
    vaga_ok = VagaRaw(
        fonte="adzuna",
        id_externo="5",
        titulo="Auxiliar Administrativo",
        empresa="Empresa E",
        localizacao="Rio de Janeiro, RJ",
        salario_min=1800.0,
        salario_max=2000.0,
        link="https://site.com/5"
    )
    vaga2 = engine.avaliar(vaga_ok)
    assert vaga2.status == "NOVA"
    assert vaga2.categoria == "GERAL"
    assert vaga2.prioridade == 2

    # Salário a combinar (None) no RJ não descarta
    vaga_combinar = VagaRaw(
        fonte="adzuna",
        id_externo="6",
        titulo="Assistente de Logística",
        empresa="Empresa F",
        localizacao="Niterói, RJ",
        salario_bruto_texto="A combinar",
        link="https://site.com/6"
    )
    vaga3 = engine.avaliar(vaga_combinar)
    assert vaga3.status == "NOVA"
    assert vaga3.categoria == "GERAL"


def test_localizacao_ti_nacional_e_remoto_aceitos(engine):
    # TI em São Paulo (deve aceitar)
    vaga_sp = VagaRaw(
        fonte="gupy",
        id_externo="ti_sp",
        titulo="Analista de Dados Júnior",
        empresa="Tech SP",
        localizacao="São Paulo, SP",
        descricao="SQL e modelagem de dados.",
        link="https://site.com/ti_sp"
    )
    assert engine.avaliar(vaga_sp).status == "NOVA"

    # TI em Curitiba / PR (deve aceitar)
    vaga_pr = VagaRaw(
        fonte="gupy",
        id_externo="ti_pr",
        titulo="Estágio em Banco de Dados",
        empresa="Tech PR",
        localizacao="Curitiba, PR",
        descricao="PostgreSQL e Python.",
        link="https://site.com/ti_pr"
    )
    assert engine.avaliar(vaga_pr).status == "NOVA"

    # TI 100% Remoto Brasil (deve aceitar)
    vaga_remota = VagaRaw(
        fonte="remotive",
        id_externo="ti_remoto",
        titulo="Junior SQL Developer",
        empresa="Remote BR",
        localizacao="Remoto",
        modalidade="REMOTO",
        descricao="Database queries and maintenance.",
        link="https://site.com/ti_remoto"
    )
    assert engine.avaliar(vaga_remota).status == "NOVA"


def test_localizacao_ti_internacional_descartada(engine):
    # TI no Uruguai / Montevideo (deve descartar)
    vaga_mvd = VagaRaw(
        fonte="gupy",
        id_externo="ti_mvd",
        titulo="Customer Support Jr (SQL)",
        empresa="Topaz Latam",
        localizacao="Montevideo, Uruguay",
        descricao="Conocimiento de SQL.",
        link="https://site.com/ti_mvd"
    )
    vaga_res = engine.avaliar(vaga_mvd)
    assert vaga_res.status == "DESCARTADA"
    assert "exterior" in vaga_res.motivo_descarte.lower()

    # TI nos Estados Unidos (deve descartar)
    vaga_usa = VagaRaw(
        fonte="remotive",
        id_externo="ti_usa",
        titulo="Database Administrator",
        empresa="US Tech",
        localizacao="United States",
        descricao="Database administration with Oracle and SQL.",
        link="https://site.com/ti_usa"
    )
    vaga_res2 = engine.avaliar(vaga_usa)
    assert vaga_res2.status == "DESCARTADA"
    assert "exterior" in vaga_res2.motivo_descarte.lower()


def test_localizacao_geral_rio_de_janeiro_aceita(engine):
    # Vaga geral no Rio de Janeiro Capital (deve aceitar)
    vaga_rio = VagaRaw(
        fonte="gupy",
        id_externo="geral_rio",
        titulo="Atendente de Loja",
        empresa="Varejo Carioca",
        localizacao="Rio de Janeiro, RJ",
        link="https://site.com/geral_rio"
    )
    assert engine.avaliar(vaga_rio).status == "NOVA"

    # Vaga geral na Baixada / Niterói (deve aceitar)
    vaga_metro = VagaRaw(
        fonte="gupy",
        id_externo="geral_niteroi",
        titulo="Recepcionista",
        empresa="Clínica Niterói",
        localizacao="Niterói, Rio de Janeiro",
        link="https://site.com/geral_niteroi"
    )
    assert engine.avaliar(vaga_metro).status == "NOVA"


def test_localizacao_geral_fora_do_rio_descartada(engine):
    # Vaga geral em São Paulo (deve descartar)
    vaga_sp = VagaRaw(
        fonte="gupy",
        id_externo="geral_sp",
        titulo="Operador de Atendimento",
        empresa="Serviços SP",
        localizacao="São Paulo, SP",
        link="https://site.com/geral_sp"
    )
    res_sp = engine.avaliar(vaga_sp)
    assert res_sp.status == "DESCARTADA"
    assert "fora da região do rio de janeiro" in res_sp.motivo_descarte.lower()


def test_eliminatorio_titulo_restaurante_lanchonete_descarta(engine):
    # Vaga de restaurante/lanchonete no Rio deve ser descartada por título eliminatório
    vaga_rest = VagaRaw(
        fonte="gupy",
        id_externo="rest_rj",
        titulo="Atendente de Restaurante 12x36",
        empresa="FastFood Carioca",
        localizacao="Rio de Janeiro, RJ",
        link="https://site.com/rest_rj"
    )
    res = engine.avaliar(vaga_rest)
    assert res.status == "DESCARTADA"
    assert "restaurante" in res.motivo_descarte.lower()

    # Vaga geral em Foz do Iguaçu / PR (deve descartar)
    vaga_pr = VagaRaw(
        fonte="gupy",
        id_externo="geral_pr",
        titulo="Atendente de Loja",
        empresa="Comércio Sul",
        localizacao="Foz do Iguaçu, Paraná",
        link="https://site.com/geral_pr"
    )
    res_pr = engine.avaliar(vaga_pr)
    assert res_pr.status == "DESCARTADA"
    assert "fora da região do rio de janeiro" in res_pr.motivo_descarte.lower()


def test_cargos_administrativos_com_mencao_a_dados_permanecem_geral(engine):
    # Auxiliar administrativo em SP que menciona LGPD/dados na descrição -> Deve ser GERAL e descartado por não ser RJ
    vaga_admin_sp = VagaRaw(
        fonte="gupy",
        id_externo="adm_sp",
        titulo="Auxiliar Administrativo",
        empresa="Escritório SP",
        localizacao="São Paulo, SP",
        descricao="Responsável pela inserção de dados no sistema e conformidade com a LGPD e proteção de dados.",
        link="https://site.com/adm_sp"
    )
    res_sp = engine.avaliar(vaga_admin_sp)
    assert res_sp.status == "DESCARTADA"
    assert "fora da região do rio de janeiro" in res_sp.motivo_descarte.lower()

    # O mesmo cargo no Rio de Janeiro -> Deve ser aceito como Prioridade 2
    vaga_admin_rj = VagaRaw(
        fonte="gupy",
        id_externo="adm_rj",
        titulo="Auxiliar Administrativo",
        empresa="Hospital RJ",
        localizacao="Rio de Janeiro, RJ",
        descricao="Alimentação de planilhas e dados cadastrais no sistema hospitalar.",
        link="https://site.com/adm_rj"
    )
    res_rj = engine.avaliar(vaga_admin_rj)
    assert res_rj.status == "NOVA"
    assert res_rj.categoria == "GERAL"
    assert res_rj.prioridade == 2


def test_telemarketing_prioridade_2_no_rio_aceita(engine):
    # Operador de telemarketing no Rio de Janeiro -> Deve ser aceito como Prioridade 2
    vaga_tele = VagaRaw(
        fonte="gupy",
        id_externo="tele_rj",
        titulo="Operador de Telemarketing Ativo",
        empresa="Call Center Rio",
        localizacao="Rio de Janeiro, RJ",
        salario_min=1600.0,
        link="https://site.com/tele_rj"
    )
    res = engine.avaliar(vaga_tele)
    assert res.status == "NOVA"
    assert res.categoria == "GERAL"
    assert res.prioridade == 2


def test_localizacao_ti_porto_alegre_nao_bloqueado(engine):
    # Vaga de TI em Porto Alegre/RS não deve ser confundida com Porto/Portugal
    vaga_poa = VagaRaw(
        fonte="gupy",
        id_externo="ti_poa",
        titulo="Analista de Banco de Dados",
        empresa="Sicredi",
        localizacao="Porto Alegre, Rio Grande do Sul",
        descricao="Administração de bancos relacionais SQL Server e PostgreSQL.",
        link="https://site.com/ti_poa"
    )
    res = engine.avaliar(vaga_poa)
    assert res.status == "NOVA"
    assert res.categoria == "TI_BANCO_DADOS"
    assert res.prioridade == 1


def test_avaliar_propaga_descricao_higienizada(engine):
    vaga_raw = VagaRaw(
        fonte="gupy",
        id_externo="desc_1",
        titulo="Desenvolvedor SQL Júnior",
        empresa="DataRio",
        localizacao="Rio de Janeiro, RJ",
        descricao="<p>Requisitos:</p><ul><li>SQL Server</li><li>Python</li></ul>",
        link="https://site.com/desc_1",
    )
    res = engine.avaliar(vaga_raw)
    assert res.status == "NOVA"
    assert res.descricao is not None
    assert "<p>" not in res.descricao
    assert "- SQL Server" in res.descricao
    assert "- Python" in res.descricao
