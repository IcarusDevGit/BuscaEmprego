# Tasks: descricao-vagas-interface

## 1. Higienização e Modelo de Dados

- [x] 1.1 Implementar `clean_job_description(raw_html: Optional[str]) -> Optional[str]` em `src/utils.py` removendo tags HTML, decodificando entidades e preservando quebras de linha e listas; verificar com testes unitários em `tests/test_utils.py`.
- [x] 1.2 Adicionar o campo `descricao: Optional[str] = None` ao modelo `Vaga` em `src/models.py` e propagar a descrição limpa em `FilterEngine.processar_vaga` (`src/filter_engine.py`) e `SearchService._converter_raw_para_vaga` (`src/services/search_service.py`); verificar via `pytest tests/test_models.py tests/test_filter_engine.py tests/test_search_service.py`.

## 2. Persistência e Migração Retrocompatível

- [x] 2.1 Atualizar `DDL_VAGAS`, `_init_db()`, `salvar_vaga()` e `listar_vagas()` em `src/database.py` para persistir `descricao`, migrar bancos SQLite antigos via `ALTER TABLE` idempotente e preencher descrição ausente em recoletas sem sobrescrever `status` ou `motivo_descarte` de vagas triadas.
- [x] 2.2 Adicionar testes unitários em `tests/test_database_description.py` cobrindo persistência, migração de schema legado sem a coluna `descricao` e atualização segura em vagas `FAVORITA`/`DESCARTADA`; verificar com `pytest tests/test_database_description.py`.

## 3. Dropdown na Interface Streamlit

- [x] 3.1 Adicionar componente `st.expander("📄 Ver descrição / requisitos", expanded=False)` apenas quando `vaga.descricao` estiver disponível em `app.py`, exibindo `"ℹ️ Requisitos indisponíveis"` diretamente no card (sem dropdown) quando ausente.
- [x] 3.2 Validar importação de `app.py` e executar a suíte completa de testes com `.\.venv\Scripts\pytest` garantindo que todos os testes passem.
