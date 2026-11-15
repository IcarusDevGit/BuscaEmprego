# Tasks: novas-fontes-vagas

## 1. Coletor Jooble Brasil

- [x] 1.1 Implementar `src/collectors/jooble.py` com a classe `JoobleCollector`, suportando autenticação por chave via `.env` (`JOOBLE_API_KEY`), busca com `keywords` e `location`, paginação e normalização de resultados em `VagaRaw`.
- [x] 1.2 Criar testes unitários em `tests/test_collector_jooble.py` cobrindo requisição simulada, extração de dados (salário, empresa, local), limpeza de links e comportamento seguro quando a chave de API não for informada.

## 2. Expansão de Repositórios do GitHub Brasil e Aprimoramentos na Gupy

- [x] 2.1 Atualizar `src/collectors/github.py` para incluir os repositórios comunitários `datascience-br/vagas`, `react-brasil/vagas`, `php-brasil/vagas`, `dotnet-brasil/vagas` e `qa-brasil/vagas`, mantendo a lista configurável.
- [x] 2.2 Atualizar `tests/test_collector_github.py` para validar a iteração sobre os múltiplos repositórios e a normalização uniforme dos resultados.
- [x] 2.3 Atualizar `src/collectors/gupy.py` adicionando suporte a parâmetros opcionais de localidade (`state`, `city`) e modalidade (`jobType`) para consultas sob demanda.

## 3. Coletor Google Jobs e Integração do Pipeline

- [x] 3.1 Implementar `src/collectors/google_jobs.py` com a classe `GoogleJobsCollector`, permitindo consultar vagas agregadas do Google Jobs via chave de integração (`SERPAPI_API_KEY`) e mapeando os resultados para `VagaRaw`.
- [x] 3.2 Criar testes unitários em `tests/test_collector_google_jobs.py` validando a estrutura de resposta e a desativação limpa quando a chave não estiver presente.
- [x] 3.3 Atualizar `main.py` e `.env.example` com as novas variáveis e coletores, e executar a suíte completa de testes com `pytest`.
