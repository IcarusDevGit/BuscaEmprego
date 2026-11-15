# Tasks: acoes-vagas-interface

## 1. Persistência e Proteção de Status

- [x] 1.1 Atualizar `DatabaseManager.salvar_vaga` em `src/database.py` para proteger vagas com status `FAVORITA` e `DESCARTADA` contra sobrescrita ou reativação por novas coletas.
- [x] 1.2 Criar testes unitários em `tests/test_database_actions.py` validando que vagas marcadas como `FAVORITA` e `DESCARTADA` preservam seu status e motivo de descarte quando novas coletas tentam reinseri-las.

## 2. Controles de Ação na Interface Streamlit

- [x] 2.1 Implementar botões de ação por vaga em `app.py`: alternar favorito (`⭐`), descartar vaga (`🗑️`), acessar site oficial da vaga (`↗️`) e copiar link com confirmação visual (`📋`).
- [x] 2.2 Adicionar seletor de visualização por status no sidebar de `app.py` (`Ativas`, `⭐ Favoritas`, `🗑️ Descartadas`) com botão de restauração na visão de descartadas.
- [x] 2.3 Executar a suíte de testes com `pytest` e verificar a execução e persistência das ações na interface Streamlit.
