# Proposal: vagas-freelance

## Why

O sistema atual atende bem vagas tradicionais (CLT, Estágio e PJ fixo), mas não coleta projetos pontuais e contratos freelance, além de aplicar regras inadequadas para freelas (como piso salarial mensal de R$ 1.500 e janela de 60 dias). Integrar fontes abertas de freelance em português e inglês — **99Freelas**, **Freelancer.com**, **Reddit** (`[Hiring]`) e **Himalayas** (`Contractor`/`Part Time`) — em uma aba própria no Streamlit permite prospectar trabalhos por projeto ou por hora sem misturar com o mural de empregos.

## What Changes

- **Coletores Freelance (4 fontes abertas sem chaves pagas):**
  - `NinetyNineFreelasCollector` (`src/collectors/freelas99.py`): consulta projetos ativos no 99Freelas via HTML SSR (`99freelas.com.br/projects`), extraindo título, descrição, categoria, nível, timestamp (`cp-datetime`) e URL.
  - `FreelancerCollector` (`src/collectors/freelancer.py`): consulta a API JSON pública de projetos ativos do Freelancer.com (`freelancer.com/api/projects/0.1/projects/active/`), normalizando orçamento (`minimum`–`maximum`), moeda (`USD`, `GBP`, `BRL`, etc.) e tipo (`fixed`/`hourly`).
  - `RedditFreelanceCollector` (`src/collectors/reddit_freelance.py`): consome feeds RSS públicos (`r/forhire`, `r/freelance_forhire`, `r/brdev`) com `User-Agent` dedicado, mantendo apenas postagens de contratação (`[Hiring]`) e descartando auto-promoções (`[For Hire]`).
  - `HimalayasCollector` (`src/collectors/himalayas.py`): consome a API JSON pública (`himalayas.app/jobs/api`) filtrando contratos `Contractor` / `Part Time` compatíveis geograficamente (`Worldwide`, `Brazil`, `LatAm` ou sem restrição incompatível).
- **Separação por `tipo_oportunidade` no Modelo e Banco (`EMPREGO` vs `FREELANCE`):**
  - Inclusão do campo `tipo_oportunidade: str = "EMPREGO"` em `VagaRaw` e `Vaga`, coluna `tipo_oportunidade TEXT DEFAULT 'EMPREGO'` no SQLite com migração idempotente `ALTER TABLE`, e filtro opcional `tipo_oportunidade` em `DatabaseManager.listar_vagas`.
- **Orquestração Sob Demanda + Opção via CLI:**
  - Serviço `FreelanceSearchService` (`src/services/freelance_service.py`) para busca rápida por termo/stack em PT/EN sem exigir piso mensal mínimo de R$ 1.500 e com expiração curta padrão (14 dias), além de suporte opcional via CLI (`python main.py --freelance --termos "..."`).
- **Aba Dedicada no Streamlit (`🛠️ Vagas Freelance`):**
  - Nova aba em `app.py` com buscador sob demanda para as 4 fontes freelance e listagem própria de projetos freelance (exibindo orçamento/moeda, descrição em dropdown e ações de favoritar, descartar, abrir link, copiar e cópia em lote), mantendo a aba `📂 Explorar Vagas` exclusiva para `EMPREGO`.

## Capabilities

### New Capabilities
- `freelance-ingestion`: Coleta, filtra (idade curta, `[Hiring]` no Reddit, restrição geográfica no Himalayas) e normaliza oportunidades freelance de 99Freelas, Freelancer.com, Reddit e Himalayas em PT e EN.
- `freelance-ui`: Fornece aba dedicada na interface Streamlit para disparar buscas freelance sob demanda e gerenciar projetos freelance separadamente dos empregos tradicionais.

### Modified Capabilities
- `job-persistence`: Adiciona o atributo relacional `tipo_oportunidade` (`EMPREGO` | `FREELANCE`) ao esquema híbrido com migração automática retrocompatível e filtragem por tipo na consulta.

## Impact

- **Modelos e Banco (`src/models.py`, `src/database.py`):** Novo campo `tipo_oportunidade`, DDL e migração automática em `_init_db`, além de parâmetro `tipo_oportunidade` em `listar_vagas`.
- **Novos Coletores (`src/collectors/`):** `freelas99.py`, `freelancer.py`, `reddit_freelance.py`, `himalayas.py`.
- **Serviço e CLI (`src/services/freelance_service.py`, `main.py`):** Orquestrador sob demanda para freelas e flags CLI (`--freelance`, `--termos`).
- **Interface (`app.py`):** Adição da aba `🛠️ Vagas Freelance` e filtragem das abas existentes para `tipo_oportunidade="EMPREGO"`.
- **Testes:** Suíte unitária mockada para cada novo coletor, serviço freelance, persistência de `tipo_oportunidade` e separação das abas.
