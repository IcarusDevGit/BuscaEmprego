# Tasks: interface-streamlit-vagas

## 1. Dependências e Taxonomia de Cargos

- [x] 1.1 Adicionar `streamlit>=1.32.0` ao arquivo `requirements.txt` e verificar a instalação no ambiente virtual (`pip install -r requirements.txt`).
- [x] 1.2 Criar o arquivo de configuração `config/categorias.yaml` com as 13 macro-áreas e suas respectivas subcategorias e termos de busca.
- [x] 1.3 Criar testes unitários em `tests/test_taxonomy.py` para validar a integridade estrutural, campos obrigatórios e carregamento correto do YAML de taxonomia.

## 2. Serviço de Busca Sob Demanda

- [x] 2.1 Implementar `src/services/search_service.py` contendo a classe `SearchService` para disparar buscas sob demanda nos coletores (Gupy por padrão e Adzuna condicional), persistindo novos registros em `JobDatabase`.
- [x] 2.2 Criar testes unitários em `tests/test_search_service.py` cobrindo o fluxo de busca sob demanda, deduplicação no banco e o comportamento do flag de proteção da cota da Adzuna.

## 3. Aplicação Streamlit (Interface do Usuário)

- [x] 3.1 Implementar em `app.py` a Aba 1 ("Explorar Vagas") com leitura do `vagas.db`, filtros laterais/superiores (Macro-Área, Cargo, Modalidade, Localização, Prioridade e busca por texto) e exibição da tabela com links clicáveis de candidatura.
- [x] 3.2 Implementar em `app.py` a Aba 2 ("Busca Sob Demanda") com formulário de consulta rápida por cargo/área, seleção de fontes com aviso explícito de cota da Adzuna, feedback visual via spinner e recarregamento dos dados.
- [x] 3.3 Executar a suíte de testes completa com `pytest` e verificar a inicialização sem erros da aplicação Streamlit.
