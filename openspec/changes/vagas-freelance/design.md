# Design: vagas-freelance

## Context

As fontes tradicionais existentes (`Gupy`, `Adzuna`, `Jooble`, `Google Jobs`, `GitHub Brasil`, `Remotive`) alimentam o mural de empregos com regras pensadas para vínculos mensais (piso salarial de R$ 1.500 e expiração de 60 dias). Para motivações e escopo, veja `proposal.md`.

## Goals / Non-Goals

**Goals:**
- Reutilizar a infraestrutura existente (`BaseCollector`, `DatabaseManager`, higienização de descrição/URL, `copy_to_clipboard`, `format_batch_jobs`) adicionando um discriminador `tipo_oportunidade` (`"EMPREGO"` | `"FREELANCE"`).
- Implementar 4 coletores freelance modulares que funcionem sem chaves pagas nem browser headless (`99Freelas`, `Freelancer.com`, `Reddit`, `Himalayas`).
- Permitir buscas rápidas por termos/stacks em PT e EN sob demanda via aba dedicada no Streamlit e via CLI.

**Non-Goals:**
- Suporte a `Workana`, `Upwork`, `Fiverr` ou `GetNinjas` nesta versão (bloqueios anti-bot, aprovação restritiva de OAuth ou modelo invertido de *gigs*).
- Envio automático de propostas/lances nas plataformas a partir do app.
- Conversão automática de câmbio em tempo real (USD/GBP → BRL); exibe-se o valor e a moeda originais retornados pela fonte.

## Decisions

### 1. Tabela única `vagas` com coluna `tipo_oportunidade`
- **Decisão:** Adicionar `tipo_oportunidade: str = "EMPREGO"` em `VagaRaw` e `Vaga` (`src/models.py`), incluir `tipo_oportunidade TEXT DEFAULT 'EMPREGO'` no `DDL_VAGAS` + migração `ALTER TABLE` idempotente em `DatabaseManager._init_db()`, e parâmetro `tipo_oportunidade: Optional[str] = None` em `DatabaseManager.listar_vagas(...)`.
- **Alternativa considerada:** Criar tabela separada `vagas_freelance`. **Rationale:** Uma tabela única com coluna indexada reutiliza integralmente deduplicação por `hash_uid`, proteção de `FAVORITA`/`DESCARTADA`, `atualizar_status` e `atualizar_descricao` sem duplicar código de persistência.

### 2. Estratégias técnicas por coletor freelance
- **99Freelas (`src/collectors/freelas99.py`):**
  - `GET https://www.99freelas.com.br/projects` com `params={"q": termo}`.
  - Parsing das tags `<li class="result-item" data-id="..." data-nome="...">`, link `/project/...`, categoria/nível em `<p class="item-text information">`, timestamp em `<b class="datetime" cp-datetime="<ms>">` convertido de milissegundos UTC para ISO-8601 e descrição higienizada.
- **Freelancer.com (`src/collectors/freelancer.py`):**
  - `GET https://www.freelancer.com/api/projects/0.1/projects/active/` com `params={"query": termo, "limit": ..., "full_description": "true"}` (funciona sem token OAuth; se `FREELANCER_OAUTH_TOKEN` estiver no `.env`, envia header `Authorization: Bearer ...` opcionalmente).
  - Formata `salario_bruto_texto` preservando moeda e modalidade (ex.: `"USD 250 - 750 (Fixo)"` ou `"GBP 18 - 36/h"`). `salario_min`/`salario_max` são populados sem passar pelo piso CLT de R$ 1.500.
- **Reddit (`src/collectors/reddit_freelance.py`):**
  - `GET https://www.reddit.com/r/{sub}/new.rss?limit=...` (subreddits padrão `["forhire", "freelance_forhire", "brdev"]`) com `User-Agent: BuscaEmprego-Freelance/1.0` (evita bloqueio aplicado a UAs genéricos de navegador).
  - Parsing XML Atom (`xml.etree.ElementTree`, stdlib), aceitando apenas títulos que indiquem contratação (`[hiring]` / `hiring`) e filtrando pelos termos buscados no título ou conteúdo HTML limpo.
- **Himalayas (`src/collectors/himalayas.py`):**
  - `GET https://himalayas.app/jobs/api` filtrando `employmentType` em `{"Contractor", "Part Time"}` (ou menção explícita a freelance/contract) e validando `locationRestrictions` (aceita lista vazia/`Worldwide`/`Brazil`/`LatAm`/`South America`/`Anywhere`; rejeita restrições exclusivas como `United States`, `Europe only`, `UK` etc.).

### 3. Regras de triagem e interface na aba `🛠️ Vagas Freelance`
- **`FreelanceSearchService` (`src/services/freelance_service.py`):**
  - Usa `max_dias_publicacao: int = 14` por padrão (projetos freelance envelhecem rápido).
  - Não aplica piso salarial mensal de R$ 1.500 nem restrição municipal do RJ de `FilterEngine`.
  - Mantém flag opcional no `main.py` (`--freelance` + `--termos`) reutilizando o mesmo serviço.
- **Interface (`app.py`):**
  - Aba `📂 Explorar Vagas` passa a consultar `db.listar_vagas(tipo_oportunidade="EMPREGO")`.
  - Nova aba `🛠️ Vagas Freelance` contém: painel recolhível/superior de **Busca Sob Demanda Freelance** (input de termos PT/EN + checkboxes das 4 fontes) e listagem com filtros locais (texto, fonte, status `Ativas`/`⭐ Favoritas`/`🗑️ Descartadas`), barra de cópia em lote e cards com dropdown de descrição e ações idênticas às de empregos.

## Risks / Trade-offs

- **[Mudança no HTML do 99Freelas]** → Por ser HTML SSR sem API oficial, seletores CSS podem mudar no futuro. Mitigação: isolar o parser no módulo `freelas99.py` com tratamento defensivo (`try/except` e retorno parcial) e testes com fixture HTML real capturada.
- **[Rate-limit no RSS do Reddit]** → Subreddits são consultados uma única vez por chamada de `coletar` (1 request por subreddit, filtrando todos os termos em memória), reduzindo chamadas HTTP e evitando `429`.

## Migration Plan

`DatabaseManager._init_db()` executa `PRAGMA table_info(vagas)` e adiciona `tipo_oportunidade TEXT DEFAULT 'EMPREGO'` automaticamente em bancos existentes sem afetar os 1.145 registros atuais.
