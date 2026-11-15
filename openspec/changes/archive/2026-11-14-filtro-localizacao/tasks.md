# Tasks: filtro-localizacao

## 1. Configuração de Regras de Localização

- [x] 1.1 Atualizar `config/filtros.yaml` com as novas seções `ti_computacao` (termos internacionais bloqueados) e `geral` (estado RJ e municípios permitidos), verificando o carregamento correto via teste no ambiente Python.

## 2. Implementação do Filtro de Localização no Motor

- [x] 2.1 Implementar método de validação geográfica em `src/filter_engine.py` com regra de bloqueio de exterior para vagas de TI e restrição metropolitana do Rio de Janeiro para vagas gerais, verificando contrato e tipos.
- [x] 2.2 Integrar a validação de localização no método `avaliar()` de `src/filter_engine.py` após a etapa de classificação de categoria, definindo status `DESCARTADA` e motivo explicativo correspondente quando reprovada.

## 3. Testes e Validação Integrada

- [x] 3.1 Adicionar testes unitários cobrindo vagas de TI no Brasil, TI internacionais (EUA/Uruguai), vagas gerais no Rio de Janeiro e vagas gerais fora do RJ (São Paulo/Curitiba) em `tests/test_filter_engine.py`, verificando aprovação com `pytest`.
- [x] 3.2 Executar validação com a suíte completa de testes (`pytest`) e teste ponta a ponta com `python main.py --dry-run`, verificando a triagem correta no terminal.
