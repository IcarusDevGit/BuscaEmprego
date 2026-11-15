# Proposal: novas-fontes-vagas

## Why

A API da Adzuna possui um limite restrito de 25 chamadas gratuitas em sua chave de testes, o que limita o volume e a frequência das coletas de vagas. Ao mesmo tempo, plataformas fechadas como o LinkedIn apresentam barreiras anti-bot severas (bloqueios HTTP 429 e desafios CAPTCHA). Para suprir a necessidade de mais vagas em diversas áreas de atuação (tanto em Tecnologia/Banco de Dados quanto em atendimento, logística, vendas e saúde para apoiar contatos), o sistema precisa integrar fontes abertas, robustas e de alto volume no Brasil, com destaque para a API oficial do Jooble Brasil, a agregação via Google Jobs e a expansão de repositórios abertos do GitHub Brasil.

## What Changes

- **Integração do Jooble Brasil (`JoobleCollector`)**: Coletor oficial utilizando a REST API gratuita do Jooble (`POST https://br.jooble.org/api/{key}`) com limite padrão de ~100 requisições diárias, suporte a palavras-chave (`keywords`), localização (`location: "Rio de Janeiro"` ou `"Brasil"`), paginação e normalização de salários, empresa e link original.
- **Expansão de Repositórios do GitHub Brasil (`GitHubJobsCollector`)**: Ampliação dos repositórios monitorados para incluir `datascience-br/vagas`, `react-brasil/vagas`, `php-brasil/vagas`, `dotnet-brasil/vagas` e `qa-brasil/vagas`, além dos já suportados `backend-br` e `frontendbr`.
- **Integração do Google Jobs (`GoogleJobsCollector`)**: Coletor agregador baseado na busca estruturada do Google Jobs (via SerpApi ou engine correspondente), permitindo capturar vagas indexadas de portais públicos sem sofrer bloqueios diretos de scraping.
- **Aprimoramento do Coletor Gupy (`GupyCollector`)**: Suporte a parâmetros adicionais de busca sob demanda por estado, cidade e modalidade.
- **Configuração de Ambiente (`.env.example`)**: Inclusão de variáveis para as novas chaves opcionais (`JOOBLE_API_KEY`, `SERPAPI_API_KEY`).

## Capabilities

### New Capabilities
<!-- Nenhuma nova capacidade necessária; as adições ampliam a capacidade existente de ingestão. -->

### Modified Capabilities
- `job-ingestion`: Adiciona requisitos para coleta oficial de vagas do Jooble Brasil e do Google Jobs, além de expandir o escopo de repositórios do GitHub Brasil monitorados.

## Impact

- **Código e Arquivos**:
  - Criação de `src/collectors/jooble.py` e testes correspondentes em `tests/test_collector_jooble.py`.
  - Criação de `src/collectors/google_jobs.py` e testes em `tests/test_collector_google_jobs.py`.
  - Atualização de `src/collectors/github.py` para suportar lista configurável de repositórios comunitários.
  - Atualização de `.env.example` e documentação de configuração.
- **APIs Externas**: Consumo da API do Jooble (requer chave gratuita gerada no portal da Jooble Brasil) e opcionalmente Google Jobs.
