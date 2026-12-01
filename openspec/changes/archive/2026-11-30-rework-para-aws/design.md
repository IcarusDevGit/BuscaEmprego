# Design: rework-para-aws

## Context

Veja `proposal.md` para a motivação e escopo. Atualmente:
- `src/database.py` (`DatabaseManager`) instancia `sqlite3.connect(self.db_path)` em cada operação e executa `_init_db()` (DDL + checagens + índices) em toda criação do objeto.
- `main.py`, `src/services/search_service.py`, `src/services/freelance_service.py` e `src/services/ai_matching_service.py` salvam/atualizam um registro por vez, além de rodarem todos os coletores de forma sequencial (todos baseados exclusivamente em `httpx` + stdlib, sem Playwright/Selenium).
- `app.py` roda localmente em Streamlit, recarregando `EMPREGO` e `FREELANCE` completos e reexecutando `_init_db()` a cada rerun.
- Todos os coletores são síncronos sobre `httpx.Client`, com `timeout=15.0`.

Restrições do usuário confirmadas em exploração:
- **Zero custo / zero risco de cobrança futura:** execução na AWS sob **AWS Free Plan** (sandbox com créditos e bloqueio automático sem fatura surpresa) usando apenas serviços serverless leves (`EventBridge Scheduler` + `AWS Lambda` + `SSM Parameter Store` + `CloudWatch Logs` com retenção curta), e banco relacional **Neon (PostgreSQL)** que continua gratuito mesmo após o término dos 6 meses do Free Plan.
- **Interface & IA:** manter `app.py` rodando localmente conectado ao Neon e manter a skill `.agents/skills/analisar-vagas/SKILL.md` operando localmente via `ai_matching_service` contra o Neon, sem notificações externas (e-mail/SNS/webhook).

## Goals / Non-Goals

**Goals:**
- Suportar **PostgreSQL (Neon)** via `DATABASE_URL` e **SQLite local** no mesmo `DatabaseManager`, com testes unitários continuando rápidos em SQLite.
- Reduzir round-trips de banco (operações transacionais em lote) e tempo de coleta (paralelismo controlado com `ThreadPoolExecutor`) para caber confortavelmente na AWS Lambda com baixo consumo de GB-s.
- Manter o pacote da AWS Lambda enxuto (sem `streamlit` nem `pytest`) e deployável de forma reproduzível via AWS SAM (`template.yaml`).
- Garantir que `app.py` permaneça responsivo contra o banco remoto via cache Streamlit (`@st.cache_resource` e `@st.cache_data`).
- Corrigir os bugs detectados no scan (`GupyCollector` `workplace_type` e `atualizar_descricoes_pendentes(..., limite=...)`).

**Non-Goals:**
- Substituir o Streamlit por front-end web hospedado ou expor API HTTP pública no API Gateway.
- Provisionar Amazon RDS, EC2, NAT Gateway, S3 persistente ou chamadas pagas de LLM na AWS.
- Enviar alertas por e-mail/SNS/Telegram/Discord após a execução do cron.

## Decisions

### 1. Persistência Dual (`psycopg` v3 + `sqlite3` fallback) em `src/database.py`
- **Decisão:** Adotar `psycopg[binary]` (psycopg 3) para PostgreSQL quando `DATABASE_URL` (ou parâmetro `database_url`) estiver presente, mantendo `sqlite3` quando ausente. Encapsular diferenças de sintaxe SQL dentro de `DatabaseManager` (placeholder `%s` vs `?`, `SERIAL`/`BIGSERIAL` vs `AUTOINCREMENT`, introspecção via `information_schema.columns` vs `PRAGMA table_info`, e `INSERT ... ON CONFLICT (hash_uid) DO UPDATE` no PostgreSQL).
- **Alternativas consideradas:**
  - *SQLAlchemy ORM:* adiciona peso e abstração desnecessária para uma única tabela (`vagas`) com SQL direto já testado.
  - *Turso (`libsql-client`):* não pratica PostgreSQL e apresentou maior atrito de driver no passado; Neon já é utilizado pelo usuário e fala PostgreSQL padrão.
  - *DynamoDB:* exigiria reescrever todas as consultas e filtros SQL para NoSQL.
- **Controle de `_init_db()`:** Em conexões remotas, executar inicialização de esquema apenas uma vez por processo/instância de pool (ou sob flag), evitando dezenas de queries DDL repetidas a cada rerun do Streamlit ou a cada lote.

### 2. Operações em Lote e Pré-checagem de Deduplicação
- **Decisão:** Introduzir `salvar_vagas_lote(vagas)`, `salvar_analises_lote(pareceres, perfil_hash)` e `atualizar_status_lote(updates)` no `DatabaseManager`, executando tudo em **1 transação**.
  - Na coleta diária, consultar previamente `{hash_uid: status}` apenas dos `hash_uid` coletados (ou usar `ON CONFLICT (hash_uid) DO UPDATE ... WHERE vagas.status NOT IN ('CANDIDATADO', 'VISTA', 'FAVORITA', 'DESCARTADA')`), evitando `SELECT` por item.
- **Benefício:** Reduz ~600 round-trips TLS sequenciais para ~1–2 queries por pipeline no Neon.

### 3. Execução Diária na AWS (`lambda_handler.py` + `template.yaml`)
- **Decisão:** Criar um módulo dedicado `src/lambda_handler.py` (com função `handler(event, context)`) que:
  1. Valida presença obrigatória de `DATABASE_URL` (falha rápido se ausente, nunca grava em `/tmp` como banco principal).
  2. Executa em paralelo (ou sequência rápida com pools internos) o pipeline de **Empregos** e o pipeline de **Freelance**, sem gravar `relatorios/*.md` no disco efêmero.
  3. Desabilita por padrão `Adzuna` e `Google Jobs` no cron diário (controlável por env vars `ENABLE_ADZUNA=false`, `ENABLE_GOOGLE_JOBS=false`, `ENABLE_JOOBLE=true/false`), protegendo cotas gratuitas.
  4. Executa `descartar_vagas_encerradas_no_banco()` em lote ao final.
- **Infraestrutura como Código (AWS SAM):** `template.yaml` definindo:
  - `AWS::Serverless::Function` (Python 3.12, `Timeout: 300`, `MemorySize: 512`) usando `requirements-lambda.txt` enxuto (`httpx`, `pydantic`, `pyyaml`, `psycopg[binary]`).
  - `AWS::Scheduler::Schedule` diário (`cron(0 11 * * ? *)` UTC = 08:00 BRT).
  - Variáveis/segredos resolvidos via **SSM Parameter Store** (`Parameters` / `resolve:ssm` ou `ssm-secure` no deploy, sem hardcode no repositório).
  - `AWS::Logs::LogGroup` com `RetentionInDays: 14` para manter CloudWatch Logs sempre dentro da cota gratuita de 5 GB.

### 4. Paralelização Segura dos Coletores e Enriquecimento
- **Decisão:** Usar `ThreadPoolExecutor` com limites conservadores (`max_workers=4` entre coletores / `max_workers=3` por repositório/termo quando seguro) com criação de `httpx.Client` thread-safe ou clientes dedicados por worker.
  - Motivo de usar `ThreadPoolExecutor` em vez de migrar todo o projeto para `asyncio`: todos os coletores, testes e `description_enrichment.py` já são síncronos e usam `ThreadPoolExecutor` com sucesso; preserva compatibilidade 100% com `app.py` e mocks de testes existentes.
- **Unificação de conversão `VagaRaw -> Vaga`:** Extrair helper compartilhado para normalização de URL, geração de `hash_uid`, limpeza de descrição e parsing salarial entre `SearchService`, `FreelanceSearchService` e `FilterEngine`.

### 5. Cache no `app.py` para Banco Remoto
- **Decisão:** Envolver a instanciação do `DatabaseManager` em `@st.cache_resource` (garantindo `_init_db()` uma única vez por sessão do servidor Streamlit) e encapsular `carregar_vagas_por_tipo()` em `@st.cache_data(ttl=60)`, chamando `.clear()` explicitamente nos botões de ação (`Favoritar`, `Descartar`, `Restaurar`, `Atualizar Dados`, `Buscar Vagas Agora` e `Buscar Projetos Freelance`).

### 6. Correções de Bugs Identificados
- **`GupyCollector.coletar`:** Renomear a variável local do item (`item_workplace = (item.get("workplaceType") or "").lower()`) para nunca sobrescrever o parâmetro `workplace_type` recebido na assinatura.
- **`atualizar_descricoes_pendentes`:** Adicionar parâmetro opcional `limite: Optional[int] = None` (limitando `para_http` / `pendentes[:limite]` após ordenar ou antes de consultar HTTP) para alinhar com `AIMatchingService.extrair_lote(..., enriquecer=True)`.

## Risks / Trade-offs

- **Cold start do compute do Neon (~0.5–2s quando ocioso) →** Mitigação: `connect_timeout=10`, transações em lote na Lambda e `@st.cache_data` no `app.py` para não sentir latência entre cliques.
- **Rate limit (HTTP 429) ao paralelizar coletores (Gupy / GitHub API / 99Freelas) →** Mitigação: manter `max_workers` baixo (3–4), usar `GITHUB_TOKEN` opcional no SSM quando disponível e preservar `try/except` isolado por fonte/termo.
- **Expiração do AWS Free Plan após 6 meses (ou US$ 200 de créditos) →** Mitigação: o banco principal já nasce no **Neon** (gratuito contínuo) e o código do pipeline permanece agnóstico à nuvem (`main.py` / `lambda_handler.py`), permitindo mover apenas o cron diário para outro agendador gratuito (ex.: GitHub Actions) em minutos se não quiser renovar/migrar a conta AWS.
- **Thread-safety do `httpx.Client` em paralelo →** Mitigação: usar clientes separados por fonte/worker quando paralelizando requisições dentro de um coletor, ou instanciar cada coletor com seu próprio `httpx.Client`.

## Migration Plan

1. Implementar suporte dual SQLite/PostgreSQL + métodos em lote no `DatabaseManager` e validar com suíte `pytest` existente (SQLite em memória/tmp) + testes simulando dialeto PostgreSQL.
2. Criar e rodar `scripts/migrate_sqlite_to_postgres.py` apontando para `vagas.db` e a `DATABASE_URL` do Neon; validar contagem de linhas (`1340`), status manuais e pareceres IA migrados.
3. Validar `app.py` localmente conectado ao Neon (com `DATABASE_URL` no `.env`) e testar `analisar-vagas` (`ai_matching_service resumo`).
4. Empacotar e implantar via `sam build && sam deploy` na conta AWS Free Plan, configurando `DATABASE_URL` e chaves opcionais no SSM Parameter Store e testando invocação manual da Lambda antes de aguardar o disparo diário do EventBridge Scheduler.
5. **Rollback:** remover `DATABASE_URL` do `.env` local faz `app.py`, `main.py` e `ai_matching_service` voltarem instantaneamente ao `vagas.db` local sem perda de dados.
