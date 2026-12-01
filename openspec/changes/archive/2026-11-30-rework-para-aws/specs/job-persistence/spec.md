# Spec Delta

## ADDED Requirements

### Requirement: Persistência dual em PostgreSQL remoto e SQLite local
O sistema SHALL/DEVE suportar persistência em banco PostgreSQL remoto quando uma string de conexão remota (`DATABASE_URL`) estiver configurada e manter SQLite local como fallback automático quando ausente, aplicando migração idempotente de esquema em ambos os motores.

#### Scenario: Inicialização com banco PostgreSQL remoto configurado
- **WHEN** o gerenciador de persistência é inicializado com uma URL PostgreSQL válida no ambiente
- **THEN** o sistema conecta ao banco remoto, garante que a tabela e índices necessários existam e executa todas as leituras e gravações nesse banco

#### Scenario: Inicialização sem banco remoto configurado
- **WHEN** nenhuma URL remota está configurada no ambiente
- **THEN** o sistema utiliza o arquivo SQLite local configurado sem exigir rede ou credenciais externas

### Requirement: Operações transacionais em lote
O sistema SHALL/DEVE disponibilizar operações em lote para persistência de vagas coletadas, gravação de pareceres de compatibilidade IA e atualização de status, executando cada lote em uma única transação e preservando status manuais (`CANDIDATADO`, `VISTA`, `FAVORITA`, `DESCARTADA`) durante atualizações de coleta.

#### Scenario: Salvamento em lote de vagas novas e existentes
- **WHEN** um lote contendo vagas inéditas, uma vaga já existente com status `NOVA` e uma vaga já existente com status `FAVORITA` é persistido
- **THEN** o sistema insere as inéditas, atualiza metadados permitidos da vaga `NOVA` e preserva intacto o status `FAVORITA` em uma única transação

#### Scenario: Gravação em lote de pareceres IA
- **WHEN** um lote de pareceres validados é persistido para o `perfil_hash` ativo
- **THEN** o sistema atualiza os campos de análise IA dos registros correspondentes em uma única transação e informa a contagem de salvos e eventuais identificadores não encontrados

### Requirement: Migração idempotente de histórico local para banco remoto
O sistema SHALL/DEVE prover rotina idempotente de migração capaz de copiar registros de um arquivo SQLite local para o banco PostgreSQL remoto preservando identificadores únicos, status manuais, atributos extras e pareceres de compatibilidade IA.

#### Scenario: Reexecução segura da migração
- **WHEN** a rotina de migração é executada duas vezes consecutivas sobre a mesma base SQLite local
- **THEN** nenhum registro é duplicado no banco remoto e os status manuais e pareceres já gravados permanecem preservados
