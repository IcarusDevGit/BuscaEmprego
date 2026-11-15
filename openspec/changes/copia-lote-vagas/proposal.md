# Proposal: copia-lote-vagas

## Why

Copiar links de vagas um a um na interface torna-se um processo lento e repetitivo ao compilar listas de oportunidades para enviar a amigos ou salvar em notas pessoais. É necessária uma funcionalidade na interface que permita selecionar múltiplas vagas (manualmente ou através de um atalho para selecionar todas as vagas exibidas no filtro atual) e copiar todo o pacote de oportunidades formatado de uma só vez para a área de transferência.

## What Changes

- **Seleção Individual por Checkbox**: Cada card de vaga exibido na interface ganha uma caixa de seleção para inclusão em lote.
- **Botão "Selecionar Todas as Visíveis"**: Ação que marca instantaneamente todas as vagas atualmente exibidas na tela (respeitando qualquer filtro ativo de cargo, local, modalidade ou a visão de favoritas).
- **Botão "Desmarcar Todas"**: Ação para limpar a seleção ativa com um clique.
- **Painel de Ações em Lote**: Barra de controle exibindo o total de vagas selecionadas e o botão de ação principal.
- **Cópia em Lote Formatada**: Geração de texto estruturado contendo cargo, empresa, localização, salário e link direto de cada vaga marcada, com cópia para a área de transferência e aviso temporário (`toast`).

## Capabilities

### New Capabilities
- `job-batch-export`: Fornece controles de seleção em lote (individual e total por filtro) e exportação/cópia de pacotes formatados de vagas para a área de transferência.

### Modified Capabilities
<!-- Nenhuma especificação existente de persistência ou ingestão é alterada; a funcionalidade opera na camada de apresentação. -->

## Impact

- **Código e Arquivos**:
  - Atualização do componente de listagem de vagas em `app.py`.
  - Módulo utilitário de formatação de mensagens em lote (ex: `src/utils.py` ou helper em `src/services/`).
  - Criação de testes unitários para a formatação do pacote de vagas em `tests/test_batch_export.py`.
- **Dependências**: Utiliza recursos nativos do Streamlit (`st.session_state`, `st.checkbox`, `st.button`, `st.toast`).
