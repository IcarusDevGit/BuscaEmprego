"""Testes unitários dos helpers de UI para filtros e pareceres IA (`src/matching_ui.py`)."""

from src.matching_ui import (
    IA_COMPAT_OPTIONS,
    filtrar_por_compatibilidade_ia,
    format_ia_badge,
    format_ia_details,
    is_analise_desatualizada,
)
from src.models import Vaga


def _vaga(
    uid: str,
    comp: str = None,
    score: int = None,
    perfil_hash: str = None,
    resumo: str = None,
    fortes=None,
    gaps=None,
) -> Vaga:
    return Vaga(
        hash_uid=uid,
        titulo=f"Vaga {uid}",
        empresa="Empresa",
        categoria="TI_BANCO_DADOS",
        prioridade=1,
        link=f"https://example.com/{uid}",
        fonte="gupy",
        ia_compatibilidade=comp,
        ia_score=score,
        ia_perfil_hash=perfil_hash,
        ia_resumo=resumo,
        ia_pontos_fortes=fortes or [],
        ia_gaps=gaps or [],
    )


def test_filtrar_por_compatibilidade_ia_e_ordenacao():
    vagas = [
        _vaga("v-media", comp="MEDIA", score=65),
        _vaga("v-sem", comp=None, score=None),
        _vaga("v-alta", comp="ALTA", score=92),
        _vaga("v-baixa", comp="BAIXA", score=25),
    ]

    assert IA_COMPAT_OPTIONS == ["Todas", "🟢 Alta", "🟡 Média", "🔴 Baixa", "⏳ Não analisada"]

    todas = filtrar_por_compatibilidade_ia(vagas, filtro_ia="Todas", ordenar_por_score=True)
    assert [v.hash_uid for v in todas] == ["v-alta", "v-media", "v-baixa", "v-sem"]

    so_alta = filtrar_por_compatibilidade_ia(vagas, filtro_ia="🟢 Alta")
    assert [v.hash_uid for v in so_alta] == ["v-alta"]

    nao_analisada = filtrar_por_compatibilidade_ia(vagas, filtro_ia="⏳ Não analisada")
    assert [v.hash_uid for v in nao_analisada] == ["v-sem"]


def test_format_ia_details_escapa_cifrao_e_detecta_hash_antigo():
    v_atual = _vaga(
        "v1",
        comp="ALTA",
        score=88,
        perfil_hash="hash-atual",
        resumo="Orçamento $300 compatível.",
        fortes=["Python", "SQL"],
        gaps=["Desejável Docker"],
    )
    v_antiga = _vaga("v2", comp="MEDIA", score=60, perfil_hash="hash-antigo")
    v_sem = _vaga("v3")

    assert format_ia_badge(v_atual) == "🟢 Alta (88/100)"
    assert format_ia_badge(v_sem) is None
    assert is_analise_desatualizada(v_atual, "hash-atual") is False
    assert is_analise_desatualizada(v_antiga, "hash-atual") is True

    detalhes = format_ia_details(v_atual, active_profile_hash="hash-atual")
    assert detalhes is not None
    assert "\\$300" in detalhes["resumo"]
    assert detalhes["desatualizada"] is False
    assert detalhes["pontos_fortes"] == ["Python", "SQL"]
    assert detalhes["gaps"] == ["Desejável Docker"]
