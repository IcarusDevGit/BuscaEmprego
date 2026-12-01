# Design: analise-perfil-ia

## Context

Com `perfil-usuario` implementado (`src/profile.py`, `config/perfil.example.yaml`, aba `👤 Meu Perfil` e `perfil_hash` SHA-256), já existe uma fonte estruturada e segura do perfil do candidato. Hoje `vagas.db` reúne centenas de registros `NOVA` com descrição (`EMPREGO` e `FREELANCE`), além de pendentes sem descrição que podem ser preenchidas via `src/services/description_enrichment.py`. Para motivações e escopo, veja `proposal.md`.

## Goals / Non-Goals

**Goals:**
- Permitir que o próprio agente de IA (via skill `.agents/skills/analisar-vagas/SKILL.md`) analise lotes de vagas contra `config/perfil.yaml` sem exigir chave de API externa nem gastar contexto com todo o banco de uma só vez.
- Persistir os vereditos (`ALTA` | `MEDIA` | `BAIXA`, score, resumo, pontos fortes, gaps, `ia_perfil_hash`, `ia_analisada_em`) diretamente na tabela `vagas` para suportar retomada incremental e visualização imediata no Streamlit.
- Manter separação total entre recomendação de IA e triagem manual (`NOVA` / `FAVORITA` / `DESCARTADA`).

**Non-Goals:**
- Chamar APIs externas de LLM (Gemini/OpenAI) a partir do Streamlit ou do `main.py` em background nesta mudança.
- Alterar `status` automaticamente para `FAVORITA` ou `DESCARTADA` sem pedido explícito do usuário.

## Decisions

### 1. Colunas de análise IA na tabela `vagas` (`src/models.py` + `src/database.py`)
- **Decisão:** Adicionar colunas opcionais na tabela `vagas` (`ia_compatibilidade TEXT`, `ia_score INTEGER`, `ia_resumo TEXT`, `ia_pontos_fortes TEXT`, `ia_gaps TEXT`, `ia_perfil_hash TEXT`, `ia_analisada_em TEXT`) com migração idempotente via `PRAGMA table_info(vagas)` em `DatabaseManager._init_db()`, espelhadas em `Vaga` (`ia_pontos_fortes: List[str]`, `ia_gaps: List[str]` serializados em JSON no banco).
- **Alternativa considerada:** Criar uma tabela separada `analises_ia`. **Rationale:** Manter os campos na tabela `vagas` (como foi feito para `descricao` e `tipo_oportunidade`) elimina `JOIN`s nas queries de listagem e simplifica a leitura tanto no Streamlit quanto na proteção automática de `salvar_vaga(...)` (que não sobrescreve análises existentes ao reingerir vagas).

### 2. Serviço de lotes + CLI auxiliar (`src/services/ai_matching_service.py` + `scripts/analisar_vagas_cli.py` ou subcomando em `main.py`)
- **Decisão:** Criar `src/services/ai_matching_service.py` (`AIMatchingService`) e um utilitário CLI enxuto (`python -m src.services.ai_matching_service` ou `scripts/analisar_vagas.py`) com comandos claros para o agente usar via terminal:
  - `resumo`: mostra quantas vagas ativas (`EMPREGO` / `FREELANCE`) têm descrição, quantas estão pendentes para o `perfil_hash` atual e quantas estão sem descrição.
  - `extrair-lote`: opcionalmente aciona `atualizar_descricoes_pendentes(...)` quando solicitado (`--enriquecer`) e imprime em JSON compacto um lote de até `--limite` (padrão 15) vagas (`hash_uid`, `tipo_oportunidade`, `titulo`, `empresa`, `localizacao`, `modalidade`, `salario_texto`, `fonte`, `link`, `descricao` truncada com segurança se enorme) + os dados do perfil ativo. Recusa se `config/perfil.yaml` não estiver salvo (salvo flag explícita `--usar-template`).
  - `salvar-pareceres`: lê JSON de pareceres validado por modelo Pydantic (`AnaliseVagaInput`) via arquivo temporário ou `stdin`, grava via `db.salvar_analise_ia(...)` sem alterar `status` manual e opcionalmente gera relatório Markdown em `relatorios/match_YYYY-MM-DD.md`.
- **Alternativa considerada:** O agente escrever SQL direto via `python -c`. **Rationale:** Um contrato estruturado e validado com Pydantic evita erros de SQL, protege o schema e permite cobertura completa por testes unitários.

### 3. Skill do Agente (`.agents/skills/analisar-vagas/SKILL.md`)
- **Decisão:** Criar a skill `.agents/skills/analisar-vagas/SKILL.md` detalhando:
  - Leitura do estado com `resumo` e `extrair-lote`.
  - Critérios específicos para **`EMPREGO`** (formação exigida vs `escolaridade_atual`/`status_curso`, tempo de experiência considerando `tolerancia_experiencia_extra_meses`, elegibilidade `elegivel_pcd` e `aceitar_banco_talentos`, modalidade/região/turno/6x1/CNH) vs **`FREELANCE`** (viabilidade do escopo com `domino`/`intermediario`, peso de `projetos_praticos`, `ingles_leitura`/`ingles_escrita` para plataformas internacionais, orçamento vs `ticket_minimo_freela`).
  - Escala objetiva: `ALTA` (`75–100`), `MEDIA` (`45–74`), `BAIXA` (`0–44`), obrigatoriedade de citar `pontos_fortes` e `gaps` reais sem inventar requisitos.
  - Passo explícito para gravar os resultados via `salvar-pareceres` e apresentar o top ranking ao usuário no chat (oferecendo analisar o próximo lote se ainda houver pendentes).

### 4. Integração no Streamlit (`app.py`)
- **Decisão:** Reutilizar uma função compartilhada de filtro/ordenação (`filtrar_vagas_ia` / extensão compatível de `filtrar_vagas` e `filtrar_vagas_freelance`) e renderizar nos cards de `_render_batch_and_listagem(...)` um selo de compatibilidade IA (`🟢 Alta (88)`, `🟡 Média (60)`, `🔴 Baixa (25)`), aviso `⚠️ Perfil atualizado após esta análise` quando `vaga.ia_perfil_hash != active_profile_hash`, e um bloco `st.expander("🤖 Parecer IA — Resumo e Gaps")` quando houver análise.

## Risks / Trade-offs

- **[Descrições muito longas estourando o contexto do agente]** → Mitigação: lote padrão de 15 vagas e truncamento seguro do texto enviado ao agente (ex.: 2.500–3.000 caracteres por vaga no payload do lote) preservando seções de requisitos.
- **[Reingestão futura no pipeline sobrescrevendo campos no banco]** → Mitigação: garantir em `DatabaseManager.salvar_vaga(...)` que o `UPDATE` de sincronização de vagas não toque em nenhuma coluna `ia_*`.
- **[Agente avaliar usando dados de exemplo sem querer]** → Mitigação: `extrair-lote` valida `ProfileState.salvo == True` por padrão, exigindo que o usuário tenha salvo `config/perfil.yaml` (ou passando `--usar-template` conscientemente).
