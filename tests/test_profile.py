"""Testes unitários para o módulo de perfil de usuário (`src/profile.py`)."""

from pathlib import Path
import yaml

from src.profile import UserProfile, compute_profile_hash, load_profile, save_profile


def test_load_profile_faz_fallback_para_template_sem_criar_arquivo(tmp_path):
    perfil_path = tmp_path / "config" / "perfil.yaml"
    example_path = Path("config/perfil.example.yaml")

    state = load_profile(profile_path=perfil_path, example_path=example_path)

    assert state.salvo is False
    assert state.origem == "template"
    assert state.erro is None
    assert not perfil_path.exists()
    assert state.profile.elegibilidade_formacao.curso == "Análise e Desenvolvimento de Sistemas"
    assert "Python" in state.profile.competencias_tecnicas.domino


def test_save_and_load_profile_round_trip(tmp_path):
    perfil_path = tmp_path / "perfil.yaml"
    example_path = tmp_path / "perfil.example.yaml"

    perfil = UserProfile()
    perfil.elegibilidade_formacao.curso = "Banco de Dados"
    perfil.elegibilidade_formacao.semestre_atual = 3
    perfil.experiencia_portfolio.meses_experiencia_ti = 6
    perfil.competencias_tecnicas.domino = ["SQL", "Python", "PostgreSQL"]
    perfil.logistica_preferencias.aceita_escala_6x1 = False

    saved_hash = save_profile(perfil, profile_path=perfil_path)
    assert perfil_path.is_file()

    loaded = load_profile(profile_path=perfil_path, example_path=example_path)
    assert loaded.salvo is True
    assert loaded.origem == "arquivo"
    assert loaded.erro is None
    assert loaded.perfil_hash == saved_hash
    assert loaded.profile.elegibilidade_formacao.curso == "Banco de Dados"
    assert loaded.profile.competencias_tecnicas.domino == ["SQL", "Python", "PostgreSQL"]


def test_compute_profile_hash_estavel_para_chaves_e_espacos_mas_muda_em_alteracao_real(tmp_path):
    p1 = UserProfile()
    p1.elegibilidade_formacao.curso = " Ciência da   Computação "
    p1.competencias_tecnicas.domino = [" Python ", "SQL"]

    p2 = UserProfile()
    p2.elegibilidade_formacao.curso = "Ciência da Computação"
    p2.competencias_tecnicas.domino = ["Python", "SQL"]

    assert compute_profile_hash(p1) == compute_profile_hash(p2)

    # Reordenação de chaves no YAML não altera o hash
    yaml_a = tmp_path / "a.yaml"
    yaml_b = tmp_path / "b.yaml"
    yaml_a.write_text(
        yaml.safe_dump({"idiomas": {"espanhol": "BASICO"}, "competencias_tecnicas": {"domino": ["SQL"]}}),
        encoding="utf-8",
    )
    yaml_b.write_text(
        yaml.safe_dump({"competencias_tecnicas": {"domino": ["SQL"]}, "idiomas": {"espanhol": "BASICO"}}),
        encoding="utf-8",
    )
    assert load_profile(yaml_a, example_path=tmp_path / "none.yaml").perfil_hash == load_profile(
        yaml_b, example_path=tmp_path / "none.yaml"
    ).perfil_hash

    # Alteração semântica muda o hash
    p2.experiencia_portfolio.meses_experiencia_ti = 12
    assert compute_profile_hash(p1) != compute_profile_hash(p2)


def test_load_profile_invalido_retorna_erro_sem_quebrar(tmp_path):
    perfil_path = tmp_path / "perfil_invalido.yaml"
    perfil_path.write_text("experiencia_portfolio:\n  meses_experiencia_ti: nao_e_numero\n", encoding="utf-8")

    state = load_profile(profile_path=perfil_path, example_path=Path("config/perfil.example.yaml"))

    assert state.salvo is False
    assert state.erro is not None
    assert "Erro ao ler perfil" in state.erro
    assert isinstance(state.profile, UserProfile)
