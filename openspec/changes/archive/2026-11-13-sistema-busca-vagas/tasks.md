# Tasks: sistema-busca-vagas

## 1. Setup e Estrutura Inicial

- [x] 1.1 Criar estrutura de diretórios do projeto (`src/`, `src/collectors/`, `config/`, `relatorios/`, `tests/`) e verificar a existência das pastas.
- [x] 1.2 Definir `requirements.txt` com as dependências do projeto (`httpx`, `pydantic`, `pyyaml`, `libsql-client`) e verificar instalação no ambiente virtual Python.
- [x] 1.3 Criar arquivo base de configuração `config/filtros.yaml` com a estrutura de piso salarial, localizações, eliminatórios de título/descrição e grupos de interesse, verificando o carregamento correto via parser YAML.

## 2. Modelagem de Dados e Persistência Híbrida

- [x] 2.1 Criar modelos Pydantic (`VagaRaw` e `Vaga`) em `src/models.py` para validação dos dados de entrada e persistência, verificando com testes unitários em `tests/test_models.py`.
- [x] 2.2 Implementar utilitário de geração de `hash_uid` determinístico com sanitização de query parameters/UTMs em `src/utils.py`, verificando com testes unitários cobrindo URLs limpas e sujas em `tests/test_utils.py`.
- [x] 2.3 Implementar módulo `src/database.py` com criação da tabela híbrida `vagas` e operações de inserção idempotente (`INSERT OR IGNORE`) compatível com SQLite local e Turso, verificando com testes em `tests/test_database.py`.

## 3. Coletores de Vagas (Ingestion)

- [x] 3.1 Implementar classe base abstrata `BaseCollector` em `src/collectors/base.py` padronizando interface de coleta e retorno de listas de `VagaRaw`, verificando sua instanciação e contrato de tipos.
- [x] 3.2 Implementar coletor da API pública da Gupy em `src/collectors/gupy.py` com paginação básica e tratamento de erros de rede, verificando resposta com mock em `tests/test_collector_gupy.py`.
- [x] 3.3 Implementar coletor da API Adzuna em `src/collectors/adzuna.py` com extração de salário e localização, verificando resposta com mock em `tests/test_collector_adzuna.py`.
- [x] 3.4 Implementar paginação profunda configurável na Gupy para permitir varredura multi-página de até 100+ vagas por termo.
- [x] 3.5 Implementar coletor Remotive em `src/collectors/remotive.py` para extração de vagas remotas de tecnologia, verificando com testes em `tests/test_collector_remotive.py`.
- [x] 3.6 Implementar coletor GitHub Brasil em `src/collectors/github_jobs.py` para repositórios abertos de vagas nacionais, verificando com testes em `tests/test_collector_github.py`.

## 4. Motor de Filtros e Classificação

- [x] 4.1 Implementar extrator e normalizador de valores de salário em `src/salary_parser.py` (tratando R$ 0,00 como `None` e identificando valores numéricos válidos), verificando com testes em `tests/test_salary_parser.py`.
- [x] 4.2 Implementar motor de filtragem em `src/filter_engine.py` com validação em duas etapas: eliminatório rígido de título e eliminatório contextual na descrição, verificando com cenários de teste em `tests/test_filter_engine.py`.
- [x] 4.3 Implementar lógica de validação de piso salarial e atribuição de prioridade (Prioridade 1 para Banco de Dados/TI e Prioridade 2 para Geral) em `src/filter_engine.py`, verificando categorização correta nos testes.

## 5. Geração de Relatórios e Orquestração

- [x] 5.1 Implementar gerador de relatórios Markdown em `src/report_generator.py` formatando vagas com status `NOVA` agrupadas por seção de prioridade em `relatorios/vagas_YYYY-MM-DD.md`, verificando saída gerada em teste unitário.
- [x] 5.2 Implementar ponto de entrada CLI `main.py` integrando coleta, filtragem, persistência no Turso/SQLite e geração de relatório, verificando execução por linha de comando (`python main.py --help` e execução em modo dry-run/teste).

## 6. Verificação de Integração Ponta a Ponta

- [x] 6.1 Executar suíte de testes completa com `pytest` e verificar aprovação de todos os testes unitários e de integração.
- [x] 6.2 Realizar execução de teste ponta a ponta simulando coleta real/mockada e verificar gravação no banco SQLite e criação do arquivo Markdown diário formatado.

