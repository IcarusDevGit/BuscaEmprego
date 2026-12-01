# Proposal: perfil-usuario

## Why

O sistema atualmente realiza apenas filtragem sintática de vagas via [config/filtros.yaml](file:///c:/Dev/BuscaEmprego/config/filtros.yaml), mas não possui uma representação estruturada do perfil real do candidato (formação, experiência prática, níveis de domínio por stack, idiomas e restrições operacionais). Criar um perfil persistente de usuário — editável tanto em arquivo YAML quanto pela interface Streamlit — estabelece a base de referência necessária para futuras análises semânticas por IA sobre vagas de emprego e projetos freelance.

## What Changes

- **Modelo e Persistência do Perfil em YAML (`config/perfil.yaml`):**
  - Modelo Pydantic estruturado (`UserProfile`) em `src/profile_manager.py` (ou `src/models.py` + `src/profile.py`) cobrindo os 6 blocos levantados sobre os requisitos reais de `vagas.db`: elegibilidade e momento acadêmico, experiência formal e portfólio/projetos, competências por nível (TI/Dados e área geral), idiomas por habilidade, logística/preferências (Emprego vs. Freelance) e régua de tolerância para análise por IA.
  - Template versionado `config/perfil.example.yaml` com valores ilustrativos e inclusão de `config/perfil.yaml` no `.gitignore` para proteger dados pessoais no repositório GitHub.
  - Geração de `perfil_hash` determinístico (SHA-256 sobre o conteúdo normalizado do perfil) para permitir que futuras análises identifiquem automaticamente quando o perfil foi alterado.
- **Interface de Edição no Streamlit (`👤 Meu Perfil`):**
  - Nova aba dedicada `👤 Meu Perfil` em `app.py` carregando `config/perfil.yaml` (ou inicializando a partir do template se ausente), permitindo visualizar e editar todos os blocos por formulário amigável e salvar diretamente em `config/perfil.yaml`.

## Capabilities

### New Capabilities
- `user-profile`: Gerencia o esquema validado, persistência local segura em YAML (`config/perfil.yaml` ignorado no Git + `.example` versionado), cálculo determinístico de `perfil_hash` e formulário interativo na interface Streamlit (`👤 Meu Perfil`).

### Modified Capabilities
<!-- Nenhuma capacidade existente tem seus requisitos alterados; `config/filtros.yaml` permanece inalterado. -->

## Impact

- **Configuração e Privacidade:** `.gitignore`, `config/perfil.example.yaml`, `config/perfil.yaml` (gerado localmente pelo usuário/UI).
- **Código (`src/`):** Novo módulo `src/profile.py` (modelos Pydantic do perfil, carga/salvamento YAML atômico, fallback do template e cálculo de `perfil_hash`).
- **Interface (`app.py`):** Nova aba `👤 Meu Perfil` para preenchimento e atualização visual do perfil sincronizada com `config/perfil.yaml`.
- **Testes (`tests/`):** Testes unitários de validação de esquema, carga/salvamento YAML, estabilidade do `perfil_hash` e helpers de conversão da UI.
