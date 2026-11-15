# Proposal: interface-streamlit-vagas

## Why

Os relatórios diários em arquivos Markdown (`.md`) tornaram-se difíceis de navegar e explorar à medida que o volume de vagas ativas ultrapassou centenas de registros. Não há mecanismo rápido de busca textual, filtragem dinâmica nem categorização além das prioridades 1 e 2. Além disso, para apoiar amigos e contatos em busca de oportunidades fora do nicho restrito inicial, é necessária uma interface visual simples e local que permita navegar pelas vagas salvas e acionar buscas imediatas sob demanda para qualquer área de atuação do mercado de trabalho.

## What Changes

- **Taxonomia Geral de Cargos (`config/categorias.yaml`)**: Mapeamento estruturado cobrindo as 13 principais macro-áreas do mercado de trabalho brasileiro (Tecnologia/Dados, Atendimento/Telemarketing, Vendas, Administrativo/Financeiro, Logística, Saúde, etc.) com termos de busca e sinônimos correspondentes.
- **Aplicação Web Local em Streamlit (`app.py`)**: Interface gráfica executada localmente em Python puro com duas abas principais:
  - **Aba 1 (Explorar Vagas)**: Visualização interativa das vagas armazenadas em `vagas.db`, com filtros múltiplos por Macro-Área, Cargo/Especialidade, Localização, Modalidade e busca por texto livre, além de links diretos para candidatura.
  - **Aba 2 (Busca Sob Demanda)**: Formulário para disparar coletas instantâneas por cargo/área, cidade e modalidade, integrando os coletores (Gupy como fonte padrão ilimitada e Adzuna como opção com aviso da cota de 25 chamadas), persistindo e deduplicando automaticamente os novos resultados no banco.
- **Serviço de Execução de Busca (`src/services/` ou módulo integrado)**: Orquestrador sob demanda que reutiliza os coletores existentes de forma desacoplada do cron diário.
- **Dependências do Projeto (`requirements.txt`)**: Adição da biblioteca `streamlit` ao ambiente virtual.

## Capabilities

### New Capabilities
- `job-ui`: Fornece interface gráfica interativa local para exploração dinâmica de vagas armazenadas, navegação por taxonomia profissional e disparo controlado de coletas de vagas sob demanda.

### Modified Capabilities
<!-- Nenhuma especificação existente teve seus requisitos alterados; a interface consome os dados e serviços existentes sem quebrar contratos anteriores. -->

## Impact

- **Código e Arquivos**:
  - Criação de `app.py` (aplicação Streamlit).
  - Criação de `config/categorias.yaml` (dicionário declarativo de categorias e sinônimos de mercado).
  - Criação de módulo de orquestração sob demanda para a UI (ex: `src/services/search_service.py`).
  - Adição de `streamlit` em `requirements.txt`.
- **Banco de Dados**: Reutiliza `vagas.db` e as tabelas existentes sem alterações de schema impeditivas.
- **APIs Externas**: As buscas sob demanda chamam a API pública da Gupy e, quando explicitamente solicitado pelo usuário, a API da Adzuna com proteção de cota.
