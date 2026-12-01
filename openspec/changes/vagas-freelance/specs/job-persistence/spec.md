# Spec Delta: job-persistence

## ADDED Requirements

### Requirement: Diferenciação persistente por tipo de oportunidade
O sistema SHALL/DEVE persistir o tipo de oportunidade (`EMPREGO` ou `FREELANCE`) em coluna relacional dedicada da tabela de vagas, realizando migração idempotente de bancos existentes e permitindo consultas filtradas por tipo.

#### Scenario: Migração automática preservando vagas existentes como EMPREGO
- **WHEN** o sistema inicializa sobre um banco SQLite criado anteriormente sem a coluna `tipo_oportunidade`
- **THEN** a coluna `tipo_oportunidade` é adicionada com valor padrão `EMPREGO`, preservando todas as vagas já armazenadas e permitindo consulta isolada por `EMPREGO` ou `FREELANCE`
