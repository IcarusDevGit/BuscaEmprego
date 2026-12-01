# Tasks

## 1. Persistência Dual (PostgreSQL/Neon + SQLite) e Operações em Lote

- [x] 1.1 Atualizar `requirements.txt` e `.env.example` removendo `libsql-client`, adicionando `psycopg[binary]` e documentando `DATABASE_URL` para Neon (PostgreSQL); verificar que `pip check` e a importação de `psycopg` funcionam no ambiente `.venv`.
- [x] 1.2 Refatorar `src/database.py` (`DatabaseManager`) para suportar PostgreSQL via `DATABASE_URL` e fallback SQLite local, com inicialização idempotente controlada por processo e testes unitários cobrindo seleção de dialeto, criação de esquema/índices e compatibilidade de queries (`pytest tests/test_database.py`).
- [x] 1.3 Implementar métodos transacionais em lote em `src/database.py` (`salvar_vagas_lote`, `salvar_analises_lote`, `atualizar_status_lote`) preservando status manuais (`CANDIDATADO`, `VISTA`, `FAVORITA`, `DESCARTADA`) e verificar via testes unitários que lotes mistos inserem inéditas e preservam registros manuais em uma única transação (`pytest tests/test_database.py`).
- [x] 1.4 Criar o script idempotente `scripts/migrate_sqlite_to_postgres.py` para migrar vagas, status e pareceres IA de `vagas.db` para `DATABASE_URL` e verificar por teste automatizado com SQLite de origem e camada PostgreSQL simulada/destino que uma reexecução não duplica registros (`pytest tests/test_migration.py`).

## 2. Correções de Bugs e Otimização de Coletores e Serviços

- [x] 2.1 Corrigir o sombreamento da variável `workplace_type` em `src/collectors/gupy.py` renomeando o atributo extraído de cada item, e verificar com teste de regressão paginado que a página 2 preserva o filtro de modalidade original (`pytest tests/test_gupy_collector.py`).
- [x] 2.2 Adicionar o parâmetro `limite: Optional[int] = None` a `atualizar_descricoes_pendentes` em `src/services/description_enrichment.py` e atualizar `descartar_vagas_encerradas_no_banco` para usar `atualizar_status_lote`; verificar que `AIMatchingService.extrair_lote(..., enriquecer=True, enriquecer_limite=...)` executa sem `TypeError` em teste unitário (`pytest tests/test_description_enrichment.py tests/test_ai_matching.py`).
- [x] 2.3 Unificar a conversão normalizada `VagaRaw -> Vaga` entre `SearchService`, `FreelanceSearchService` e `FilterEngine`, paralelizar coletores/fontes com `ThreadPoolExecutor` (com isolamento de exceções e clientes thread-safe) e passar a persistir via `salvar_vagas_lote` e `salvar_analises_lote`; verificar com testes unitários que falhas isoladas de uma fonte não interrompem o lote e que o resultado deduplicado permanece idêntico (`pytest tests/test_services.py tests/test_search_pipeline.py`).

## 3. Pipeline Diário Serverless na AWS (Free Plan)

- [x] 3.1 Criar `src/lambda_handler.py` orquestrando em execução única os fluxos de Empregos (sem `Adzuna` e `Google Jobs` por padrão, configuráveis por env vars) e Freelance, exigindo `DATABASE_URL` configurada, rodando descarte em lote de vagas expiradas ao final e sem gravar arquivos obrigatórios em disco; verificar com testes unitários simulando ausência de `DATABASE_URL`, falha parcial de fonte e flags de cota (`pytest tests/test_lambda_handler.py`).
- [x] 3.2 Criar `requirements-lambda.txt` enxuto (excluindo `streamlit` e `pytest`) e `template.yaml` (AWS SAM) definindo a Lambda Python 3.12, `AWS::Scheduler::Schedule` diário, leitura de segredos via SSM Parameter Store e `LogGroup` com retenção curta (14 dias), e validar o template com `sam validate` (ou validação YAML/estrutura quando SAM CLI não estiver instalado) e documentar o passo a passo de deploy no Free Plan em `README.md` (verificando os comandos documentados).

## 4. Otimização de Cache no `app.py` e Integração Final

- [x] 4.1 Aplicar `@st.cache_resource` na inicialização do `DatabaseManager` e `@st.cache_data(ttl=60)` no carregamento de vagas em `app.py`, limpando o cache explicitamente nos botões de `Atualizar Dados`, `Favoritar`, `Descartar`, `Restaurar` e buscas sob demanda; verificar por teste unitário/integração de helpers do `app.py` que ações de escrita invalidam leituras subsequentes.
- [x] 4.2 Executar a suíte completa `pytest` após todas as alterações e validar execução CLI local (`python main.py --dry-run` e `python -m src.services.ai_matching_service resumo`) garantindo funcionamento tanto em modo SQLite fallback quanto com `DATABASE_URL` apontando para o Neon.
