"""Testes unitários para o extrator e normalizador de salários."""

import pytest
from src.salary_parser import parse_salary


def test_parse_salary_zero_or_none():
    min_v, max_v, txt = parse_salary("R$ 0,00")
    assert min_v is None
    assert max_v is None
    assert txt is None

    min_v, max_v, txt = parse_salary(salario_min_raw=0.0)
    assert min_v is None
    assert max_v is None


def test_parse_salary_range():
    min_v, max_v, txt = parse_salary("R$ 2.500,00 a R$ 3.500,00")
    assert min_v == 2500.0
    assert max_v == 3500.0
    assert "2,500.00" in txt or "2500" in txt


def test_parse_salary_single_value():
    min_v, max_v, txt = parse_salary("Salário de R$ 1.800,00 CLT")
    assert min_v == 1800.0
    assert max_v == 1800.0


def test_parse_salary_a_combinar():
    min_v, max_v, txt = parse_salary("A combinar")
    assert min_v is None
    assert max_v is None
    assert txt == "A combinar"


def test_parse_salary_from_floats():
    min_v, max_v, txt = parse_salary(salario_min_raw=2200.0, salario_max_raw=2800.0)
    assert min_v == 2200.0
    assert max_v == 2800.0

