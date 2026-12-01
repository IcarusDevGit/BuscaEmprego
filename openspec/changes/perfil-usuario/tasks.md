# Tasks: perfil-usuario

## 1. Modelo, Template Versionado e Privacidade

- [x] 1.1 Atualizar `.gitignore` para ignorar `config/perfil.yaml` (preservando `config/perfil.example.yaml`) e criar `config/perfil.example.yaml` contemplando os 6 blocos estruturados (elegibilidade/formação, experiência/portfólio, competências técnicas e gerais, idiomas por habilidade, logística/preferências Emprego vs. Freelance e régua de tolerância IA). Verificar executando `git check-ignore -v config/perfil.yaml` e confirmando que `config/perfil.example.yaml` não está ignorado.
- [x] 1.2 Implementar `src/profile.py` com modelos Pydantic (`UserProfile` e submodelos), `load_profile`, `save_profile` e `compute_profile_hash` determinístico, com fallback seguro para `config/perfil.example.yaml` quando `config/perfil.yaml` não existir, acompanhado de testes unitários em `tests/test_profile.py` cobrindo validação, fallback de template, round-trip YAML e alteração/estabilidade de hash. Verificar executando `.\.venv\Scripts\pytest tests/test_profile.py -v`.

## 2. Aba de Gestão de Perfil no Streamlit (`👤 Meu Perfil`)

- [x] 2.1 Adicionar funções auxiliares de conversão e estado para formulário do perfil em `app.py` (ou `src/profile_ui.py` importado por `app.py`) e incluir a aba `👤 Meu Perfil` em `app.py` com campos organizados para todos os 6 blocos, exibição de status (`salvo` vs `usando template`) e do `perfil_hash` atual, além de botão de salvamento persistindo diretamente em `config/perfil.yaml`. Verificar adicionando testes dos helpers de UI/conversão em `tests/test_profile_ui.py` e executando `.\.venv\Scripts\pytest tests/test_profile_ui.py -v`.
- [x] 2.2 Validar o funcionamento integrado com a aplicação completa executando `.\.venv\Scripts\pytest -v` e `.\.venv\Scripts\python -c "import app; print('OK')"`, garantindo que nenhuma aba existente seja afetada caso `config/perfil.yaml` ainda não exista ou contenha erro de validação.
