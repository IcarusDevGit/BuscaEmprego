# Spec Delta: job-persistence

## ADDED Requirements

### Requirement: Persistência e migração retrocompatível da descrição da vaga
O sistema SHALL/DEVE armazenar a descrição higienizada da oportunidade em coluna dedicada na tabela de vagas, migrando bancos existentes de forma idempotente e preenchendo descrições ausentes sem alterar o status de triagem do usuário.

#### Scenario: Persistência de nova vaga com descrição
- **WHEN** uma nova oportunidade coletada com descrição é persistida no banco de dados
- **THEN** o sistema armazena o texto higienizado na coluna `descricao` e o disponibiliza na leitura posterior da vaga

#### Scenario: Migração automática de banco existente
- **WHEN** o sistema inicializa sobre um arquivo SQLite criado anteriormente sem a coluna `descricao`
- **THEN** o sistema adiciona a coluna `descricao` de forma idempotente mantendo intactos todos os registros existentes

#### Scenario: Recoleta preenche descrição ausente sem perder triagem
- **WHEN** uma vaga já existente com status `FAVORITA` ou `DESCARTADA` e descrição vazia é coletada novamente com descrição preenchida
- **THEN** o sistema preserva integralmente o `status` e o `motivo_descarte` existentes, atualizando apenas o campo `descricao` caso esteja vazio
