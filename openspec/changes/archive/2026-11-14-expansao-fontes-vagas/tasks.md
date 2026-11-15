# Tasks: expansao-fontes-vagas

## 1. Configuração de Filtros e Termos de Perfil

- [x] 1.1 Atualizar `config/filtros.yaml` com termos refinados de telemarketing/SAC (`operador de telemarketing`, `telemarketing`, `operador de atendimento`, `atendente de sac`, `atendimento ao cliente`), termos de entrada em TI/dados (`estágio ti`, `estagio ti`, `estágio dados`, `estagio dados`, `estágio banco de dados`, `analista de dados`) e descarte de alimentação em `eliminatorios_titulo` (`restaurante`, `lanchonete`, `cozinha`, `garçom`, `garcom`, `chapeiro`), verificando via teste de carregamento.

## 2. Carregamento de .env e Coletor Adzuna

- [x] 2.1 Implementar utilitário `load_env()` em `src/utils.py` para carregar pares chave-valor de arquivo `.env` para `os.environ` caso existam, verificando comportamento via teste unitário em `tests/test_utils.py`.
- [x] 2.2 Atualizar `src/collectors/adzuna.py` para suportar parâmetro de restrição geográfica `where` (ex: "Rio de Janeiro") na consulta da API e carregar automaticamente credenciais locais, verificando com testes em `tests/test_collector_adzuna.py`.

## 3. Escala do Coletor Gupy e Pipeline

- [x] 3.1 Atualizar `src/collectors/gupy.py` para permitir lotes de até 50 vagas por requisição e iteração em múltiplos termos configurados, verificando paginação com testes em `tests/test_collector_gupy.py`.
- [x] 3.2 Atualizar `main.py` para invocar `load_env()`, orquestrar termos de TI e Telemarketing com o novo limite de 50 vagas e direcionar parâmetros geográficos para os coletores, verificando a execução ponta a ponta com `python main.py --dry-run`.

## 4. Testes e Validação Integrada

- [x] 4.1 Atualizar e executar a suíte completa de testes (`pytest`) cobrindo descarte de fast-food/lanchonete, identificação de telemarketing como Prioridade 2 e coleta Adzuna/Gupy, garantindo 100% de aprovação.
