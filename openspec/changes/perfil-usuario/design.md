# Design: perfil-usuario

## Context

Levantamento feito sobre 527 descrições reais armazenadas em `vagas.db` (`238` de TI/Dados, `146` de Outras/Geral e `143` de Freelance) mostrou que os critérios decisivos que hoje escapam do filtro sintático (`config/filtros.yaml`) são:
- Situação acadêmica (41% pedem superior completo em TI vs. 17% cursando / 12% estágio; 82% pedem ensino médio na área geral).
- Tempo de experiência formal vs. portfólio prático (78% em TI, 91% em Geral, 51% em Freelance).
- Domínio graduado por stack/ferramenta (`SQL`, `Python`, `Power BI`, `Scraping/Automação`, `Excel/Office`, `APIs`) e nível de inglês por habilidade (leitura/escrita vs. conversação).
- Restrições operacionais e de elegibilidade descobertas nas descrições (`PcD / vagas afirmativas`, `banco de talentos`, turno/escala `6x1`, CNH, telemarketing ativo vs. receptivo, deslocamento no RJ).

Para motivações e escopo desta mudança isolada, veja `proposal.md`.

## Goals / Non-Goals

**Goals:**
- Definir um modelo Pydantic único (`UserProfile`) em `src/profile.py` que represente todos os 6 blocos e seja a fonte única da verdade tanto para edição manual em `config/perfil.yaml` quanto para o formulário na aba `👤 Meu Perfil` do Streamlit.
- Garantir privacidade por padrão (`config/perfil.yaml` no `.gitignore` e `config/perfil.example.yaml` versionado).
- Gerar `perfil_hash` determinístico (SHA-256 sobre JSON canônico `sort_keys=True`) para suportar rastreamento incremental na próxima mudança (`analise-perfil-ia`).

**Non-Goals:**
- Implementar nesta mudança a skill `.agents/skills/analisar-vagas/`, colunas de análise IA no SQLite ou badges/filtros de compatibilidade nas abas de vagas (isso ficará na mudança subsequente `analise-perfil-ia`).
- Substituir as regras de filtragem de coleta de `config/filtros.yaml`.

## Decisions

### 1. Modelo Pydantic + YAML único em `src/profile.py`
- **Decisão:** Criar `src/profile.py` contendo os submodelos Pydantic (`ElegibilidadeFormacao`, `ExperienciaPortfolio`, `CompetenciasTecnicas`, `CompetenciasGerais`, `IdiomasPerfil`, `LogisticaPreferencias`, `CriteriosToleranciaIA` agregados em `UserProfile`) e funções utilitárias `load_profile(...)`, `save_profile(...)` e `compute_profile_hash(...)`.
- **Alternativa considerada:** Armazenar o perfil dentro do SQLite `vagas.db`. **Rationale:** Um arquivo YAML legível permite tanto edição rápida pelo usuário/agente no editor quanto leitura direta sem depender de banco SQLite, mantendo `config/perfil.yaml` alinhado ao padrão de `config/filtros.yaml` e `config/categorias.yaml`.

### 2. Escrita segura e fallback para template
- **Decisão:** Se `config/perfil.yaml` não existir, `load_profile` lê `config/perfil.example.yaml` (ou instancia defaults do `UserProfile`) sem gravar automaticamente no disco até o primeiro `save_profile(...)`. Ao salvar na UI ou via helper, grava em UTF-8 (`yaml.safe_dump(..., allow_unicode=True, sort_keys=False)`).
- **Alternativa considerada:** Copiar automaticamente `perfil.example.yaml` para `perfil.yaml` na inicialização. **Rationale:** Evita criar falsos perfis preenchidos com dados fictícios como se fossem reais; a UI informa claramente quando está exibindo o modelo inicial não salvo.

### 3. Hash canônico determinístico (`perfil_hash`)
- **Decisão:** `compute_profile_hash(profile)` serializa `profile.model_dump(mode="json")` com `json.dumps(..., sort_keys=True, ensure_ascii=False)` após normalizar strings/listas e calcula SHA-256 (prefixo de 16 caracteres ou 64 caracteres).
- **Rationale:** Alterações apenas na ordem de chaves ou comentários no YAML não alteram o hash, enquanto qualquer mudança semântica de campo ou competência gera um novo hash.

### 4. Aba `👤 Meu Perfil` no Streamlit (`app.py`)
- **Decisão:** Adicionar a 4ª aba `"👤 Meu Perfil"` em `app.py` delegando a renderização para uma função auxiliar dedicada (ou módulo helper de UI importável) com formulário por seções em `st.form("form_meu_perfil")`, pré-populando listas com tags/opções comuns extraídas do projeto + texto livre para projetos e observações, e exibindo o `perfil_hash` atual e o status do arquivo (`config/perfil.yaml` salvo vs. usando template).

## Risks / Trade-offs

- **[Edição manual de YAML com erro de sintaxe ou campo faltante]** → Mitigação: `load_profile` valida via Pydantic e reporta erro legível na UI sem travar as abas de vagas (`Explorar Vagas` e `Vagas Freelance` continuam funcionando normalmente).
- **[Vazamento de dados pessoais no Git]** → Mitigação: adicionar `config/perfil.yaml` ao `.gitignore` antes de qualquer uso local e manter apenas `config/perfil.example.yaml` rastreado.
