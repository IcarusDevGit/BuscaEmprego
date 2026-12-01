"""Aplicação web local em Streamlit para exploração, ações e busca sob demanda de vagas."""

import math
import os
from typing import Any, Dict, List, Union
import unicodedata
import pandas as pd
import streamlit as st
import streamlit.components.v1 as components

from src.database import DatabaseManager
from src.matching_ui import (
    IA_COMPAT_OPTIONS,
    filtrar_por_compatibilidade_ia,
    format_ia_details,
)
from src.models import Vaga
from src.profile import load_profile
from src.profile_ui import render_profile_tab
from src.services.freelance_service import FreelanceSearchService
from src.services.search_service import SearchService
from src.taxonomy import (
    get_macro_area_map,
    get_terms_for_selection,
    load_taxonomy,
    title_matches_terms,
)
from src.utils import copy_to_clipboard, format_batch_jobs, load_env


def _sync_vaga_checkbox(
    hash_uid: str,
    session_key: str = "vagas_selecionadas",
    prefix: str = "sel_",
) -> None:
    """Sincroniza o estado do checkbox individual com o conjunto de seleção em lote."""
    selecionadas = st.session_state.setdefault(session_key, set())
    if st.session_state.get(f"{prefix}{hash_uid}"):
        selecionadas.add(hash_uid)
    else:
        selecionadas.discard(hash_uid)


def ajustar_pagina(pagina: int, total_paginas: int) -> int:
    """Garante que o número da página permaneça dentro do intervalo válido [1, total_paginas]."""
    limite = max(1, total_paginas)
    return max(1, min(pagina, limite))


def _ir_para_pagina(
    nova_pagina: int,
    total_paginas: int,
    page_key: str = "pagina_atual",
) -> None:
    """Callback para navegação de página pela barra inferior com rolagem ao topo."""
    st.session_state[page_key] = ajustar_pagina(nova_pagina, total_paginas)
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


FREELANCE_FONTES = ["99freelas", "freelancer", "reddit", "himalayas"]

STATUS_VISAO_MAP = {
    "Ativas": "ATIVAS",
    "⭐ Favoritas": "FAVORITAS",
    "🗑️ Descartadas": "DESCARTADAS",
}


@st.cache_resource
def get_database_manager(db_path: str = "vagas.db") -> DatabaseManager:
    """Inicializa e mantém uma instância reutilizável de DatabaseManager por sessão."""
    load_env()
    return DatabaseManager(db_path=db_path)


@st.cache_data(ttl=60, show_spinner=False)
def _carregar_vagas_cached(
    _db: DatabaseManager,
    tipo_oportunidade: str,
    db_key: str,
) -> List[Vaga]:
    del db_key
    return _db.listar_vagas(tipo_oportunidade=tipo_oportunidade)


def invalidar_cache_vagas() -> None:
    """Limpa o cache de listagem de vagas após ações de escrita ou atualização manual."""
    _carregar_vagas_cached.clear()


def atualizar_status_e_invalidar(
    db: DatabaseManager,
    hash_uid: str,
    novo_status: str,
    motivo_descarte: Union[str, None] = None,
) -> bool:
    """Atualiza status no banco e invalida o cache da listagem."""
    ok = db.atualizar_status(hash_uid, novo_status, motivo_descarte=motivo_descarte)
    invalidar_cache_vagas()
    return ok


def carregar_vagas_por_tipo(
    db: DatabaseManager,
    tipo_oportunidade: str,
    use_cache: bool = True,
) -> List[Vaga]:
    """Carrega registros do banco isolando estritamente `EMPREGO` vs `FREELANCE`."""
    if not use_cache:
        return db.listar_vagas(tipo_oportunidade=tipo_oportunidade)
    db_key = f"{getattr(db, 'backend', 'sqlite')}:{getattr(db, 'database_url', None) or getattr(db, 'db_path', 'vagas.db')}"
    return _carregar_vagas_cached(db, tipo_oportunidade, db_key)


def filtrar_vagas_freelance(
    vagas: List[Vaga],
    texto_busca: Union[str, List[str]] = "",
    fontes_filtro: Union[str, List[str], None] = None,
    status_visao: str = "ATIVAS",
) -> List[Vaga]:
    """Filtra projetos freelance por status, fontes e termos em título, empresa ou descrição."""
    termos_texto = [
        _sem_acentos(t)
        for t in _normalizar_opcoes_filtro(texto_busca, ignorar="", dividir_virgula=True)
    ]
    fontes_sel = {
        f.lower()
        for f in _normalizar_opcoes_filtro(fontes_filtro, ignorar="Todas", dividir_virgula=False)
    }

    resultado: List[Vaga] = []
    for vaga in vagas:
        if (vaga.tipo_oportunidade or "EMPREGO").upper() != "FREELANCE":
            continue

        if status_visao == "ATIVAS" and vaga.status == "DESCARTADA":
            continue
        if status_visao == "FAVORITAS" and vaga.status != "FAVORITA":
            continue
        if status_visao == "DESCARTADAS" and vaga.status != "DESCARTADA":
            continue

        if fontes_sel and (vaga.fonte or "").lower() not in fontes_sel:
            continue

        if termos_texto:
            corpus = " ".join([
                _sem_acentos(vaga.titulo or ""),
                _sem_acentos(vaga.empresa or ""),
                _sem_acentos(vaga.descricao or ""),
            ])
            if not any(t in corpus for t in termos_texto):
                continue

        resultado.append(vaga)

    return resultado


def _render_batch_and_listagem(
    db: DatabaseManager,
    vagas_filtradas: List[Vaga],
    todas_vagas: List[Vaga],
    ns: str,
    empty_message: str,
    expander_label: str = "📄 Ver descrição / requisitos",
    is_freelance: bool = False,
    active_profile_hash: Union[str, None] = None,
) -> None:
    """Renderiza barra de cópia em lote, paginação e cards reutilizáveis entre abas."""
    sel_state_key = f"{ns}_selecionadas" if ns != "emp" else "vagas_selecionadas"
    batch_text_key = f"{ns}_ultimo_texto_lote" if ns != "emp" else "ultimo_texto_lote"
    cb_prefix = f"{ns}_sel_" if ns != "emp" else "sel_"
    page_size_key = f"{ns}_itens_por_pagina" if ns != "emp" else "itens_por_pagina"
    page_key = f"{ns}_pagina_atual" if ns != "emp" else "pagina_atual"

    selecionadas_ids: set[str] = st.session_state.setdefault(sel_state_key, set())
    total_sel = len(selecionadas_ids)
    b_col1, b_col2, b_col3, b_col4 = st.columns([2, 2, 2.5, 1.5])

    with b_col1:
        if st.button("☑️ Selecionar Todas as Visíveis", key=f"{ns}_sel_all", use_container_width=True, disabled=not vagas_filtradas):
            for vaga in vagas_filtradas:
                selecionadas_ids.add(vaga.hash_uid)
                st.session_state[f"{cb_prefix}{vaga.hash_uid}"] = True
            st.rerun()
    with b_col2:
        if st.button("⬜ Desmarcar Todas", key=f"{ns}_clear_all", use_container_width=True, disabled=total_sel == 0):
            for uid in list(selecionadas_ids):
                st.session_state[f"{cb_prefix}{uid}"] = False
            selecionadas_ids.clear()
            st.session_state[batch_text_key] = ""
            st.rerun()
    with b_col3:
        if st.button("📋 Copiar Vagas Selecionadas", key=f"{ns}_copy_batch", type="primary", use_container_width=True):
            if not selecionadas_ids:
                st.warning("Nenhuma vaga selecionada para cópia.")
            else:
                vagas_sel = _ordenar_vagas_selecionadas(vagas_filtradas, todas_vagas, selecionadas_ids)
                texto_lote = format_batch_jobs(vagas_sel)
                st.session_state[batch_text_key] = texto_lote
                copiado = copy_to_clipboard(texto_lote)
                if copiado:
                    qtd_label = "vaga copiada" if len(vagas_sel) == 1 else "vagas copiadas"
                    st.toast(f"{len(vagas_sel)} {qtd_label} para a área de transferência!", icon="✅")
                else:
                    st.warning("Área de transferência indisponível; visualize e copie o texto abaixo.")
    with b_col4:
        st.metric("Selecionadas", total_sel)

    if st.session_state.get(batch_text_key):
        with st.expander("📄 Visualizar texto copiado", expanded=False):
            st.code(st.session_state[batch_text_key], language="text")

    if not vagas_filtradas:
        st.info(empty_message)
        return

    col_pag1, col_pag2 = st.columns([2, 1])
    with col_pag1:
        por_pagina = st.selectbox("Itens por página", [25, 50, 100], index=0, key=page_size_key)
    total_paginas = max(1, math.ceil(len(vagas_filtradas) / por_pagina))
    st.session_state[page_key] = ajustar_pagina(
        st.session_state.get(page_key, 1),
        total_paginas,
    )
    with col_pag2:
        pagina_atual = st.number_input(
            "Página",
            min_value=1,
            max_value=total_paginas,
            step=1,
            key=page_key,
        )

    inicio = (pagina_atual - 1) * por_pagina
    fim = inicio + por_pagina
    vagas_pagina = vagas_filtradas[inicio:fim]

    st.caption(f"Mostrando {inicio + 1}–{min(fim, len(vagas_filtradas))} de {len(vagas_filtradas)} oportunidades.")

    for vaga in vagas_pagina:
        with st.container(border=True):
            sel_key = f"{cb_prefix}{vaga.hash_uid}"
            if sel_key not in st.session_state:
                st.session_state[sel_key] = vaga.hash_uid in selecionadas_ids

            hdr_col1, hdr_col2 = st.columns([0.85, 0.15])
            ia_info = format_ia_details(vaga, active_profile_hash=active_profile_hash)
            with hdr_col1:
                badge_tipo = "🛠️ FREELA" if is_freelance else ("🎯 P1" if vaga.prioridade == 1 else "💼 P2")
                badge_fav = " ⭐ **FAVORITA**" if vaga.status == "FAVORITA" else ""
                badge_ia = f" &nbsp; `{ia_info['badge']}`" if ia_info else ""
                badge_stale = " &nbsp; `⚠️ Perfil atualizado`" if ia_info and ia_info["desatualizada"] else ""
                st.markdown(f"#### {vaga.titulo} — *{vaga.empresa}* &nbsp; `{badge_tipo}`{badge_ia}{badge_stale}{badge_fav}")
            with hdr_col2:
                st.checkbox(
                    "Selecionar",
                    key=sel_key,
                    on_change=_sync_vaga_checkbox,
                    args=(vaga.hash_uid, sel_state_key, cb_prefix),
                )

            meta = (
                f"📍 **{vaga.localizacao or 'Brasil'}** ({vaga.modalidade or 'N/A'}) &nbsp;|&nbsp; "
                f"💰 **{vaga.salario_texto or 'A combinar'}** &nbsp;|&nbsp; "
                f"🌐 Fonte: `{vaga.fonte}`"
            )
            if vaga.status == "DESCARTADA" and vaga.motivo_descarte:
                meta += f" &nbsp;|&nbsp; ❌ *Motivo: {vaga.motivo_descarte}*"
            st.markdown(meta)

            if ia_info:
                with st.expander("🤖 Parecer IA — Resumo e Gaps", expanded=False):
                    if ia_info["desatualizada"]:
                        st.caption("⚠️ Parecer gerado com uma versão anterior do seu perfil; reanalise para atualizar.")
                    if ia_info["resumo"]:
                        st.markdown(f"**Resumo:** {ia_info['resumo']}")
                    if ia_info["pontos_fortes"]:
                        st.markdown("**Pontos fortes:** " + "; ".join(ia_info["pontos_fortes"]))
                    if ia_info["gaps"]:
                        st.markdown("**Gaps / Atenção:** " + "; ".join(ia_info["gaps"]))

            has_desc, desc_conteudo = format_description_state(vaga)
            if has_desc:
                with st.expander(expander_label, expanded=False):
                    st.markdown(desc_conteudo)
            else:
                st.caption(desc_conteudo)

            a_col1, a_col2, a_col3, a_col4 = st.columns(4)
            with a_col1:
                if vaga.status == "FAVORITA":
                    if st.button("★ Remover Favorito", key=f"{ns}_fav_{vaga.hash_uid}", use_container_width=True):
                        atualizar_status_e_invalidar(db, vaga.hash_uid, "NOVA")
                        st.rerun()
                else:
                    if st.button("⭐ Favoritar", key=f"{ns}_fav_{vaga.hash_uid}", use_container_width=True):
                        atualizar_status_e_invalidar(db, vaga.hash_uid, "FAVORITA")
                        st.rerun()

            with a_col2:
                if vaga.status == "DESCARTADA":
                    if st.button("♻️ Restaurar", key=f"{ns}_res_{vaga.hash_uid}", use_container_width=True):
                        atualizar_status_e_invalidar(db, vaga.hash_uid, "NOVA", motivo_descarte=None)
                        st.rerun()
                else:
                    if st.button("🗑️ Descartar", key=f"{ns}_del_{vaga.hash_uid}", use_container_width=True):
                        atualizar_status_e_invalidar(
                            db,
                            vaga.hash_uid,
                            "DESCARTADA",
                            motivo_descarte="Descartada manualmente pelo usuário",
                        )
                        st.rerun()

            with a_col3:
                if vaga.link:
                    link_label = "↗️ Acessar Projeto" if is_freelance else "↗️ Acessar Vaga"
                    st.link_button(link_label, url=vaga.link, use_container_width=True)

            with a_col4:
                if st.button("📋 Copiar Link", key=f"{ns}_cp_{vaga.hash_uid}", use_container_width=True):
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
                key=f"{ns}_btn_pag_anterior_rodape",
                use_container_width=True,
                disabled=pagina_atual <= 1,
                on_click=_ir_para_pagina,
                args=(pagina_atual - 1, total_paginas, page_key),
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
                key=f"{ns}_btn_pag_proxima_rodape",
                use_container_width=True,
                disabled=pagina_atual >= total_paginas,
                on_click=_ir_para_pagina,
                args=(pagina_atual + 1, total_paginas, page_key),
            )

    _render_scroll_top_if_needed()


def main():
    st.set_page_config(
        page_title="BuscaEmprego - Central de Vagas",
        page_icon="💼",
        layout="wide",
    )

    st.session_state.setdefault("vagas_selecionadas", set())
    st.session_state.setdefault("ultimo_texto_lote", "")
    st.session_state.setdefault("frl_selecionadas", set())
    st.session_state.setdefault("frl_ultimo_texto_lote", "")
    db = get_database_manager("vagas.db")
    taxonomy = load_taxonomy("config/categorias.yaml")
    area_map = get_macro_area_map(taxonomy)
    active_profile_state = load_profile()
    active_profile_hash = active_profile_state.perfil_hash if active_profile_state.salvo else None

    st.title("💼 BuscaEmprego — Central Interativa de Vagas")
    st.caption("Explore oportunidades coletadas, gerencie favoritos/descartes ou dispare buscas sob demanda.")

    tab_explorar, tab_freelance, tab_buscar, tab_perfil = st.tabs([
        "📂 Explorar Vagas",
        "🛠️ Vagas Freelance",
        "🔍 Busca Sob Demanda",
        "👤 Meu Perfil",
    ])

    with tab_explorar:
        todas_vagas = carregar_vagas_por_tipo(db, "EMPREGO")

        with st.sidebar:
            st.header("👁️ Visualização")
            visao_opcao = st.radio(
                "Exibir",
                ["Ativas", "⭐ Favoritas", "🗑️ Descartadas"],
                label_visibility="collapsed",
            )
            status_visao = STATUS_VISAO_MAP[visao_opcao]

            st.divider()
            st.header("🎛️ Filtros de Vagas")
            if st.button("🔄 Atualizar Dados", use_container_width=True):
                invalidar_cache_vagas()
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

            st.divider()
            emp_ia_filtro = st.selectbox(
                "🤖 Compatibilidade IA",
                IA_COMPAT_OPTIONS,
                index=0,
                key="emp_ia_filtro",
            )
            emp_ia_ordenar = st.checkbox(
                "📊 Ordenar por maior Score IA",
                value=False,
                key="emp_ia_ordenar",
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
        vagas_filtradas = filtrar_por_compatibilidade_ia(
            vagas_filtradas,
            filtro_ia=emp_ia_filtro,
            ordenar_por_score=emp_ia_ordenar,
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

        _render_batch_and_listagem(
            db=db,
            vagas_filtradas=vagas_filtradas,
            todas_vagas=todas_vagas,
            ns="emp",
            empty_message="Nenhuma vaga encontrada nesta visualização. Tente ajustar os filtros ou use a aba 'Busca Sob Demanda'.",
            expander_label="📄 Ver descrição / requisitos",
            is_freelance=False,
            active_profile_hash=active_profile_hash,
        )

    with tab_freelance:
        st.subheader("🛠️ Busca Sob Demanda e Mural Freelance")
        st.caption("Consulte projetos e contratos remotos por termo/stack (PT e EN) sem misturar com as vagas CLT/PJ tradicionais.")

        with st.container(border=True):
            frl_termos_input = st.text_input(
                "Termos ou stacks (PT / EN, separados por vírgula)",
                value="python, scraping, automação",
                placeholder="Ex: python, sql, fastapi, automação, scraping, data pipeline",
                key="frl_termos_busca",
            )
            st.markdown("**Fontes Freelance:**")
            ff_col1, ff_col2, ff_col3, ff_col4 = st.columns(4)
            with ff_col1:
                use_99freelas = st.checkbox("99Freelas (PT)", value=True, key="frl_src_99")
            with ff_col2:
                use_freelancer = st.checkbox("Freelancer.com (PT/EN)", value=True, key="frl_src_freelancer")
            with ff_col3:
                use_reddit = st.checkbox("Reddit [Hiring]", value=True, key="frl_src_reddit")
            with ff_col4:
                use_himalayas = st.checkbox("Himalayas (Contractor/PT)", value=True, key="frl_src_himalayas")

            if st.button("🔍 Buscar Projetos Freelance", type="primary", key="btn_buscar_freelance"):
                termos_frl = [t.strip() for t in frl_termos_input.split(",") if t.strip()]
                if not termos_frl:
                    st.error("Informe ao menos um termo ou stack para consultar.")
                elif not any([use_99freelas, use_freelancer, use_reddit, use_himalayas]):
                    st.error("Selecione pelo menos uma fonte freelance.")
                else:
                    frl_service = FreelanceSearchService(db=db)
                    with st.spinner("Consultando plataformas freelance (janela de 14 dias)..."):
                        res_frl = frl_service.buscar_sob_demanda(
                            termos=termos_frl,
                            use_99freelas=use_99freelas,
                            use_freelancer=use_freelancer,
                            use_reddit=use_reddit,
                            use_himalayas=use_himalayas,
                        )
                        invalidar_cache_vagas()

                    st.success(
                        f"Busca freelance concluída em {', '.join(res_frl['fontes_consultadas'])}! "
                        f"Coletadas: **{res_frl['coletadas']}** | "
                        f"Novas salvas: **{res_frl['novas_salvas']}** | "
                        f"Duplicadas: **{res_frl['duplicadas']}** | "
                        f"Expiradas (>14d/encerradas): **{res_frl['expiradas']}**"
                    )
                    if res_frl["erros_por_fonte"]:
                        st.warning(f"Algumas fontes falharam durante a coleta: {res_frl['erros_por_fonte']}")

        todas_freelances = carregar_vagas_por_tipo(db, "FREELANCE")

        st.divider()
        flt_col1, flt_col2, flt_col3 = st.columns([2, 1.5, 1.5])
        with flt_col1:
            frl_texto_filtro = st.text_input(
                "🔎 Filtrar projetos salvos",
                placeholder="Filtrar por título, cliente, descrição ou stack...",
                key="frl_filtro_texto",
            )
        with flt_col2:
            frl_fontes_filtro = st.multiselect(
                "🌐 Fontes",
                FREELANCE_FONTES,
                placeholder="Todas as fontes",
                key="frl_filtro_fontes",
            )
        with flt_col3:
            frl_visao_opcao = st.radio(
                "Status",
                ["Ativas", "⭐ Favoritas", "🗑️ Descartadas"],
                horizontal=True,
                key="frl_filtro_status",
            )

        ia_flt_col1, ia_flt_col2 = st.columns([2, 1.5])
        with ia_flt_col1:
            frl_ia_filtro = st.selectbox(
                "🤖 Compatibilidade IA",
                IA_COMPAT_OPTIONS,
                index=0,
                key="frl_ia_filtro",
            )
        with ia_flt_col2:
            frl_ia_ordenar = st.checkbox(
                "📊 Ordenar por maior Score IA",
                value=False,
                key="frl_ia_ordenar",
            )

        freelances_filtradas = filtrar_vagas_freelance(
            vagas=todas_freelances,
            texto_busca=frl_texto_filtro,
            fontes_filtro=frl_fontes_filtro,
            status_visao=STATUS_VISAO_MAP[frl_visao_opcao],
        )
        freelances_filtradas = filtrar_por_compatibilidade_ia(
            freelances_filtradas,
            filtro_ia=frl_ia_filtro,
            ordenar_por_score=frl_ia_ordenar,
        )

        m_col1, m_col2, m_col3 = st.columns(3)
        m_col1.metric("Projetos Exibidos", len(freelances_filtradas))
        m_col2.metric("Total Freelance Salvos", len(todas_freelances))
        m_col3.metric("⭐ Favoritos Freelance", sum(1 for v in todas_freelances if v.status == "FAVORITA"))

        st.divider()

        _render_batch_and_listagem(
            db=db,
            vagas_filtradas=freelances_filtradas,
            todas_vagas=todas_freelances,
            ns="frl",
            empty_message="Nenhum projeto freelance encontrado. Use o painel acima para buscar por termos/stacks ou ajuste os filtros locais.",
            expander_label="📄 Ver descrição e requisitos",
            is_freelance=True,
            active_profile_hash=active_profile_hash,
        )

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
                    invalidar_cache_vagas()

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

    with tab_perfil:
        render_profile_tab()


if __name__ == "__main__":
    main()
