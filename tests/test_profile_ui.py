"""Testes unitários dos helpers da aba `👤 Meu Perfil` (`src/profile_ui.py`)."""

from src.profile import ProfileState, UserProfile, compute_profile_hash, load_profile, save_profile
from src.profile_ui import (
    build_profile_from_form,
    csv_to_list,
    lines_to_list,
    list_to_csv,
    list_to_lines,
    profile_status_badge,
)


def test_conversores_texto_e_lista():
    assert csv_to_list("Python, SQL , , PostgreSQL ") == ["Python", "SQL", "PostgreSQL"]
    assert list_to_csv(["Python", "SQL"]) == "Python, SQL"
    assert lines_to_list("Projeto A\n\n  Projeto B  \n") == ["Projeto A", "Projeto B"]
    assert list_to_lines(["Linha 1", "Linha 2"]) == "Linha 1\nLinha 2"


def test_build_profile_from_form_e_persistencia(tmp_path):
    perfil = build_profile_from_form({
        "escolaridade_atual": "SUPERIOR_CURSANDO",
        "curso": "Sistemas de Informação",
        "instituicao": "UERJ",
        "status_curso": "CURSANDO",
        "semestre_atual": 4,
        "previsao_conclusao": "2027-07",
        "turno_livre": ["manha", "tarde"],
        "elegivel_pcd": False,
        "aceitar_banco_talentos": False,
        "meses_experiencia_ti": 6,
        "meses_experiencia_geral": 12,
        "cargos_anteriores_txt": "Jovem Aprendiz TI\nAtendente",
        "projetos_praticos_txt": "BuscaEmprego\nAPI FastAPI",
        "resumo_profissional": "Foco em dados e automação.",
        "stacks_domino": "Python, SQL",
        "stacks_intermediario": "PostgreSQL, Git",
        "stacks_basico": "Docker",
        "stacks_evitar": "SAP ABAP",
        "pacote_office_excel": "AVANCADO",
        "atendimento_sac_receptivo": True,
        "rotinas_administrativas": True,
        "telemarketing_ativo_vendas": False,
        "outras_habilidades_gerais": "Atendimento, Organização",
        "ingles_leitura": "AVANCADO",
        "ingles_escrita": "INTERMEDIARIO",
        "ingles_conversacao": "BASICO",
        "espanhol": "NENHUM",
        "tipos_oportunidade_alvo": ["EMPREGO", "FREELANCE"],
        "niveis_emprego_aceitos": ["ESTAGIO", "JUNIOR"],
        "modalidades_aceitas": ["REMOTO", "HIBRIDO"],
        "regioes_aceitas": "Rio de Janeiro, Niterói",
        "turnos_disponiveis": ["manha", "tarde"],
        "aceita_escala_6x1": False,
        "possui_cnh": True,
        "pretensao_minima_clt_brl": 1800.0,
        "ticket_minimo_freela_brl": 300.0,
        "ticket_minimo_freela_usd": 60.0,
        "disponibilidade_semanal_freela_horas": 20,
        "escopos_freela_interesse": "scraping, automacao",
        "tolerancia_experiencia_extra_meses": 12,
        "peso_projetos_pessoais": "ALTO",
        "exigir_graduacao_concluida_para_alta": False,
        "observacoes_extras": "Priorizar vagas de dados.",
    })

    destino = tmp_path / "perfil.yaml"
    hash_salvo = save_profile(perfil, profile_path=destino)
    recarregado = load_profile(profile_path=destino, example_path=tmp_path / "missing.yaml")

    assert recarregado.salvo is True
    assert recarregado.perfil_hash == hash_salvo
    assert recarregado.profile.elegibilidade_formacao.curso == "Sistemas de Informação"
    assert recarregado.profile.experiencia_portfolio.cargos_anteriores == ["Jovem Aprendiz TI", "Atendente"]
    assert recarregado.profile.competencias_tecnicas.domino == ["Python", "SQL"]
    assert recarregado.profile.idiomas.ingles_leitura == "AVANCADO"
    assert recarregado.profile.logistica_preferencias.possui_cnh is True


def test_profile_status_badge_cobre_todos_estados():
    p = UserProfile()
    h = compute_profile_hash(p)

    kind_tpl, msg_tpl = profile_status_badge(
        ProfileState(profile=p, perfil_hash=h, origem="template", caminho="config/perfil.yaml", salvo=False)
    )
    assert kind_tpl == "template"
    assert "config/perfil.yaml" in msg_tpl

    kind_ok, msg_ok = profile_status_badge(
        ProfileState(profile=p, perfil_hash=h, origem="arquivo", caminho="config/perfil.yaml", salvo=True)
    )
    assert kind_ok == "salvo"
    assert "carregado" in msg_ok

    kind_err, msg_err = profile_status_badge(
        ProfileState(
            profile=p,
            perfil_hash=h,
            origem="template",
            caminho="config/perfil.yaml",
            salvo=False,
            erro="YAML inválido",
        )
    )
    assert kind_err == "erro"
    assert "YAML inválido" in msg_err
