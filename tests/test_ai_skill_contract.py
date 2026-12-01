"""Testes de contrato para a skill `.agents/skills/analisar-vagas/SKILL.md`."""

from pathlib import Path
import yaml

SKILL_PATH = Path(".agents/skills/analisar-vagas/SKILL.md")


def test_skill_analisar_vagas_possui_frontmatter_e_comandos_validos():
    assert SKILL_PATH.is_file(), f"Skill esperada em {SKILL_PATH}"
    content = SKILL_PATH.read_text(encoding="utf-8")

    assert content.startswith("---\n")
    _, frontmatter_raw, body = content.split("---\n", 2)
    meta = yaml.safe_load(frontmatter_raw)

    assert meta["name"] == "analisar-vagas"
    assert isinstance(meta.get("description"), str) and len(meta["description"]) > 20

    # Confirma referência ao módulo CLI real existente e às regras principais
    assert "src.services.ai_matching_service" in body
    assert Path("src/services/ai_matching_service.py").is_file()
    for token in ("resumo", "extrair-lote", "salvar-pareceres", "ALTA", "MEDIA", "BAIXA", "EMPREGO", "FREELANCE"):
        assert token in body
