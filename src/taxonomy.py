"""Utilitários de carregamento e filtragem por taxonomia profissional."""

import re
from pathlib import Path
from typing import Any, Dict, List, Optional
import yaml


def load_taxonomy(config_path: str = "config/categorias.yaml") -> Dict[str, Any]:
    """Carrega a taxonomia completa de macro-áreas e subcategorias."""
    path = Path(config_path)
    if not path.is_file():
        return {"macro_areas": {}}
    with open(path, "r", encoding="utf-8") as f:
        data = yaml.safe_load(f) or {}
    return data


def get_macro_area_map(taxonomy: Dict[str, Any]) -> Dict[str, Dict[str, Any]]:
    """Retorna um mapa indexado pelo nome amigável da macro-área."""
    macro_areas = taxonomy.get("macro_areas", {})
    return {
        area_data["nome"]: area_data
        for area_data in macro_areas.values()
        if isinstance(area_data, dict) and "nome" in area_data
    }


def get_terms_for_selection(
    taxonomy: Dict[str, Any],
    macro_area_name: Optional[str] = None,
    subcategory_name: Optional[str] = None
) -> List[str]:
    """Retorna todos os termos de busca associados a uma macro-área e subcategoria."""
    area_map = get_macro_area_map(taxonomy)
    if not macro_area_name or macro_area_name not in area_map:
        return []

    subcategorias = area_map[macro_area_name].get("subcategorias", {})
    if subcategory_name and subcategory_name != "Todas":
        for sub_data in subcategorias.values():
            if sub_data.get("nome") == subcategory_name:
                return list(sub_data.get("termos_busca", []))
        return []

    # Todas as subcategorias da macro-área
    termos = []
    for sub_data in subcategorias.values():
        termos.extend(sub_data.get("termos_busca", []))
    return list(dict.fromkeys(termos))


def title_matches_terms(titulo: str, termos: List[str]) -> bool:
    """Verifica se o título da vaga corresponde a algum dos termos da taxonomia."""
    if not termos:
        return True
    titulo_lower = (titulo or "").lower()
    for termo in termos:
        termo_l = termo.lower().strip()
        if not termo_l:
            continue
        if re.search(r"\b" + re.escape(termo_l), titulo_lower):
            return True
    return False
