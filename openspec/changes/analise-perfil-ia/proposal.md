# Proposal: analise-perfil-ia

## Why

Com o perfil estruturado do candidato já disponível via `perfil-usuario` (`config/perfil.yaml` e `perfil_hash`), o sistema ainda carece de uma camada de avaliação semântica capaz de cruzar os requisitos reais das vagas (`EMPREGO` e `FREELANCE`) com formação, experiência, nível de domínio técnico, idiomas e restrições do usuário. Integrar uma **skill do agente** apoiada por helpers em lotes e persistência no SQLite permite recomendar e ranquear oportunidades compatíveis sem custo adicional de API externa de LLM e sem reprocessar vagas já avaliadas.

## What Changes

- **Persistência de Pareceres IA no SQLite (`src/models.py`, `src/database.py`):**
  - Extensão de `Vaga` e do esquema `vagas` com campos relacionais/JSON para armazenar compatibilidade (`ALTA`, `MEDIA`, `BAIXA`), score (`0–100`), resumo, pontos fortes, gaps identificados, `ia_perfil_hash` e data da análise, além de migração idempotente e método dedicado para gravar pareceres sem alterar o `status` manual (`NOVA`, `FAVORITA`, `DESCARTADA`).
- **Serviço e CLI Auxiliar em Lotes (`src/services/ai_matching_service.py` + script/CLI):**
  - Seleção incremental de lotes enxutos de vagas ativas com descrição (`EMPREGO`, `FREELANCE` ou ambos) ainda não analisadas para o `perfil_hash` atual, com suporte opcional a enriquecimento prévio de descrições pendentes e exportação/gravação estruturada de vereditos e relatórios Markdown em `relatorios/`.
- **Skill do Agente (`.agents/skills/analisar-vagas/SKILL.md`):**
  - Instruções operacionais padronizando como o agente lê `config/perfil.yaml`, requisita lotes ao helper Python (sem estourar a janela de contexto), aplica critérios distintos para `EMPREGO` vs. `FREELANCE`, persiste os pareceres no `vagas.db` e entrega o ranking comentado ao usuário.
- **Visualização e Filtro na Interface Streamlit (`app.py`):**
  - Exibição de selo de compatibilidade (`🟢 Alta`, `🟡 Média`, `🔴 Baixa` + score) e detalhes do parecer (resumo, pontos fortes e gaps, com alerta quando avaliado sob `perfil_hash` anterior) nos cards das abas **`📂 Explorar Vagas`** e **`🛠️ Vagas Freelance`**, acompanhados de filtro por compatibilidade IA em ambas as abas.

## Capabilities

### New Capabilities
- `ai-job-matching`: Orquestração em lotes, critérios de aderência (`EMPREGO` e `FREELANCE`), relatório e skill do agente (`.agents/skills/analisar-vagas/`) para avaliar oportunidades contra o perfil ativo sem reanálise redundante.
- `ai-matching-ui`: Exibição do parecer de compatibilidade IA nos cards e filtragem por nível de compatibilidade nas abas de empregos e freelance do Streamlit.

### Modified Capabilities
- `job-persistence`: Adiciona armazenamento incremental, migração idempotente e consulta de pareceres de compatibilidade por IA associados a cada vaga e ao `perfil_hash` utilizado.

## Impact

- **Modelos e Banco (`src/models.py`, `src/database.py`):** Novos campos opcionais de parecer IA em `Vaga`, colunas e índice no SQLite com migração automática em `_init_db()`, método `salvar_analise_ia(...)` e suporte em `listar_vagas(...)`.
- **Serviço / CLI (`src/services/ai_matching_service.py`, `scripts/analisar_vagas_helper.py` ou `main.py`):** Extração de lotes pendentes, gravação em lote de pareceres JSON e geração de relatório de curadoria.
- **Skill (`.agents/skills/analisar-vagas/SKILL.md`):** Fluxo completo de análise assistida pelo agente no chat.
- **Interface (`app.py`):** Filtros e cards em `📂 Explorar Vagas` e `🛠️ Vagas Freelance` exibindo badges, justificativas e alerta de perfil desatualizado.
- **Testes (`tests/`):** Testes unitários de migração e gravação de pareceres IA no banco, seleção incremental por `perfil_hash`, isolamento `EMPREGO`/`FREELANCE`, preservação de status manuais e helpers de filtro/renderização UI.
