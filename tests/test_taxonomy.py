"""Testes unitários para validação do catálogo de taxonomia de cargos."""

from src.taxonomy import (
    load_taxonomy,
    get_macro_area_map,
    get_terms_for_selection,
    title_matches_terms,
)


def test_taxonomy_file_loads_all_13_macro_areas():
    data = load_taxonomy("config/categorias.yaml")
    assert "macro_areas" in data
    macro_areas = data["macro_areas"]
    assert len(macro_areas) == 13


def test_taxonomy_structure_has_required_fields():
    data = load_taxonomy("config/categorias.yaml")
    for area_key, area_val in data["macro_areas"].items():
        assert isinstance(area_val.get("nome"), str) and area_val["nome"].strip()
        assert "subcategorias" in area_val
        assert len(area_val["subcategorias"]) >= 2

        for sub_key, sub_val in area_val["subcategorias"].items():
            assert isinstance(sub_val.get("nome"), str) and sub_val["nome"].strip()
            termos = sub_val.get("termos_busca")
            assert isinstance(termos, list) and len(termos) >= 2
            assert all(isinstance(t, str) and t.strip() for t in termos)


def test_get_terms_for_selection_and_matching():
    data = load_taxonomy("config/categorias.yaml")
    area_map = get_macro_area_map(data)
    assert "Logística, Armazenagem & Transporte" in area_map

    terms = get_terms_for_selection(
        data,
        macro_area_name="Logística, Armazenagem & Transporte",
        subcategory_name="Almoxarifado & Estoque"
    )
    assert "almoxarife" in terms
    assert "estoquista" in terms

    assert title_matches_terms("Estoquista Noturno - Loja RJ", terms) is True
    assert title_matches_terms("Desenvolvedor Python Pleno", terms) is False
