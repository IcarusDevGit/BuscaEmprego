# Proposal: acoes-vagas-interface

## Why

Após a listagem de vagas na interface gráfica, os usuários necessitam de mecanismos imediatos de tomada de decisão para organizar seu fluxo diário. Atualmente não há como salvar oportunidades de alto interesse para retorno posterior, nem como descartar vagas indesejadas sem que elas sejam reimportadas na próxima coleta. Além disso, a navegação exige ações rápidas para encaminhar o usuário diretamente à página oficial da vaga e copiar a URL para compartilhamento ou candidatura externa.

## What Changes

- **Ação de Favoritar / Desfavoritar**: Adição de ação na interface para alternar o status da vaga entre ativa e `FAVORITA`, com filtro dedicado para visualizar a lista de favoritos.
- **Ação de Descartar (Soft Delete Anti-Reingestão)**: Adição de ação de descarte que atualiza a vaga para `DESCARTADA` com motivo registrado, retirando-a da visualização principal e impedindo que coletores futuros a reativem como nova.
- **Ação de Encaminhar para o Site da Vaga**: Botão visual de link externo direto que abre a página original de candidatura da vaga em nova aba do navegador.
- **Ação de Copiar Link da Vaga**: Mecanismo para copiar a URL da vaga diretamente para a área de transferência do sistema operacional.
- **Filtro de Exibição por Status na Interface**: Seletor rápido para alternar entre "Vagas Ativas", "⭐ Apenas Favoritas" e "🗑️ Descartadas / Lixeira" (com opção de restaurar).

## Capabilities

### New Capabilities
- `job-ui-actions`: Fornece controles de interação na interface para favoritar, descartar, abrir o link da oportunidade e copiar a URL para a área de transferência.

### Modified Capabilities
- `job-persistence`: Atualiza os status válidos do ciclo de vida da vaga para incluir explicitamente o estado `FAVORITA` e garantir persistência da ação do usuário contra sobrescritas de coletas automáticas.

## Impact

- **Código e Arquivos**:
  - Atualização de `src/database.py` para garantir que `atualizar_status` suporte `FAVORITA` e que `salvar_vaga` proteja vagas com status `FAVORITA` e `DESCARTADA` contra reinserção/sobrescrita.
  - Atualização da interface Streamlit (`app.py`) adicionando botões e callbacks por item: favoritar (⭐), descartar (🗑️), abrir vaga (↗️) e copiar link (📋).
- **Banco de Dados**: Nenhuma alteração de DDL estrutural necessária; reutiliza a coluna `status` e as rotinas existentes.
- **Experiência do Usuário**: Facilita triagem diária e candidatura rápida sem sair da aplicação.
