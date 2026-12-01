# Spec Delta: job-persistence

## ADDED Requirements

### Requirement: Armazenamento incremental de pareceres de compatibilidade por IA
O sistema SHALL/DEVE persistir o parecer de compatibilidade gerado pela análise por perfil (nível `ALTA`, `MEDIA` ou `BAIXA`, score `0` a `100`, resumo, pontos fortes, gaps, `ia_perfil_hash` e timestamp da análise) associado a cada vaga, realizando migração idempotente de bancos existentes.

#### Scenario: Migração automática de banco existente para suportar pareceres IA
- **WHEN** o sistema inicializa sobre um banco SQLite criado anteriormente sem as colunas de análise por IA
- **THEN** as colunas de análise IA são adicionadas com valor nulo por padrão, preservando integralmente todas as vagas e pareceres futuros

### Requirement: Preservação de status manuais ao gravar parecer IA
O sistema SHALL/DEVE atualizar apenas os metadados de compatibilidade por IA ao registrar ou atualizar uma análise, preservando o status atual de triagem da vaga (`NOVA`, `FAVORITA`, `CANDIDATADO`, `DESCARTADA`) e sua descrição original.

#### Scenario: Gravação de parecer IA em vaga já favoritada ou nova
- **WHEN** um parecer de compatibilidade é gravado para uma vaga marcada como `FAVORITA` ou `NOVA`
- **THEN** a vaga passa a exibir o novo nível, score e justificativas vinculados ao `ia_perfil_hash` informado, sem alterar seu status de triagem
