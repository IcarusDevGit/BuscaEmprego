# Proposal: descricao-vagas-interface

## Why

Atualmente a interface em Streamlit exibe apenas metadados resumidos de cada vaga (título, empresa, localização, modalidade, faixa salarial e fonte), obrigando o usuário a abrir o link externo de todas as oportunidades apenas para ler requisitos e atribuições. Como os coletores já recebem a descrição na ingestão (`VagaRaw.descricao`), mas o dado é descartado antes da persistência, guardar e exibir esse conteúdo em um dropdown recolhido por padrão agiliza significativamente a triagem diária.

## What Changes

- **Persistência da Descrição/Requisitos (`Vaga` e `vagas.db`)**: Inclusão do campo opcional `descricao` no modelo `Vaga` e de coluna `descricao TEXT` na tabela `vagas` (com migração idempotente `ALTER TABLE` para bancos já existentes).
- **Propagação e Higienização na Coleta/Busca**: Preservação e limpeza (remoção de tags HTML/entidades e normalização de quebras de linha/espaços) de `VagaRaw.descricao` tanto no fluxo automático (`FilterEngine`) quanto na busca sob demanda (`SearchService`), exibindo o texto completo limpo (Abordagem B) sem alterar o status de vagas já triadas pelo usuário.
- **Dropdown Recolhido por Card no Streamlit**: Adição de componente `st.expander` recolhido por padrão dentro de cada card em `app.py`, exibindo a descrição/requisitos da vaga sob demanda ao clique ou aviso discreto quando a vaga não possuir descrição salva.

## Capabilities

### New Capabilities
- `job-ui-description`: Exibe a descrição e requisitos limpos de cada vaga dentro de um dropdown (`st.expander`) recolhido por padrão nos cards da interface, com tratamento adequado para vagas sem descrição disponível.

### Modified Capabilities
- `job-persistence`: Estende o esquema relacional da tabela `vagas` e o modelo `Vaga` para armazenar a descrição limpa das oportunidades com migração retrocompatível e atualização segura quando ausente.

## Impact

- **Modelos e Utilitários (`src/models.py`, `src/utils.py`)**: Inclusão de `descricao: Optional[str] = None` em `Vaga` e helper de limpeza de HTML/texto (`clean_job_description`).
- **Persistência (`src/database.py`)**: Inclusão da coluna `descricao` no `DDL_VAGAS`, migração idempotente em `_init_db`, gravação/leitura em `salvar_vaga` e `listar_vagas`, e preenchimento de `descricao` ausente em recoletas sem sobrescrever `status`/`motivo_descarte`.
- **Pipeline e Serviço (`src/filter_engine.py`, `src/services/search_service.py`)**: Propagação de `vaga_raw.descricao` higienizada na criação de `Vaga`.
- **Interface (`app.py`)**: Adição do dropdown `st.expander` em cada card da aba `Explorar Vagas`.
- **Testes**: Novos testes unitários cobrindo limpeza de HTML, persistência/migração da coluna `descricao` e propagação nos fluxos de conversão.
