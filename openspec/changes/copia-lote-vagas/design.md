# Design: copia-lote-vagas

## Context

A aplicação em Streamlit lista as oportunidades na tela, mas copiar links individualmente é ineficiente quando o usuário deseja compilar pacotes de vagas para si ou para amigos. Esta funcionalidade introduz seleção em lote e exportação formatada para a área de transferência sem dependências de serviços externos. Para motivação e escopo, veja `proposal.md`.

## Goals / Non-Goals

**Goals:**
- Manter o estado das vagas selecionadas na sessão do Streamlit (`st.session_state["vagas_selecionadas"]`).
- Permitir seleção individual via checkbox em cada card de vaga.
- Fornecer botão "Selecionar Todas as Visíveis" que adiciona ao carrinho de seleção todas as vagas que atendem ao filtro ativo no momento (incluindo filtros de texto, cargo, localização ou a aba de favoritas).
- Fornecer botão "Desmarcar Todas" para esvaziar a seleção ativa.
- Implementar função de formatação de mensagens em lote (`format_batch_jobs(vagas) -> str`).
- Copiar o resumo compilado para a área de transferência com notificação visual imediata (`st.toast`).

**Non-Goals:**
- Integrações diretas de mensageria (APIs de WhatsApp, Telegram ou envio de e-mails), mantendo a implementação 100% offline e focada em cópia para a área de transferência.

## Decisions

### 1. Gestão de Estado de Seleção com `st.session_state`
- **Estrutura:** Um conjunto de identificadores `st.session_state["vagas_selecionadas"] = set()`.
- **Ação "Selecionar Todas as Visíveis":**
  ```python
  if st.button("Selecionar Todas as Visíveis"):
      for vaga in vagas_filtradas_atuais:
          st.session_state["vagas_selecionadas"].add(vaga.hash_uid)
      st.rerun()
  ```
- **Ação "Desmarcar Todas":**
  ```python
  if st.button("Desmarcar Todas"):
      st.session_state["vagas_selecionadas"].clear()
      st.rerun()
  ```

### 2. Formato do Resumo de Vagas em Lote
- **Estrutura do Texto Copiado:**
  ```text
  💼 Oportunidades Selecionadas (N vagas):

  1. Titulo da Vaga — Nome da Empresa
     📍 Localização (Modalidade) | 💰 Salário
     🔗 Link direto

  2. ...
  ```
- **Tratamento:** Caso salário não esteja informado, exibe "A combinar". URLs são normalizadas e limpas de parâmetros de rastreamento.

### 3. Cópia para a Área de Transferência
- **Mecanismo:** Execução de helper de clipboard com feedback visual `st.toast(f"{total} vagas copiadas para a área de transferência!")` e exibição de bloco de texto colapsável com `st.code` como fallback visual.

## Risks / Trade-offs

- **[Persistência da seleção ao mudar filtros]** Se o usuário seleciona 2 vagas em um filtro e muda para outro filtro → **Decisão:** As vagas previamente selecionadas continuam no conjunto `vagas_selecionadas`, permitindo montar um carrinho combinando buscas diferentes. O botão "Desmarcar Todas" permite limpar tudo a qualquer momento.

## Migration Plan

Nenhuma migração de banco de dados ou dependência externa. Funcionalidade construída em `src/utils.py` e componentes de interface em `app.py`.
