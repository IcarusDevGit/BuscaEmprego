"""Extrator e normalizador de salários a partir de strings e números."""

import re
from typing import Optional, Tuple


def _parse_numeric_str(val_str: str) -> Optional[float]:
    """Converte string de número brasileiro (ex: '2.500,00' ou '2500') para float."""
    try:
        clean = val_str.replace(".", "").replace(",", ".")
        val = float(clean)
        return val if val > 0 else None
    except ValueError:
        return None


def parse_salary(
    salario_texto: Optional[str] = None,
    salario_min_raw: Optional[float] = None,
    salario_max_raw: Optional[float] = None
) -> Tuple[Optional[float], Optional[float], Optional[str]]:
    """
    Normaliza valores de salário.
    Trata valores <= 0 ou 'R$ 0,00' como None (Não Informado).
    Retorna (salario_min, salario_max, texto_formatado).
    """
    # 1. Se já recebemos floats válidos
    min_val = salario_min_raw if (salario_min_raw and salario_min_raw > 0) else None
    max_val = salario_max_raw if (salario_max_raw and salario_max_raw > 0) else None

    if min_val or max_val:
        texto = salario_texto
        if not texto:
            if min_val and max_val and min_val != max_val:
                texto = f"R$ {min_val:,.2f} a R$ {max_val:,.2f}"
            else:
                val = min_val or max_val
                texto = f"R$ {val:,.2f}"
        return min_val, max_val, texto

    if not salario_texto or not salario_texto.strip():
        return None, None, None

    texto = salario_texto.strip()
    texto_lower = texto.lower()

    # Se for expressamente neutro ou 0
    if any(termo in texto_lower for termo in ["combinar", "mercado", "competitivo", "confidencial"]):
        return None, None, "A combinar"

    # Encontra valores monetários (ex: R$ 2.500,00 ou 2500 ou 1.500)
    # Padrão: grupos de dígitos com ponto e/ou vírgula
    matches = re.findall(r"(?:r\$\s*)?(\d{1,3}(?:\.\d{3})*(?:,\d{1,2})?|\d+(?:,\d{1,2})?)", texto_lower)
    valores = []
    for m in matches:
        num = _parse_numeric_str(m)
        if num is not None and num > 0:
            valores.append(num)

    if not valores:
        return None, None, None

    if len(valores) == 1:
        v = valores[0]
        return v, v, f"R$ {v:,.2f}"

    v_min = min(valores)
    v_max = max(valores)
    return v_min, v_max, f"R$ {v_min:,.2f} a R$ {v_max:,.2f}"

