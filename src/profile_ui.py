"""Helpers e interface Streamlit para edição do perfil de usuário."""

from pathlib import Path
from typing import Any, Dict, List, Tuple, Union
import streamlit as st

from src.profile import (
    DEFAULT_PROFILE_EXAMPLE_PATH,
    DEFAULT_PROFILE_PATH,
    ESCOLARIDADES,
    MODALIDADES_ACEITAS,
    NIVEIS_EMPREGO,
    NIVEIS_IDIOMA,
    NIVEIS_OFFICE,
    PESOS_PROJETOS,
    STATUS_CURSO,
    TIPOS_OPORTUNIDADE_ALVO,
    TURNOS,
    CompetenciasGerais,
    CompetenciasTecnicas,
    CriteriosToleranciaIA,
    ElegibilidadeFormacao,
    ExperienciaPortfolio,
    IdiomasPerfil,
    LogisticaPreferencias,
    ProfileState,
    UserProfile,
    load_profile,
    save_profile,
)


def list_to_csv(items: List[str]) -> str:
    """Converte lista de strings em texto separado por vírgulas para inputs simples."""
    return ", ".join(items)


def csv_to_list(raw: str) -> List[str]:
    """Converte string separada por vírgulas em lista limpa sem itens vazios."""
    return [parte.strip() for parte in (raw or "").split(",") if parte.strip()]


def list_to_lines(items: List[str]) -> str:
    """Converte lista de itens em texto multilinha para text_area."""
    return "\n".join(items)


def lines_to_list(raw: str) -> List[str]:
    """Converte texto multilinha em lista limpa preservando itens não vazios."""
    return [linha.strip() for linha in (raw or "").splitlines() if linha.strip()]


def _safe_index(options: List[str], value: str) -> int:
    for idx, opt in enumerate(options):
        if opt.lower() == (value or "").strip().lower():
            return idx
    return 0


def profile_status_badge(state: ProfileState) -> Tuple[str, str]:
    """Retorna rótulo de estado (`salvo` | `template` | `erro`) e mensagem explicativa."""
    if state.erro:
        return (
            "erro",
            f"⚠️ {state.erro} — exibindo valores de referência até você corrigir ou salvar novamente.",
        )
    if state.salvo:
        return (
            "salvo",
            f"✅ Perfil pessoal carregado de `{state.caminho}`.",
        )
    return (
        "template",
        f"ℹ️ Arquivo `{state.caminho}` ainda não foi salvo. Editando a partir do modelo inicial (`config/perfil.example.yaml`).",
    )


def build_profile_from_form(values: Dict[str, Any]) -> UserProfile:
    """Constrói e valida `UserProfile` a partir dos campos do formulário Streamlit."""
    return UserProfile(
        elegibilidade_formacao=ElegibilidadeFormacao(
            escolaridade_atual=values["escolaridade_atual"],
            curso=values.get("curso", ""),
            instituicao=values.get("instituicao", ""),
            status_curso=values["status_curso"],
            semestre_atual=int(values.get("semestre_atual") or 0),
            previsao_conclusao=values.get("previsao_conclusao", ""),
            turno_livre=list(values.get("turno_livre") or []),
            elegivel_pcd=bool(values.get("elegivel_pcd", False)),
            aceitar_banco_talentos=bool(values.get("aceitar_banco_talentos", True)),
        ),
        experiencia_portfolio=ExperienciaPortfolio(
            meses_experiencia_ti=int(values.get("meses_experiencia_ti") or 0),
            meses_experiencia_geral=int(values.get("meses_experiencia_geral") or 0),
            cargos_anteriores=lines_to_list(values.get("cargos_anteriores_txt", "")),
            projetos_praticos=lines_to_list(values.get("projetos_praticos_txt", "")),
            resumo_profissional=values.get("resumo_profissional", ""),
        ),
        competencias_tecnicas=CompetenciasTecnicas(
            domino=csv_to_list(values.get("stacks_domino", "")),
            intermediario=csv_to_list(values.get("stacks_intermediario", "")),
            basico_estudando=csv_to_list(values.get("stacks_basico", "")),
            evitar=csv_to_list(values.get("stacks_evitar", "")),
        ),
        competencias_gerais=CompetenciasGerais(
            pacote_office_excel=values.get("pacote_office_excel", "INTERMEDIARIO"),
            atendimento_sac_receptivo=bool(values.get("atendimento_sac_receptivo", True)),
            rotinas_administrativas=bool(values.get("rotinas_administrativas", True)),
            telemarketing_ativo_vendas=bool(values.get("telemarketing_ativo_vendas", False)),
            outras_habilidades=csv_to_list(values.get("outras_habilidades_gerais", "")),
        ),
        idiomas=IdiomasPerfil(
            ingles_leitura=values.get("ingles_leitura", "INTERMEDIARIO"),
            ingles_escrita=values.get("ingles_escrita", "BASICO"),
            ingles_conversacao=values.get("ingles_conversacao", "BASICO"),
            espanhol=values.get("espanhol", "NENHUM"),
        ),
        logistica_preferencias=LogisticaPreferencias(
            tipos_oportunidade_alvo=list(values.get("tipos_oportunidade_alvo") or []),
            niveis_emprego_aceitos=list(values.get("niveis_emprego_aceitos") or []),
            modalidades_aceitas=list(values.get("modalidades_aceitas") or []),
            regioes_aceitas=csv_to_list(values.get("regioes_aceitas", "")),
            turnos_disponiveis=list(values.get("turnos_disponiveis") or []),
            aceita_escala_6x1=bool(values.get("aceita_escala_6x1", False)),
            possui_cnh=bool(values.get("possui_cnh", False)),
            pretensao_minima_clt_brl=float(values.get("pretensao_minima_clt_brl") or 0.0),
            ticket_minimo_freela_brl=float(values.get("ticket_minimo_freela_brl") or 0.0),
            ticket_minimo_freela_usd=float(values.get("ticket_minimo_freela_usd") or 0.0),
            disponibilidade_semanal_freela_horas=int(values.get("disponibilidade_semanal_freela_horas") or 0),
            escopos_freela_interesse=csv_to_list(values.get("escopos_freela_interesse", "")),
        ),
        criterios_ia=CriteriosToleranciaIA(
            tolerancia_experiencia_extra_meses=int(values.get("tolerancia_experiencia_extra_meses") or 0),
            peso_projetos_pessoais=values.get("peso_projetos_pessoais", "ALTO"),
            exigir_graduacao_concluida_para_alta=bool(values.get("exigir_graduacao_concluida_para_alta", False)),
            observacoes_extras=values.get("observacoes_extras", ""),
        ),
    )


def render_profile_tab(
    profile_path: Union[str, Path] = DEFAULT_PROFILE_PATH,
    example_path: Union[str, Path] = DEFAULT_PROFILE_EXAMPLE_PATH,
) -> None:
    """Renderiza a aba `👤 Meu Perfil` no Streamlit sincronizada com `config/perfil.yaml`."""
    st.subheader("👤 Meu Perfil de Candidato")
    st.caption(
        "Configure seu perfil uma única vez (salvo localmente em `config/perfil.yaml`, fora do Git) "
        "para servir de referência às análises de compatibilidade de vagas e freelas."
    )

    flash_msg = st.session_state.pop("_perfil_salvo_msg", None)
    if flash_msg:
        st.success(flash_msg)

    state = load_profile(profile_path=profile_path, example_path=example_path)
    p = state.profile
    badge_kind, badge_msg = profile_status_badge(state)

    col_st, col_hash = st.columns([3, 1.5])
    with col_st:
        if badge_kind == "erro":
            st.error(badge_msg)
        elif badge_kind == "salvo":
            st.success(badge_msg)
        else:
            st.info(badge_msg)
    with col_hash:
        st.metric("Versão do Perfil (`perfil_hash`)", f"{state.perfil_hash[:12]}...")

    with st.form("form_meu_perfil"):
        st.markdown("### 1. 🎓 Elegibilidade & Formação Acadêmica")
        c1, c2, c3 = st.columns(3)
        with c1:
            escolaridade_atual = st.selectbox(
                "Escolaridade atual",
                ESCOLARIDADES,
                index=_safe_index(ESCOLARIDADES, p.elegibilidade_formacao.escolaridade_atual),
            )
            status_curso = st.selectbox(
                "Status da graduação/curso",
                STATUS_CURSO,
                index=_safe_index(STATUS_CURSO, p.elegibilidade_formacao.status_curso),
            )
        with c2:
            curso = st.text_input("Curso / Área de formação", value=p.elegibilidade_formacao.curso)
            semestre_atual = st.number_input(
                "Semestre / Período atual",
                min_value=0,
                max_value=20,
                step=1,
                value=int(p.elegibilidade_formacao.semestre_atual or 0),
            )
        with c3:
            instituicao = st.text_input("Instituição (opcional)", value=p.elegibilidade_formacao.instituicao)
            previsao_conclusao = st.text_input(
                "Previsão de conclusão (ex: 2027-12)",
                value=p.elegibilidade_formacao.previsao_conclusao,
            )

        ef1, ef2, ef3 = st.columns([2, 1, 1])
        with ef1:
            turno_livre = st.multiselect(
                "Turnos livres (fora das aulas)",
                TURNOS,
                default=[t for t in p.elegibilidade_formacao.turno_livre if t in TURNOS],
            )
        with ef2:
            elegivel_pcd = st.checkbox("Elegível a vagas afirmativas PcD", value=p.elegibilidade_formacao.elegivel_pcd)
        with ef3:
            aceitar_banco_talentos = st.checkbox("Aceitar Banco de Talentos", value=p.elegibilidade_formacao.aceitar_banco_talentos)

        st.divider()
        st.markdown("### 2. 💼 Experiência & Portfólio Prático")
        ex1, ex2 = st.columns(2)
        with ex1:
            meses_experiencia_ti = st.number_input(
                "Experiência formal em TI / Dados (meses)",
                min_value=0,
                max_value=600,
                step=1,
                value=p.experiencia_portfolio.meses_experiencia_ti,
            )
        with ex2:
            meses_experiencia_geral = st.number_input(
                "Experiência em Atendimento / Admin / Geral (meses)",
                min_value=0,
                max_value=600,
                step=1,
                value=p.experiencia_portfolio.meses_experiencia_geral,
            )

        resumo_profissional = st.text_area(
            "Resumo profissional curto",
            value=p.experiencia_portfolio.resumo_profissional,
            height=80,
        )
        ex3, ex4 = st.columns(2)
        with ex3:
            cargos_anteriores_txt = st.text_area(
                "Experiências anteriores (uma por linha)",
                value=list_to_lines(p.experiencia_portfolio.cargos_anteriores),
                height=100,
                placeholder="Ex: Jovem Aprendiz Administrativo (12 meses)",
            )
        with ex4:
            projetos_praticos_txt = st.text_area(
                "Projetos práticos / portfólio (um por linha)",
                value=list_to_lines(p.experiencia_portfolio.projetos_praticos),
                height=100,
                placeholder="Ex: BuscaEmprego (Python, SQLite, APIs, Streamlit)",
            )

        st.divider()
        st.markdown("### 3. 🛠️ Competências Técnicas & Área Geral")
        ct1, ct2 = st.columns(2)
        with ct1:
            stacks_domino = st.text_input(
                "Domínio prático (faço sozinho — separe por vírgula)",
                value=list_to_csv(p.competencias_tecnicas.domino),
            )
            stacks_basico = st.text_input(
                "Básico / Estudando (separe por vírgula)",
                value=list_to_csv(p.competencias_tecnicas.basico_estudando),
            )
        with ct2:
            stacks_intermediario = st.text_input(
                "Intermediário (já usei em projetos — separe por vírgula)",
                value=list_to_csv(p.competencias_tecnicas.intermediario),
            )
            stacks_evitar = st.text_input(
                "Tecnologias que NÃO atuo / evitar (separe por vírgula)",
                value=list_to_csv(p.competencias_tecnicas.evitar),
            )

        cg1, cg2, cg3, cg4 = st.columns([1.4, 1, 1, 1])
        with cg1:
            pacote_office_excel = st.selectbox(
                "Nível Excel / Pacote Office",
                NIVEIS_OFFICE,
                index=_safe_index(NIVEIS_OFFICE, p.competencias_gerais.pacote_office_excel),
            )
        with cg2:
            atendimento_sac_receptivo = st.checkbox(
                "Atendimento / SAC Receptivo",
                value=p.competencias_gerais.atendimento_sac_receptivo,
            )
        with cg3:
            rotinas_administrativas = st.checkbox(
                "Rotinas Administrativas",
                value=p.competencias_gerais.rotinas_administrativas,
            )
        with cg4:
            telemarketing_ativo_vendas = st.checkbox(
                "Aceita Telemarketing Ativo / Vendas",
                value=p.competencias_gerais.telemarketing_ativo_vendas,
            )
        outras_habilidades_gerais = st.text_input(
            "Outras habilidades gerais (separe por vírgula)",
            value=list_to_csv(p.competencias_gerais.outras_habilidades),
        )

        st.divider()
        st.markdown("### 4. 🌐 Idiomas")
        id1, id2, id3, id4 = st.columns(4)
        with id1:
            ingles_leitura = st.selectbox(
                "Inglês — Leitura técnica",
                NIVEIS_IDIOMA,
                index=_safe_index(NIVEIS_IDIOMA, p.idiomas.ingles_leitura),
            )
        with id2:
            ingles_escrita = st.selectbox(
                "Inglês — Escrita",
                NIVEIS_IDIOMA,
                index=_safe_index(NIVEIS_IDIOMA, p.idiomas.ingles_escrita),
            )
        with id3:
            ingles_conversacao = st.selectbox(
                "Inglês — Conversação",
                NIVEIS_IDIOMA,
                index=_safe_index(NIVEIS_IDIOMA, p.idiomas.ingles_conversacao),
            )
        with id4:
            espanhol = st.selectbox(
                "Espanhol",
                NIVEIS_IDIOMA,
                index=_safe_index(NIVEIS_IDIOMA, p.idiomas.espanhol),
            )

        st.divider()
        st.markdown("### 5. 📍 Logística & Preferências (Emprego e Freelance)")
        lp1, lp2, lp3 = st.columns(3)
        with lp1:
            tipos_oportunidade_alvo = st.multiselect(
                "Tipos de oportunidade",
                TIPOS_OPORTUNIDADE_ALVO,
                default=[t for t in p.logistica_preferencias.tipos_oportunidade_alvo if t in TIPOS_OPORTUNIDADE_ALVO],
            )
        with lp2:
            niveis_emprego_aceitos = st.multiselect(
                "Níveis aceitos (Emprego)",
                NIVEIS_EMPREGO,
                default=[n for n in p.logistica_preferencias.niveis_emprego_aceitos if n in NIVEIS_EMPREGO],
            )
        with lp3:
            modalidades_aceitas = st.multiselect(
                "Modalidades aceitas",
                MODALIDADES_ACEITAS,
                default=[m for m in p.logistica_preferencias.modalidades_aceitas if m in MODALIDADES_ACEITAS],
            )

        lp4, lp5, lp6, lp7 = st.columns([2, 1.5, 0.8, 0.7])
        with lp4:
            regioes_aceitas = st.text_input(
                "Regiões / Bairros aceitos (separe por vírgula)",
                value=list_to_csv(p.logistica_preferencias.regioes_aceitas),
            )
        with lp5:
            turnos_disponiveis = st.multiselect(
                "Turnos disponíveis para trabalhar",
                TURNOS,
                default=[t for t in p.logistica_preferencias.turnos_disponiveis if t in TURNOS],
            )
        with lp6:
            aceita_escala_6x1 = st.checkbox("Aceita 6x1", value=p.logistica_preferencias.aceita_escala_6x1)
        with lp7:
            possui_cnh = st.checkbox("Possui CNH", value=p.logistica_preferencias.possui_cnh)

        v1, v2, v3, v4 = st.columns(4)
        with v1:
            pretensao_minima_clt_brl = st.number_input(
                "Piso CLT/Estágio (R$)",
                min_value=0.0,
                step=100.0,
                value=float(p.logistica_preferencias.pretensao_minima_clt_brl),
            )
        with v2:
            ticket_minimo_freela_brl = st.number_input(
                "Ticket mínimo Freela (R$)",
                min_value=0.0,
                step=50.0,
                value=float(p.logistica_preferencias.ticket_minimo_freela_brl),
            )
        with v3:
            ticket_minimo_freela_usd = st.number_input(
                "Ticket mínimo Freela (USD)",
                min_value=0.0,
                step=10.0,
                value=float(p.logistica_preferencias.ticket_minimo_freela_usd),
            )
        with v4:
            disponibilidade_semanal_freela_horas = st.number_input(
                "Horas/semana p/ Freela",
                min_value=0,
                max_value=168,
                step=1,
                value=int(p.logistica_preferencias.disponibilidade_semanal_freela_horas),
            )

        escopos_freela_interesse = st.text_input(
            "Escopos freelance de interesse (separe por vírgula)",
            value=list_to_csv(p.logistica_preferencias.escopos_freela_interesse),
        )

        st.divider()
        st.markdown("### 6. 🤖 Régua de Tolerância para Análise por IA")
        ia1, ia2, ia3 = st.columns(3)
        with ia1:
            tolerancia_experiencia_extra_meses = st.number_input(
                "Tolerância de experiência extra na vaga (meses)",
                min_value=0,
                max_value=60,
                step=3,
                value=int(p.criterios_ia.tolerancia_experiencia_extra_meses),
            )
        with ia2:
            peso_projetos_pessoais = st.selectbox(
                "Peso dos projetos pessoais na análise",
                PESOS_PROJETOS,
                index=_safe_index(PESOS_PROJETOS, p.criterios_ia.peso_projetos_pessoais),
            )
        with ia3:
            exigir_graduacao_concluida_para_alta = st.checkbox(
                "Exigir graduação concluída para nota Alta",
                value=p.criterios_ia.exigir_graduacao_concluida_para_alta,
            )

        observacoes_extras = st.text_area(
            "Instruções e observações extras para o agente",
            value=p.criterios_ia.observacoes_extras,
            height=80,
        )

        submitted = st.form_submit_button("💾 Salvar Perfil", type="primary", use_container_width=True)
        if submitted:
            novo_perfil = build_profile_from_form({
                "escolaridade_atual": escolaridade_atual,
                "curso": curso,
                "instituicao": instituicao,
                "status_curso": status_curso,
                "semestre_atual": semestre_atual,
                "previsao_conclusao": previsao_conclusao,
                "turno_livre": turno_livre,
                "elegivel_pcd": elegivel_pcd,
                "aceitar_banco_talentos": aceitar_banco_talentos,
                "meses_experiencia_ti": meses_experiencia_ti,
                "meses_experiencia_geral": meses_experiencia_geral,
                "cargos_anteriores_txt": cargos_anteriores_txt,
                "projetos_praticos_txt": projetos_praticos_txt,
                "resumo_profissional": resumo_profissional,
                "stacks_domino": stacks_domino,
                "stacks_intermediario": stacks_intermediario,
                "stacks_basico": stacks_basico,
                "stacks_evitar": stacks_evitar,
                "pacote_office_excel": pacote_office_excel,
                "atendimento_sac_receptivo": atendimento_sac_receptivo,
                "rotinas_administrativas": rotinas_administrativas,
                "telemarketing_ativo_vendas": telemarketing_ativo_vendas,
                "outras_habilidades_gerais": outras_habilidades_gerais,
                "ingles_leitura": ingles_leitura,
                "ingles_escrita": ingles_escrita,
                "ingles_conversacao": ingles_conversacao,
                "espanhol": espanhol,
                "tipos_oportunidade_alvo": tipos_oportunidade_alvo,
                "niveis_emprego_aceitos": niveis_emprego_aceitos,
                "modalidades_aceitas": modalidades_aceitas,
                "regioes_aceitas": regioes_aceitas,
                "turnos_disponiveis": turnos_disponiveis,
                "aceita_escala_6x1": aceita_escala_6x1,
                "possui_cnh": possui_cnh,
                "pretensao_minima_clt_brl": pretensao_minima_clt_brl,
                "ticket_minimo_freela_brl": ticket_minimo_freela_brl,
                "ticket_minimo_freela_usd": ticket_minimo_freela_usd,
                "disponibilidade_semanal_freela_horas": disponibilidade_semanal_freela_horas,
                "escopos_freela_interesse": escopos_freela_interesse,
                "tolerancia_experiencia_extra_meses": tolerancia_experiencia_extra_meses,
                "peso_projetos_pessoais": peso_projetos_pessoais,
                "exigir_graduacao_concluida_para_alta": exigir_graduacao_concluida_para_alta,
                "observacoes_extras": observacoes_extras,
            })
            novo_hash = save_profile(novo_perfil, profile_path=profile_path)
            st.session_state["_perfil_salvo_msg"] = (
                f"Perfil salvo com sucesso em `{profile_path}`! Novo hash: `{novo_hash[:12]}...`"
            )
            st.toast("Perfil salvo!", icon="✅")
            st.rerun()
