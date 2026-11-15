"""Aplicação web local em Streamlit para exploração, ações e busca sob demanda de vagas."""

import math
import os
from typing import Any, Dict, List, Union
import unicodedata
import pandas as pd
import streamlit as st
import streamlit.components.v1 as components

from src.database import DatabaseManager
from src.models import Vaga
from src.services.search_service import SearchService
from src.taxonomy import (
    get_macro_area_map,
    get_terms_for_selection,
    load_taxonomy,
    title_matches_terms,
)
from src.utils import copy_to_clipboard, format_batch_jobs, load_env


def _sync_vaga_checkbox(hash_uid: str) -> None:
    """Sincroniza o estado do checkbox individual com o conjunto de seleção em lote."""
    selecionadas = st.session_state.setdefault("vagas_selecionadas", set())
    if st.session_state.get(f"sel_{hash_uid}"):
        selecionadas.add(hash_uid)
    else:
        selecionadas.discard(hash_uid)


def ajustar_pagina(pagina: int, total_paginas: int) -> int:
    """Garante que o número da página permaneça dentro do intervalo válido [1, total_paginas]."""
    limite = max(1, total_paginas)
    return max(1, min(pagina, limite))


def _ir_para_pagina(nova_pagina: int, total_paginas: int) -> None:
    """Callback para navegação de página pela barra inferior com rolagem ao topo."""
    st.session_state["pagina_atual"] = ajustar_pagina(nova_pagina, total_paginas)
    st.session_state["_scroll_top"] = True
    st.session_state["_scroll_nonce"] = st.session_state.get("_scroll_nonce", 0) + 1


def _render_scroll_top_if_needed() -> None:
    """Executa rolagem para o topo da página após mudança de página pela barra inferior."""
    if st.session_state.pop("_scroll_top", False):
        nonce = st.session_state.get("_scroll_nonce", 0)
        components.html(
            f"""<!-- scroll-{nonce} -->
            <script>
            (function() {{
                const scrollToTop = () => {{
                    const doc = window.parent.document;
                    const selectors = [
                        '[data-testid="stMain"]',
                        'section.main',
                        '[data-testid="stAppViewContainer"]',
                        '[data-testid="stApp"]',
                        '.main'
                    ];
                    for (const sel of selectors) {{
                        const el = doc.querySelector(sel);
                        if (el && el.scrollTo) {{
                            el.scrollTo({{ top: 0, behavior: 'smooth' }});
                        }}
                    }}
                    if (doc.scrollingElement && doc.scrollingElement.scrollTo) {{
                        doc.scrollingElement.scrollTo({{ top: 0, behavior: 'smooth' }});
                    }}
                    if (window.parent.scrollTo) {{
                        window.parent.scrollTo({{ top: 0, behavior: 'smooth' }});
                    }}
                }};
                window.requestAnimationFrame(() => setTimeout(scrollToTop, 50));
            }})();
            </script>
            """,
            height=0,
        )


def format_description_state(vaga: Vaga) -> tuple[bool, str]:
    """Indica se o dropdown de requisitos deve ser exibido e retorna o texto formatado."""
    if vaga.descricao and vaga.descricao.strip():
        return True, vaga.descricao.replace("$", "\\$")
    return False, "ℹ️ Requisitos indisponíveis"


def _ordenar_vagas_selecionadas(
    vagas_filtradas: List[Vaga],
    todas_vagas: List[Vaga],
    selecionadas_ids: set[str],
) -> List[Vaga]:
    """Retorna objetos Vaga selecionados priorizando a ordem visível no filtro atual."""
    ordenadas: List[Vaga] = []
    vistas: set[str] = set()
    for v in vagas_filtradas + todas_vagas:
        if v.hash_uid in selecionadas_ids and v.hash_uid not in vistas:
            ordenadas.append(v)
            vistas.add(v.hash_uid)
    return ordenadas


def _sem_acentos(texto: str) -> str:
    """Remove acentos e normaliza para minúsculas para facilitar comparações de texto/localização."""
    norm = unicodedata.normalize("NFKD", texto or "")
    return "".join(ch for ch in norm if not unicodedata.combining(ch)).strip().lower()


def _normalizar_opcoes_filtro(
    valor: Union[str, List[str], None],
    ignorar: str = "Todas",
    dividir_virgula: bool = False,
) -> List[str]:
    """Normaliza parâmetros unitários ou múltiplos de filtro em lista de strings."""
    if valor is None:
        return []
    if isinstance(valor, str):
        partes = valor.split(",") if dividir_virgula else [valor]
        return [p.strip() for p in partes if p.strip() and p.strip() != ignorar]
    return [str(v).strip() for v in valor if str(v).strip() and str(v).strip() != ignorar]


def _coletar_termos_taxonomia(
    taxonomy: Dict[str, Any],
    areas_sel: List[str],
    subs_sel: List[str],
) -> List[str]:
    """Agrega termos de busca considerando múltiplas macro-áreas e subcategorias."""
    area_map = get_macro_area_map(taxonomy)
    if not area_map:
        return []

    areas_alvo = [a for a in areas_sel if a in area_map] if areas_sel else list(area_map.keys())
    termos: List[str] = []

    if subs_sel:
        subs_set = set(subs_sel)
        for area_nome in areas_alvo:
            subcategorias = area_map[area_nome].get("subcategorias", {})
            for sub_data in subcategorias.values():
                if sub_data.get("nome") in subs_set:
                    termos.extend(sub_data.get("termos_busca", []))
    elif areas_sel:
        for area_nome in areas_alvo:
            termos.extend(get_terms_for_selection(taxonomy, area_nome, None))

    return list(dict.fromkeys(termos))


def extrair_opcoes_localizacao(vagas: List[Vaga]) -> List[str]:
    """Monta lista ordenada de opções de localização combinando atalhos comuns e locais salvos."""
    sugestoes_base = ["Rio de Janeiro", "São Paulo", "RJ", "SP", "Remoto", "Brasil"]
    locais_banco = sorted(
        {v.localizacao.strip() for v in vagas if v.localizacao and v.localizacao.strip()}
    )
    return list(dict.fromkeys(sugestoes_base + locais_banco))


def filtrar_vagas(
    vagas: List[Vaga],
    taxonomy: Dict[str, Any],
    texto_busca: Union[str, List[str]] = "",
    macro_area: Union[str, List[str]] = "Todas",
    subcategoria: Union[str, List[str]] = "Todas",
    prioridade_filtro: Union[str, List[str]] = "Todas",
    modalidade_filtro: Union[str, List[str]] = "Todas",
    localizacao_busca: Union[str, List[str]] = "",
    status_visao: str = "ATIVAS",
    remoto_ignora_local: bool = False,
) -> List[Vaga]:
    """Aplica filtros simples ou múltiplos e regras de visibilidade sobre a lista de vagas."""
    resultado: List[Vaga] = []

    areas_sel = _normalizar_opcoes_filtro(macro_area, ignorar="Todas", dividir_virgula=False)
    subs_sel = _normalizar_opcoes_filtro(subcategoria, ignorar="Todas", dividir_virgula=False)
    termos_taxonomia = _coletar_termos_taxonomia(taxonomy, areas_sel, subs_sel)

    termos_texto = [
        _sem_acentos(t)
        for t in _normalizar_opcoes_filtro(texto_busca, ignorar="", dividir_virgula=True)
    ]
    locs_sel = [
        _sem_acentos(loc)
        for loc in _normalizar_opcoes_filtro(localizacao_busca, ignorar="", dividir_virgula=True)
    ]
    mods_sel = set(_normalizar_opcoes_filtro(modalidade_filtro, ignorar="Todas", dividir_virgula=False))

    prioridades_sel: set[int] = set()
    for p_str in _normalizar_opcoes_filtro(prioridade_filtro, ignorar="Todas", dividir_virgula=False):
        if "1" in p_str:
            prioridades_sel.add(1)
        elif "2" in p_str:
            prioridades_sel.add(2)

    for vaga in vagas:
        # Filtro de status da visão
        if status_visao == "ATIVAS" and vaga.status == "DESCARTADA":
            continue
        elif status_visao == "FAVORITAS" and vaga.status != "FAVORITA":
            continue
        elif status_visao == "DESCARTADAS" and vaga.status != "DESCARTADA":
            continue

        if prioridades_sel and vaga.prioridade not in prioridades_sel:
            continue

        mod_vaga = vaga.modalidade or ""
        if mods_sel and mod_vaga not in mods_sel:
            continue

        deve_ignorar_local_remoto = (
            remoto_ignora_local
            and "REMOTO" in mods_sel
            and mod_vaga == "REMOTO"
        )
        if locs_sel and not deve_ignorar_local_remoto:
            loc_vaga = _sem_acentos(vaga.localizacao or "")
            if not any(loc_item in loc_vaga for loc_item in locs_sel):
                continue

        if termos_texto:
            titulo_norm = _sem_acentos(vaga.titulo or "")
            empresa_norm = _sem_acentos(vaga.empresa or "")
            if not any(t in titulo_norm or t in empresa_norm for t in termos_texto):
                continue

        if termos_taxonomia and not title_matches_terms(vaga.titulo, termos_taxonomia):
            continue

        resultado.append(vaga)

    return resultado


def main():
    st.set_page_config(
        page_title="BuscaEmprego - Central de Vagas",
        page_icon="💼",
        layout="wide",
    )

    load_env()
    st.session_state.setdefault("vagas_selecionadas", set())
    st.session_state.setdefault("ultimo_texto_lote", "")
    db = DatabaseManager("vagas.db")
    taxonomy = load_taxonomy("config/categorias.yaml")
    area_map = get_macro_area_map(taxonomy)

    st.title("💼 BuscaEmprego — Central Interativa de Vagas")
    st.caption("Explore oportunidades coletadas, gerencie favoritos/descartes ou dispare buscas sob demanda.")

    tab_explorar, tab_buscar = st.tabs([
        "📂 Explorar Vagas",
        "🔍 Busca Sob Demanda",
    ])

    with tab_explorar:
        todas_vagas = db.listar_vagas()

        with st.sidebar:
            st.header("👁️ Visualização")
            visao_opcao = st.radio(
                "Exibir",
                ["Ativas", "⭐ Favoritas", "🗑️ Descartadas"],
                label_visibility="collapsed",
            )
            status_visao_map = {
                "Ativas": "ATIVAS",
                "⭐ Favoritas": "FAVORITAS",
                "🗑️ Descartadas": "DESCARTADAS",
            }
            status_visao = status_visao_map[visao_opcao]

            st.divider()
            st.header("🎛️ Filtros de Vagas")
            if st.button("🔄 Atualizar Dados", use_container_width=True):
                st.rerun()

            texto_busca = st.text_input(
                "🔎 Buscar por cargo ou empresa",
                placeholder="Ex: SQL, Python, Estágio (separe por vírgula)",
            )

            macro_areas_sel = st.multiselect(
                "🧭 Macro-Áreas",
                list(area_map.keys()),
                placeholder="Todas as áreas",
            )

            areas_para_subs = macro_areas_sel if macro_areas_sel else list(area_map.keys())
            opcoes_sub = list(
                dict.fromkeys(
                    s["nome"]
                    for area_nome in areas_para_subs
                    if area_nome in area_map
                    for s in area_map[area_nome].get("subcategorias", {}).values()
                    if "nome" in s
                )
            )
            subcategorias_sel = st.multiselect(
                "🎯 Cargos / Especialidades",
                opcoes_sub,
                placeholder="Todas as especialidades",
            )

            prioridades_sel = st.multiselect(
                "⭐ Prioridades",
                ["Prioridade 1 (TI/Dados)", "Prioridade 2 (Geral/RJ)"],
                placeholder="Todas as prioridades",
            )

            modalidades_sel = st.multiselect(
                "🏢 Modalidades",
                ["REMOTO", "HIBRIDO", "PRESENCIAL", "NAO_INFORMADO"],
                placeholder="Todas as modalidades",
            )

            opcoes_loc = extrair_opcoes_localizacao(todas_vagas)
            localizacoes_sel = st.multiselect(
                "📍 Localizações",
                opcoes_loc,
                placeholder="Selecione ou digite (ex: Rio de Janeiro, São Paulo)",
                accept_new_options=True,
            )

            remoto_ignora_local = st.checkbox(
                "🌎 Incluir vagas REMOTAS de qualquer localidade",
                value=True,
                help=(
                    "Quando 'REMOTO' está selecionado junto com cidades/estados, "
                    "mantém vagas remotas de qualquer localidade além das presenciais/híbridas nas cidades escolhidas."
                ),
            )

        vagas_filtradas = filtrar_vagas(
            vagas=todas_vagas,
            taxonomy=taxonomy,
            texto_busca=texto_busca,
            macro_area=macro_areas_sel,
            subcategoria=subcategorias_sel,
            prioridade_filtro=prioridades_sel,
            modalidade_filtro=modalidades_sel,
            localizacao_busca=localizacoes_sel,
            status_visao=status_visao,
            remoto_ignora_local=remoto_ignora_local,
        )

        # Métricas resumidas
        col1, col2, col3, col4 = st.columns(4)
        p1_count = sum(1 for v in vagas_filtradas if v.prioridade == 1)
        p2_count = sum(1 for v in vagas_filtradas if v.prioridade == 2)
        fav_count = sum(1 for v in todas_vagas if v.status == "FAVORITA")
        col1.metric("Vagas Exibidas", len(vagas_filtradas))
        col2.metric("🎯 TI / Dados (P1)", p1_count)
        col3.metric("💼 Geral / RJ (P2)", p2_count)
        col4.metric("⭐ Total Favoritas", fav_count)

        st.divider()

        # Barra de ações em lote
        selecionadas_ids: set[str] = st.session_state["vagas_selecionadas"]
        total_sel = len(selecionadas_ids)
        b_col1, b_col2, b_col3, b_col4 = st.columns([2, 2, 2.5, 1.5])
        with b_col1:
            if st.button("☑️ Selecionar Todas as Visíveis", use_container_width=True, disabled=not vagas_filtradas):
                for vaga in vagas_filtradas:
                    selecionadas_ids.add(vaga.hash_uid)
                    st.session_state[f"sel_{vaga.hash_uid}"] = True
                st.rerun()
        with b_col2:
            if st.button("⬜ Desmarcar Todas", use_container_width=True, disabled=total_sel == 0):
                for uid in list(selecionadas_ids):
                    st.session_state[f"sel_{uid}"] = False
                selecionadas_ids.clear()
                st.session_state["ultimo_texto_lote"] = ""
                st.rerun()
        with b_col3:
            if st.button("📋 Copiar Vagas Selecionadas", type="primary", use_container_width=True):
                if not selecionadas_ids:
                    st.warning("Nenhuma vaga selecionada para cópia.")
                else:
                    vagas_sel = _ordenar_vagas_selecionadas(vagas_filtradas, todas_vagas, selecionadas_ids)
                    texto_lote = format_batch_jobs(vagas_sel)
                    st.session_state["ultimo_texto_lote"] = texto_lote
                    copiado = copy_to_clipboard(texto_lote)
                    if copiado:
                        qtd_label = "vaga copiada" if len(vagas_sel) == 1 else "vagas copiadas"
                        st.toast(f"{len(vagas_sel)} {qtd_label} para a área de transferência!", icon="✅")
                    else:
                        st.warning("Área de transferência indisponível; visualize e copie o texto abaixo.")
        with b_col4:
            st.metric("Selecionadas", total_sel)

        if st.session_state.get("ultimo_texto_lote"):
            with st.expander("📄 Visualizar texto copiado", expanded=False):
                st.code(st.session_state["ultimo_texto_lote"], language="text")

        if not vagas_filtradas:
            st.info("Nenhuma vaga encontrada nesta visualização. Tente ajustar os filtros ou use a aba 'Busca Sob Demanda'.")
        else:
            # Paginação para renderização fluida de cards
            col_pag1, col_pag2 = st.columns([2, 1])
            with col_pag1:
                por_pagina = st.selectbox("Itens por página", [25, 50, 100], index=0, key="itens_por_pagina")
            total_paginas = max(1, math.ceil(len(vagas_filtradas) / por_pagina))
            st.session_state["pagina_atual"] = ajustar_pagina(
                st.session_state.get("pagina_atual", 1),
                total_paginas,
            )
            with col_pag2:
                pagina_atual = st.number_input(
                    "Página",
                    min_value=1,
                    max_value=total_paginas,
                    step=1,
                    key="pagina_atual",
                )

            inicio = (pagina_atual - 1) * por_pagina
            fim = inicio + por_pagina
            vagas_pagina = vagas_filtradas[inicio:fim]

            st.caption(f"Mostrando {inicio + 1}–{min(fim, len(vagas_filtradas))} de {len(vagas_filtradas)} vagas.")

            for vaga in vagas_pagina:
                with st.container(border=True):
                    sel_key = f"sel_{vaga.hash_uid}"
                    if sel_key not in st.session_state:
                        st.session_state[sel_key] = vaga.hash_uid in selecionadas_ids

                    hdr_col1, hdr_col2 = st.columns([0.85, 0.15])
                    with hdr_col1:
                        badge_prio = "🎯 P1" if vaga.prioridade == 1 else "💼 P2"
                        badge_fav = " ⭐ **FAVORITA**" if vaga.status == "FAVORITA" else ""
                        st.markdown(f"#### {vaga.titulo} — *{vaga.empresa}* &nbsp; `{badge_prio}`{badge_fav}")
                    with hdr_col2:
                        st.checkbox(
                            "Selecionar",
                            key=sel_key,
                            on_change=_sync_vaga_checkbox,
                            args=(vaga.hash_uid,),
                        )

                    meta = (
                        f"📍 **{vaga.localizacao or 'Brasil'}** ({vaga.modalidade or 'N/A'}) &nbsp;|&nbsp; "
                        f"💰 **{vaga.salario_texto or 'A combinar'}** &nbsp;|&nbsp; "
                        f"🌐 Fonte: `{vaga.fonte}`"
                    )
                    if vaga.status == "DESCARTADA" and vaga.motivo_descarte:
                        meta += f" &nbsp;|&nbsp; ❌ *Motivo: {vaga.motivo_descarte}*"
                    st.markdown(meta)

                    has_desc, desc_conteudo = format_description_state(vaga)
                    if has_desc:
                        with st.expander("📄 Ver descrição / requisitos", expanded=False):
                            st.markdown(desc_conteudo)
                    else:
                        st.caption(desc_conteudo)

                    a_col1, a_col2, a_col3, a_col4 = st.columns(4)
                    with a_col1:
                        if vaga.status == "FAVORITA":
                            if st.button("★ Remover Favorito", key=f"fav_{vaga.hash_uid}", use_container_width=True):
                                db.atualizar_status(vaga.hash_uid, "NOVA")
                                st.rerun()
                        else:
                            if st.button("⭐ Favoritar", key=f"fav_{vaga.hash_uid}", use_container_width=True):
                                db.atualizar_status(vaga.hash_uid, "FAVORITA")
                                st.rerun()

                    with a_col2:
                        if vaga.status == "DESCARTADA":
                            if st.button("♻️ Restaurar", key=f"res_{vaga.hash_uid}", use_container_width=True):
                                db.atualizar_status(vaga.hash_uid, "NOVA", motivo_descarte=None)
                                st.rerun()
                        else:
                            if st.button("🗑️ Descartar", key=f"del_{vaga.hash_uid}", use_container_width=True):
                                db.atualizar_status(
                                    vaga.hash_uid,
                                    "DESCARTADA",
                                    motivo_descarte="Descartada manualmente pelo usuário",
                                )
                                st.rerun()

                    with a_col3:
                        if vaga.link:
                            st.link_button("↗️ Acessar Vaga", url=vaga.link, use_container_width=True)

                    with a_col4:
                        if st.button("📋 Copiar Link", key=f"cp_{vaga.hash_uid}", use_container_width=True):
                            copiado = copy_to_clipboard(vaga.link)
                            if copiado:
                                st.toast("Link copiado para a área de transferência!", icon="✅")
                            else:
                                st.info(f"Link: {vaga.link}")

            if total_paginas > 1:
                st.divider()
                p_col1, p_col2, p_col3 = st.columns([1.5, 2, 1.5])
                with p_col1:
                    st.button(
                        "⬅️ Página Anterior",
                        key="btn_pag_anterior_rodape",
                        use_container_width=True,
                        disabled=pagina_atual <= 1,
                        on_click=_ir_para_pagina,
                        args=(pagina_atual - 1, total_paginas),
                    )
                with p_col2:
                    st.markdown(
                        f"<div style='text-align:center; padding-top:0.45rem;'>"
                        f"Página <strong>{pagina_atual}</strong> de <strong>{total_paginas}</strong>"
                        f"</div>",
                        unsafe_allow_html=True,
                    )
                with p_col3:
                    st.button(
                        "Próxima Página ➡️",
                        key="btn_pag_proxima_rodape",
                        use_container_width=True,
                        disabled=pagina_atual >= total_paginas,
                        on_click=_ir_para_pagina,
                        args=(pagina_atual + 1, total_paginas),
                    )

            _render_scroll_top_if_needed()

    with tab_buscar:
        st.subheader("🚀 Disparar Busca Sob Demanda")
        st.write("Busque novas oportunidades em tempo real para você ou seus amigos e salve diretamente no banco de dados.")

        col_a, col_b = st.columns(2)
        with col_a:
            sd_area = st.selectbox(
                "Selecione uma Área (opcional)",
                ["Busca Livre (Digitar cargo)"] + list(area_map.keys()),
                key="sd_area",
            )
            sd_sub = "Todas"
            if sd_area != "Busca Livre (Digitar cargo)" and sd_area in area_map:
                subs_sd = area_map[sd_area].get("subcategorias", {})
                sd_sub = st.selectbox(
                    "Especialidade",
                    ["Todas"] + [s["nome"] for s in subs_sd.values() if "nome" in s],
                    key="sd_sub",
                )

        with col_b:
            termos_sugeridos = []
            if sd_area != "Busca Livre (Digitar cargo)":
                termos_sugeridos = get_terms_for_selection(taxonomy, sd_area, sd_sub)[:4]

            sd_termos_input = st.text_input(
                "Termos de busca (separados por vírgula)",
                value=", ".join(termos_sugeridos),
                placeholder="Ex: almoxarife, estoquista, auxiliar de logística",
            )

            col_loc, col_mod = st.columns(2)
            with col_loc:
                sd_localizacao = st.text_input("Cidade / Região", value="Rio de Janeiro")
            with col_mod:
                sd_modalidade = st.selectbox("Modalidade", ["Todas", "REMOTO", "HIBRIDO", "PRESENCIAL"], key="sd_mod")

        st.markdown("**Fontes de Coleta:**")
        f_col1, f_col2, f_col3, f_col4, f_col5 = st.columns(5)
        with f_col1:
            use_gupy = st.checkbox("Gupy (Gratuita)", value=True)
        with f_col2:
            use_jooble = st.checkbox("Jooble Brasil", value=False, help="Requer JOOBLE_API_KEY no .env (~100 req/dia)")
        with f_col3:
            use_github = st.checkbox("GitHub Tech", value=False)
        with f_col4:
            use_google_jobs = st.checkbox("Google Jobs", value=False, help="Requer SERPAPI_API_KEY no .env")
        with f_col5:
            use_adzuna = st.checkbox(
                "Adzuna (⚠️ Cota)",
                value=False,
                help="Atenção: Consome chamadas da sua cota gratuita de 25 testes!",
            )

        if use_adzuna:
            st.warning("⚠️ Atenção: A Adzuna está ativada. Cada termo pesquisado consumirá 1 chamada da sua cota limitada de 25 testes.")

        if st.button("🔍 Buscar Vagas Agora", type="primary"):
            termos_lista = [t.strip() for t in sd_termos_input.split(",") if t.strip()]
            if not termos_lista:
                st.error("Informe ao menos um termo de busca ou selecione uma área profissional.")
            elif not any([use_gupy, use_jooble, use_github, use_google_jobs, use_adzuna]):
                st.error("Selecione pelo menos uma fonte de coleta.")
            else:
                service = SearchService(db=db)
                with st.spinner("Consultando portais de emprego e atualizando banco de dados..."):
                    res = service.buscar_sob_demanda(
                        termos=termos_lista,
                        localizacao=sd_localizacao,
                        modalidade=sd_modalidade,
                        categoria=sd_area if sd_area != "Busca Livre (Digitar cargo)" else "SOB_DEMANDA",
                        use_gupy=use_gupy,
                        use_adzuna=use_adzuna,
                        use_jooble=use_jooble,
                        use_github=use_github,
                        use_google_jobs=use_google_jobs,
                    )

                st.success(
                    f"Busca concluída em {', '.join(res['fontes_consultadas'])}! "
                    f"Coletadas: **{res['coletadas']}** | Novas salvas: **{res['novas_salvas']}** | Duplicadas: **{res['duplicadas']}**"
                )
                if res["vagas"]:
                    df_novas = pd.DataFrame([
                        {
                            "Título": v.titulo,
                            "Empresa": v.empresa,
                            "Localização": v.localizacao or "Brasil",
                            "Modalidade": v.modalidade or "N/A",
                            "Salário": v.salario_texto or "A combinar",
                            "Fonte": v.fonte,
                            "Link": v.link,
                        }
                        for v in res["vagas"]
                    ])
                    st.dataframe(
                        df_novas,
                        use_container_width=True,
                        hide_index=True,
                        column_config={
                            "Link": st.column_config.LinkColumn("Candidatura", display_text="Abrir Vaga ↗")
                        },
                    )


if __name__ == "__main__":
    main()
