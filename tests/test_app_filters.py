"""Testes unitários para filtros múltiplos e combinações modalidade + localização na interface."""

from app import ajustar_pagina, extrair_opcoes_localizacao, filtrar_vagas
from src.models import Vaga


def _vaga(
    uid: str,
    titulo: str = "Analista de Dados",
    empresa: str = "Empresa X",
    localizacao: str = "Rio de Janeiro, RJ",
    modalidade: str = "PRESENCIAL",
    prioridade: int = 1,
    status: str = "NOVA",
) -> Vaga:
    return Vaga(
        hash_uid=uid,
        titulo=titulo,
        empresa=empresa,
        localizacao=localizacao,
        modalidade=modalidade,
        prioridade=prioridade,
        categoria="TI_BANCO_DADOS" if prioridade == 1 else "GERAL",
        link=f"https://example.com/{uid}",
        fonte="gupy",
        status=status,
    )


def test_filtro_combinado_remoto_ou_rj_sp_presencial_hibrido():
    v_remoto_curitiba = _vaga("r_cwb", localizacao="Curitiba, PR", modalidade="REMOTO")
    v_remoto_brasil = _vaga("r_br", localizacao="Brasil", modalidade="REMOTO")
    v_presencial_rj = _vaga("p_rj", localizacao="Rio de Janeiro, RJ", modalidade="PRESENCIAL")
    v_hibrido_sp = _vaga("h_sp", localizacao="São Paulo, SP", modalidade="HIBRIDO")
    v_presencial_bh = _vaga("p_bh", localizacao="Belo Horizonte, MG", modalidade="PRESENCIAL")
    v_hibrido_poa = _vaga("h_poa", localizacao="Porto Alegre, RS", modalidade="HIBRIDO")

    vagas = [v_remoto_curitiba, v_remoto_brasil, v_presencial_rj, v_hibrido_sp, v_presencial_bh, v_hibrido_poa]

    filtradas = filtrar_vagas(
        vagas=vagas,
        taxonomy={},
        modalidade_filtro=["REMOTO", "HIBRIDO", "PRESENCIAL"],
        localizacao_busca=["Rio de Janeiro", "Sao Paulo"],
        remoto_ignora_local=True,
    )
    assert [v.hash_uid for v in filtradas] == ["r_cwb", "r_br", "p_rj", "h_sp"]


def test_filtro_remoto_respeita_localizacao_quando_flag_desativada():
    v_remoto_sp = _vaga("r_sp", localizacao="São Paulo, SP", modalidade="REMOTO")
    v_remoto_mg = _vaga("r_mg", localizacao="Belo Horizonte, MG", modalidade="REMOTO")

    filtradas = filtrar_vagas(
        vagas=[v_remoto_sp, v_remoto_mg],
        taxonomy={},
        modalidade_filtro=["REMOTO"],
        localizacao_busca=["São Paulo"],
        remoto_ignora_local=False,
    )
    assert [v.hash_uid for v in filtradas] == ["r_sp"]


def test_filtros_multiplos_texto_prioridade_e_taxonomia():
    taxonomy = {
        "macro_areas": {
            "ti": {
                "nome": "TI & Dados",
                "subcategorias": {
                    "dba": {"nome": "DBA", "termos_busca": ["dba", "sql"]},
                    "dev": {"nome": "Dev", "termos_busca": ["python"]},
                },
            },
            "log": {
                "nome": "Logística",
                "subcategorias": {
                    "almox": {"nome": "Almoxarifado", "termos_busca": ["almoxarife"]},
                },
            },
        }
    }

    v1 = _vaga("1", titulo="DBA Júnior", prioridade=1)
    v2 = _vaga("2", titulo="Desenvolvedor Python", prioridade=1)
    v3 = _vaga("3", titulo="Auxiliar de Almoxarife", prioridade=2)
    v4 = _vaga("4", titulo="Vendedor Externo", prioridade=2)

    # Múltiplas macro-áreas e prioridades
    res_areas = filtrar_vagas(
        [v1, v2, v3, v4],
        taxonomy=taxonomy,
        macro_area=["TI & Dados", "Logística"],
        prioridade_filtro=["Prioridade 1 (TI/Dados)", "Prioridade 2 (Geral/RJ)"],
    )
    assert [v.hash_uid for v in res_areas] == ["1", "2", "3"]

    # Subcategorias específicas de áreas distintas sem precisar escolher macro-área
    res_subs = filtrar_vagas(
        [v1, v2, v3, v4],
        taxonomy=taxonomy,
        macro_area=[],
        subcategoria=["DBA", "Almoxarifado"],
    )
    assert [v.hash_uid for v in res_subs] == ["1", "3"]

    # Múltiplos termos de texto separados por vírgula
    res_texto = filtrar_vagas([v1, v2, v3, v4], taxonomy={}, texto_busca="python, vendedor")
    assert [v.hash_uid for v in res_texto] == ["2", "4"]


def test_extrair_opcoes_localizacao_inclui_padroes_e_locais_unicos():
    vagas = [
        _vaga("1", localizacao="Niterói, RJ"),
        _vaga("2", localizacao="Rio de Janeiro"),
        _vaga("3", localizacao="Niterói, RJ"),
    ]
    opcoes = extrair_opcoes_localizacao(vagas)
    assert "Rio de Janeiro" in opcoes
    assert "São Paulo" in opcoes
    assert opcoes.count("Niterói, RJ") == 1


def test_ajustar_pagina_limites():
    assert ajustar_pagina(0, 5) == 1
    assert ajustar_pagina(3, 5) == 3
    assert ajustar_pagina(10, 5) == 5
    assert ajustar_pagina(4, 0) == 1


def test_cache_carregar_vagas_e_invalidacao_em_escrita(tmp_path):
    from unittest.mock import patch
    from app import atualizar_status_e_invalidar, carregar_vagas_por_tipo, invalidar_cache_vagas
    from src.database import DatabaseManager

    db = DatabaseManager(db_path=str(tmp_path / "cache_test.db"), database_url="")
    db.salvar_vaga(_vaga("cache-1", status="NOVA"))
    invalidar_cache_vagas()

    with patch.object(db, "listar_vagas", wraps=db.listar_vagas) as spy_listar:
        res1 = carregar_vagas_por_tipo(db, "EMPREGO", use_cache=True)
        res2 = carregar_vagas_por_tipo(db, "EMPREGO", use_cache=True)
        assert len(res1) == 1
        assert len(res2) == 1
        assert res1[0].status == "NOVA"
        assert spy_listar.call_count == 1

        atualizar_status_e_invalidar(db, "cache-1", "FAVORITA")
        res3 = carregar_vagas_por_tipo(db, "EMPREGO", use_cache=True)
        assert res3[0].status == "FAVORITA"
        assert spy_listar.call_count == 2
