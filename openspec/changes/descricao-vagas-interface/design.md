# Design: descricao-vagas-interface

## Context

Todos os coletores ativos (`gupy`, `jooble`, `github_jobs`, `google_jobs`, `adzuna`, `remotive`) já preenchem `VagaRaw.descricao`, porém o campo é descartado antes da criação de `Vaga` e da gravação em `vagas.db`. Para contexto e motivação completa, consulte `proposal.md`.

## Goals / Non-Goals

**Goals:**
- Preservar `descricao` de `VagaRaw` até `Vaga` e `vagas.db` nos dois caminhos de entrada (`FilterEngine` e `SearchService`).
- Limpar HTML/entidades e excesso de espaços para leitura legível sem introduzir novas dependências externas.
- Garantir compatibilidade com bancos `vagas.db` existentes via migração idempotente `ALTER TABLE`.
- Exibir o texto completo limpo (Abordagem B) dentro de `st.expander` recolhido por padrão em cada card de `app.py`.

**Non-Goals:**
- Extração estruturada ou recorte automático de subseções (ex.: separar "Requisitos" de "Benefícios" por heurística ou LLM) — o usuário lê o texto integral limpo.
- Raspagem sob demanda do link externo da vaga quando a fonte não tiver fornecido descrição.
- Alterações na busca textual ou nos filtros existentes (podem permanecer sobre título/empresa ou ser evoluídos em change futura).

## Decisions

### 1. Limpeza de HTML com biblioteca padrão (`clean_job_description`)
- **Decisão:** Criar helper `clean_job_description(raw_html: Optional[str]) -> Optional[str]` em `src/utils.py` utilizando `html.unescape` + expressões regulares para:
  1. Converter quebras estruturais (`<br>`, `</p>`, `</li>`, `</h1-6>`) em quebras de linha e prefixar itens `<li>` com `- `.
  2. Remover demais tags HTML `<[^>]+>`.
  3. Normalizar múltiplos espaços e múltiplas linhas em branco (`\n{3,}` → `\n\n`).
  4. Retornar `None` se o resultado ficar vazio após `.strip()`.
- **Alternativa considerada:** Adicionar `beautifulsoup4`. **Motivo da rejeição:** Aumenta dependências para uma sanitização simples que stdlib (`html` + `re`) resolve de forma determinística e leve.

### 2. Coluna `descricao TEXT` e Migração Idempotente em `DatabaseManager`
- **Decisão:**
  - Adicionar `descricao: Optional[str] = None` em `Vaga` (`src/models.py`).
  - Incluir `descricao TEXT` em `DDL_VAGAS` e, em `_init_db()`, inspecionar `PRAGMA table_info(vagas)` executando `ALTER TABLE vagas ADD COLUMN descricao TEXT` apenas se a coluna ainda não existir.
  - Em `salvar_vaga`, quando `existing` existir e `vaga.descricao` não for vazia: atualizar `descricao` também se a coluna atual no banco estiver nula/vazia (usando `COALESCE(NULLIF(descricao, ''), ?)`), mesmo em registros `FAVORITA`/`DESCARTADA`, sem tocar em `status` ou `motivo_descarte`.
- **Alternativa considerada:** Guardar `descricao` dentro de `atributos_extras` JSON. **Motivo da rejeição:** A descrição é um campo principal presente em todas as fontes e mais simples de consultar/migrar em coluna dedicada, alinhado ao esquema híbrido de `job-persistence`.

### 3. Renderização em `app.py`
- **Decisão:** Logo abaixo da linha de metadados de cada card (e antes da linha de botões de ação), renderizar o dropdown somente quando `vaga.descricao` estiver preenchida; caso contrário, exibir aviso direto sem dropdown:
  ```python
  has_desc, desc_conteudo = format_description_state(vaga)
  if has_desc:
      with st.expander("📄 Ver descrição / requisitos", expanded=False):
          st.markdown(desc_conteudo)
  else:
      st.caption(desc_conteudo)  # "ℹ️ Requisitos indisponíveis"
  ```
- **Trade-off de textos longos:** `google_jobs.py` e `github_jobs.py` já limitam a `[:2000]` caracteres na coleta, mantendo o card rápido mesmo quando expandido. Caso algum texto contenha caracteres que acionem formatação acidental em Markdown (ex.: `$` de salário virando LaTeX no `st.markdown`), escapar `$` (`\$`) ou usar `st.text` / sanitização adequada garante renderização fiel; `st.text` ou `st.markdown` com `$` escapado preserva quebras e bullets `- `.

## Risks / Trade-offs

- **[Vagas antigas em `vagas.db` sem descrição]** → Vagas já salvas antes da mudança terão `descricao = None`. Mitigação: a mensagem discreta dentro do dropdown orienta acessar o link, e novas execuções de coleta preenchem automaticamente o campo caso a vaga reapareça.
- **[Snippets curtos em fontes específicas (ex.: Jooble)]** → Algumas APIs entregam apenas um resumo da vaga. Mitigação: exibir integralmente o que a fonte forneceu com o botão `↗️ Acessar Vaga` sempre visível logo abaixo.

## Migration Plan

Nenhuma migração manual necessária. Ao iniciar `DatabaseManager`, `_init_db()` adiciona a coluna `descricao` automaticamente ao arquivo `vagas.db` existente sem perda de dados. Rollback é seguro pois a coluna é opcional (`NULL` por padrão).
