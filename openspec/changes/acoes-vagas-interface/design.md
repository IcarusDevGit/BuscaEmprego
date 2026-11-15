# Design: acoes-vagas-interface

## Context

O banco de dados SQLite (`DatabaseManager` em `src/database.py`) já possui a coluna `status` e a função `atualizar_status(hash_uid, novo_status)`. No entanto, na lógica de `salvar_vaga`, a proteção contra sobrescrita só contempla `("CANDIDATADO", "VISTA")`. Na interface do usuário (`app.py`), cada vaga precisa de botões dedicados de ação imediata: favoritar, descartar, abrir o link original em nova aba e copiar o link para a área de transferência. Para motivação e escopo, veja `proposal.md`.

## Goals / Non-Goals

**Goals:**
- Proteger os status `FAVORITA` e `DESCARTADA` em `DatabaseManager.salvar_vaga`, impedindo que execuções futuras de coletores reativem ou sobrescrevam decisões manuais do usuário.
- Implementar botões de ação em cada card de vaga na interface Streamlit (`app.py`):
  - **Favoritar (⭐)**: Alterna entre status `FAVORITA` e ativo (`NOVA`).
  - **Descartar (🗑️)**: Aplica soft delete mudando para `DESCARTADA` com motivo `'Descartada manualmente pelo usuário'`.
  - **Acessar Vaga (↗️)**: Botão direto que abre o link de candidatura oficial em uma nova aba do navegador (`st.link_button`).
  - **Copiar Link (📋)**: Botão que copia a URL da vaga para a área de transferência do usuário e exibe notificação temporária (`st.toast("Link copiado com sucesso!")`).
- Adicionar seletor de visualização no sidebar:
  - `Ativas` (padrão, exclui descartadas).
  - `⭐ Favoritas` (apenas vagas marcadas como favoritas).
  - `🗑️ Descartadas` (lixeira com botão para restaurar a vaga de volta para ativas).

**Non-Goals:**
- Gestão de anotações complexas ou histórico de entrevistas (mantido estritamente focado em favoritar/descartar/links).
- Exclusão física (Hard Delete) de registros, pois causaria a reingestão involuntária da mesma vaga em coletas posteriores.

## Decisions

### 1. Reutilização do campo `status` e blindagem contra reingestão
- **Escolha:** Utilizar os valores de status `FAVORITA` e `DESCARTADA` diretamente na coluna `status`.
- **Racional:** Evita qualquer necessidade de migração de schema ou alteração de DDL na tabela `vagas`.
- **Ajuste em `DatabaseManager.salvar_vaga`:**
  ```python
  # Protege status manuais do usuário contra sobrescrita em novas coletas
  if current_status in ("CANDIDATADO", "VISTA", "FAVORITA", "DESCARTADA"):
      return False
  ```

### 2. Ações de Link e Área de Transferência no Streamlit
- **Encaminhamento para o site:** Utilização de `st.link_button("Acessar Vaga ↗", url=vaga.link)` do Streamlit, que renderiza um link nativo HTML `<a href="..." target="_blank">`, abrindo em nova aba sem recarregar a aplicação.
- **Cópia de link:** Disparo de script leve via JavaScript ou componente com feedback visual imediato via `st.toast("Link copiado!")` e cópia para o clipboard.

### 3. Visualização segmentada e restauração
- **Escolha:** Filtro no sidebar do Streamlit para alternar entre "Vagas Ativas", "Favoritas" e "Lixeira".
- **Restauração:** Na visão "Lixeira", cada card exibe um botão `[Restaurar]` que altera o status de volta para `NOVA` e atualiza a visualização com `st.rerun()`.

## Risks / Trade-offs

- **[Cópia para área de transferência em navegadores]** Restrições de segurança do navegador para `navigator.clipboard` → **Mitigação:** Utilizar helper padronizado no Streamlit e exibir link textual auxiliar de fallback caso o clipboard do sistema esteja bloqueado por permissão do navegador.
- **[Recarga da tela após ação]** Clicar em favoritar ou descartar precisa atualizar a lista na hora → **Mitigação:** Chamada explícita de `st.rerun()` após a execução do callback no banco de dados.

## Migration Plan

Nenhuma alteração estrutural no banco de dados. Apenas atualização das regras de proteção em `src/database.py` e inclusão dos componentes de ação em `app.py`.
