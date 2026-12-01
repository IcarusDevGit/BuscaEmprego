# Proposal: rework-para-aws

## Why

Atualmente o pipeline de coleta do BuscaEmprego depende de execução manual local (`main.py`), grava exclusivamente em SQLite local (`vagas.db`) e executa todos os coletores e gravações de forma sequencial (1 conexão por vaga). Levar a automação diária de coleta para a **AWS (Free Plan)** com persistência remota no **Neon (PostgreSQL)** garante atualização automática das vagas de **Empregos e Freelance** sem custo e sem risco de cobrança futura, mantendo o `app.py` local e a skill `analisar-vagas` sincronizados com o mesmo banco remoto, além de corrigir gargalos de latência/concorrência e bugs identificados no código.

## What Changes

- **Persistência Dual PostgreSQL (Neon) + SQLite e Operações em Lote (`src/database.py`, `requirements.txt`):**
  - Evolução do `DatabaseManager` para operar com **PostgreSQL (Neon)** quando `DATABASE_URL` estiver configurada e manter **SQLite local** como fallback para testes e execução offline.
  - Introdução de métodos transacionais em lote (`salvar_vagas_lote`, `salvar_analises_lote`, `atualizar_status_lote`) para eliminar round-trips N+1 contra o banco remoto.
  - Remoção da dependência não utilizada `libsql-client` e adição do driver PostgreSQL (`psycopg[binary]`).
  - Script único e idempotente de migração de histórico (`vagas.db` -> Neon) preservando status manuais e pareceres IA já salvos.
- **Pipeline Diário Serverless na AWS (`lambda_handler.py` / `infra/` / `main.py`):**
  - Novo entrypoint otimizado para **AWS Lambda** acionado diariamente pelo **Amazon EventBridge Scheduler** no **AWS Free Plan** (sem depender de `streamlit` ou `pytest` no pacote de deploy, sem gravação obrigatória de arquivos locais e sem notificações externas).
  - Execução conjunta dos fluxos de **Empregos** (fontes sem cota restritiva: Gupy, GitHub Brasil, Remotive e Jooble configurável; mantendo `Adzuna` e `Google Jobs` desativadas no cron diário) e **Freelance** (99Freelas, Freelancer.com, Reddit e Himalayas), seguida de descarte em lote de vagas encerradas.
- **Paralelização de Coleta e Correção de Bugs (`src/collectors/`, `src/services/`):**
  - Paralelização controlada dos coletores e termos independentes para reduzir drasticamente o tempo de execução dentro do limite da Lambda.
  - Correção do sombreamento de `workplace_type` em `GupyCollector.coletar` (que contaminava páginas seguintes da paginação).
  - Correção da assinatura de `atualizar_descricoes_pendentes` para suportar `limite` conforme esperado por `AIMatchingService.extrair_lote`.
  - Unificação da lógica compartilhada de normalização/conversão `VagaRaw -> Vaga`.
- **Otimização de Latência no `app.py`:**
  - Cache de inicialização do banco (`@st.cache_resource`) e cache curto das listagens (`@st.cache_data`) com invalidação nas ações de escrita, evitando DDL repetida e `SELECT *` completo a cada rerun contra o Neon.

## Capabilities

### New Capabilities
- `cloud-scheduled-ingestion`: Execução diária automatizada em AWS Lambda + EventBridge Scheduler (Free Plan, custo zero), orquestrando coleta paralela de Empregos e Freelance, proteção de cotas de APIs externas, limpeza de vagas encerradas e empacotamento enxuto de deploy/IaC.

### Modified Capabilities
- `job-persistence`: Evolução da camada de persistência para suportar PostgreSQL remoto (Neon via `DATABASE_URL`) com fallback SQLite local, DDL idempotente compatível com ambos os motores, operações transacionais em lote (`salvar_vagas_lote`, `salvar_analises_lote`, `atualizar_status_lote`) e migração do histórico local.
- `job-ingestion`: Paralelização segura da coleta entre fontes e termos, pré-filtragem de `hash_uid` já processados para evitar retrabalho, correção do sombreamento de `workplace_type` na Gupy e alinhamento do parâmetro `limite` no enriquecimento de descrições.

## Impact

- **Persistência e Migração:** `src/database.py`, novo script de migração `scripts/migrate_sqlite_to_postgres.py`, `.env.example`, `requirements.txt`.
- **Coletores e Serviços:** `src/collectors/gupy.py`, `src/collectors/github_jobs.py`, `src/collectors/remotive.py`, `src/services/search_service.py`, `src/services/freelance_service.py`, `src/services/description_enrichment.py`, `src/services/ai_matching_service.py`, `src/utils.py` / `src/filter_engine.py`.
- **Execução Cloud / AWS:** novo `src/lambda_handler.py` (ou `lambda_handler.py`), `requirements-lambda.txt`, template IaC gratuito (AWS SAM `template.yaml`) para EventBridge Scheduler + Lambda + SSM Parameter Store.
- **Interface Local:** `app.py` (cache Streamlit para evitar latência contra Neon; sem mudanças de layout/fluxo).
- **Testes:** `tests/` (testes unitários de SQLite fallback, camada PostgreSQL mockada/compatível, operações em lote, paralelismo dos coletores, regressão Gupy `workplace_type` e `enriquecer_limite`, e handler Lambda).
