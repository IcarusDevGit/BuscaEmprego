"""Helpers de filtro, ordenação e formatação dos pareceres de compatibilidade IA na UI."""

from typing import Any, Dict, List, Optional, Union
from src.models import Vaga

IA_COMPAT_OPTIONS = [
    "Todas",
    "🟢 Alta",
    "🟡 Média",
    "🔴 Baixa",
    "⏳ Não analisada",
]

IA_OPTION_TO_LEVEL = {
    "🟢 alta": "ALTA",
    "alta": "ALTA",
    "🟡 média": "MEDIA",
    "🟡 media": "MEDIA",
    "média": "MEDIA",
    "media": "MEDIA",
    "🔴 baixa": "BAIXA",
    "baixa": "BAIXA",
    "⏳ não analisada": "NAO_ANALISADA",
    "⏳ nao analisada": "NAO_ANALISADA",
    "não analisada": "NAO_ANALISADA",
    "nao analisada": "NAO_ANALISADA",
    "nao_analisada": "NAO_ANALISADA",
}

_BADGE_MAP = {
    "ALTA": "🟢 Alta",
    "MEDIA": "🟡 Média",
    "BAIXA": "🔴 Baixa",
}


def _escape_md_dollars(text: str) -> str:
    return (text or "").replace("$", "\\$")


def _normalize_ia_selection(filtro_ia: Union[str, List[str], None]) -> set[str]:
    if not filtro_ia:
        return set()
    items = [filtro_ia] if isinstance(filtro_ia, str) else list(filtro_ia)
    niveis: set[str] = set()
    for item in items:
        norm = str(item or "").strip().lower()
        if not norm or norm == "todas":
            continue
        mapped = IA_OPTION_TO_LEVEL.get(norm)
        if mapped:
            niveis.add(mapped)
    return niveis


def filtrar_por_compatibilidade_ia(
    vagas: List[Vaga],
    filtro_ia: Union[str, List[str], None] = "Todas",
    ordenar_por_score: bool = False,
) -> List[Vaga]:
    """Filtra vagas por compatibilidade IA salva e opcionalmente ordena por maior score."""
    niveis = _normalize_ia_selection(filtro_ia)
    if not niveis:
        filtradas = list(vagas)
    else:
        filtradas = []
        for vaga in vagas:
            nivel = (vaga.ia_compatibilidade or "").strip().upper()
            chave = nivel if nivel in ("ALTA", "MEDIA", "BAIXA") else "NAO_ANALISADA"
            if chave in niveis:
                filtradas.append(vaga)

    if ordenar_por_score:
        filtradas.sort(
            key=lambda v: (
                1 if (v.ia_compatibilidade or "").upper() in ("ALTA", "MEDIA", "BAIXA") else 0,
                v.ia_score if v.ia_score is not None else -1,
            ),
            reverse=True,
        )

    return filtradas


def is_analise_desatualizada(vaga: Vaga, active_profile_hash: Optional[str]) -> bool:
    """Indica se o parecer IA salvo foi gerado com um `perfil_hash` anterior ao ativo."""
    if not (vaga.ia_compatibilidade and active_profile_hash):
        return False
    return (vaga.ia_perfil_hash or "") != active_profile_hash


def format_ia_badge(vaga: Vaga) -> Optional[str]:
    """Retorna selo formatado (`🟢 Alta (88/100)`) ou `None` se a vaga ainda não foi avaliada."""
    nivel = (vaga.ia_compatibilidade or "").strip().upper()
    rotulo = _BADGE_MAP.get(nivel)
    if not rotulo:
        return None
    if vaga.ia_score is not None:
        return f"{rotulo} ({vaga.ia_score}/100)"
    return rotulo


def format_ia_details(vaga: Vaga, active_profile_hash: Optional[str] = None) -> Optional[Dict[str, Any]]:
    """Retorna payload formatado para renderização do expander IA no card."""
    badge = format_ia_badge(vaga)
    if not badge:
        return None
    return {
        "badge": badge,
        "desatualizada": is_analise_desatualizada(vaga, active_profile_hash),
        "resumo": _escape_md_dollars(vaga.ia_resumo or ""),
        "pontos_fortes": [_escape_md_dollars(p) for p in (vaga.ia_pontos_fortes or [])],
        "gaps": [_escape_md_dollars(g) for g in (vaga.ia_gaps or [])],
        "analisada_em": vaga.ia_analisada_em or "",
    }
