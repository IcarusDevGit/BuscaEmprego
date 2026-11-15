# Design: novas-fontes-vagas

## Context

Atualmente o sistema possui quatro coletores em `src/collectors/`: Gupy, GitHub, Remotive e Adzuna. A Adzuna está limitada a 25 chamadas na chave gratuita de teste. Para diversificar as fontes e viabilizar a coleta de vagas de todas as áreas com alto volume no Brasil, adicionaremos suporte ao Jooble Brasil, ao Google Jobs e expandiremos os repositórios comunitários do GitHub Brasil. Para detalhes de motivação e escopo, veja `proposal.md`.

## Goals / Non-Goals

**Goals:**
- Implementar `JoobleCollector` em `src/collectors/jooble.py` consumindo a REST API oficial do Jooble Brasil com tratamento seguro de credenciais via `.env` (`JOOBLE_API_KEY`).
- Expandir `GitHubJobsCollector` em `src/collectors/github.py` com lista configurável de repositórios comunitários (`datascience-br/vagas`, `react-brasil/vagas`, `php-brasil/vagas`, `dotnet-brasil/vagas`, `qa-brasil/vagas`).
- Implementar `GoogleJobsCollector` em `src/collectors/google_jobs.py` como fonte agregadora complementar (gated em `SERPAPI_API_KEY`).
- Normalizar todos os retornos no modelo unificado `VagaRaw` com limpeza de URLs (UTMs) e parsing de salários via `SalaryParser`.
- Garantir que a ausência de chaves opcionais no `.env` pule os coletores sem quebrar o pipeline.

**Non-Goals:**
- Scraping direto de páginas do LinkedIn (descartado por enquanto devido a CAPTCHAs, Cloudflare e limites HTTP 429).
- Automação de candidatura em portais externos.

## Decisions

### 1. Integração com a REST API do Jooble Brasil
- **Endpoint:** `POST https://br.jooble.org/api/{key}`
- **Payload:**
  ```json
  {
    "keywords": "Analista de Dados",
    "location": "Rio de Janeiro",
    "page": 1,
    "ResultOnPage": 20
  }
  ```
- **Mapeamento para `VagaRaw`:**
  - `title` → `titulo`
  - `company` → `empresa`
  - `location` → `localizacao`
  - `salary` → `salario_texto` (processado por `SalaryParser` para derivar `salario_min` e `salario_max`)
  - `link` → `link_original` e `link_candidatura` (limpo de UTMs)
  - `snippet` → `descricao`
  - `fonte` → `"Jooble"`

### 2. Expansão dos Repositórios Comunitários do GitHub
- **Escolha:** Permitir lista customizável de repositórios em `GitHubJobsCollector.__init__(repositories=...)`.
- **Repositórios Padrão:**
  - `backend-br/vagas`
  - `frontendbr/vagas`
  - `datascience-br/vagas`
  - `react-brasil/vagas`
  - `php-brasil/vagas`
  - `dotnet-brasil/vagas`
  - `qa-brasil/vagas`

### 3. Coletor Opcional do Google Jobs
- **Escolha:** Ativação condicional baseada na presença de `SERPAPI_API_KEY` no `.env`.
- **Racional:** O Google Jobs agrega vagas públicas do mercado (inclusive vagas de sites corporativos e portais fechados), oferecendo uma camada extra de descoberta sem risco de bloqueio direto por scraping.

## Risks / Trade-offs

- **[Necessidade de Chave Jooble]** Exige cadastro simples no portal da Jooble Brasil para receber a chave por e-mail → **Mitigação:** `JoobleCollector` verifica a existência de `JOOBLE_API_KEY`. Se não estiver presente, registra aviso em log e segue com os outros coletores sem erros.
- **[Aumento no tempo total de coleta]** Mais repositórios do GitHub e chamadas adicionais podem aumentar o tempo de execução → **Mitigação:** Paginação com limite seguro de itens por repositório (ex: 20-30 issues abertas) e timeout padrão de 10s nas requisições HTTP.

## Migration Plan

1. Adicionar as variáveis ao arquivo `.env.example`:
   ```bash
   JOOBLE_API_KEY=
   SERPAPI_API_KEY=
   ```
2. Manter compatibilidade reversa com o banco de dados `vagas.db` (campo `fonte` receberá `"Jooble"` e `"GoogleJobs"` normalmente).
