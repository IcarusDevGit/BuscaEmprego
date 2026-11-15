# Spec Delta: job-persistence

## Purpose

Gerencia o armazenamento persistente híbrido das vagas no Turso/SQLite, garantindo deduplicação determinística e histórico de status das candidaturas.

## ADDED Requirements

### Requirement: Deduplicação determinística de vagas
O sistema SHALL/DEVE gerar um hash único para cada vaga combinando nome normalizado da empresa, título e identificador externo da fonte.

#### Scenario: Vaga duplicada é ignorada
- **WHEN** o sistema tenta salvar uma vaga cujo hash único já existe no banco de dados
- **THEN** a persistência ignora a inserção sem atualizar o status original ou duplicar o registro

### Requirement: Esquema de dados híbrido
O sistema SHALL/DEVE armazenar dados principais em colunas relacionais e dados extras variáveis no formato JSON em coluna dedicada.

#### Scenario: Gravação de atributos extras em JSON
- **WHEN** uma vaga é salva com atributos adicionais específicos do portal de origem
- **THEN** os atributos são serializados em JSON e preservados na coluna de atributos extras

### Requirement: Gestão de status da vaga
O sistema SHALL/DEVE controlar o ciclo de vida da vaga através de status estruturados (NOVA, VISTA, CANDIDATADO, DESCARTADA).

#### Scenario: Vaga nova registrada com status inicial
- **WHEN** uma nova vaga passa pelos filtros e é salva pela primeira vez
- **THEN** o sistema define o status da vaga como NOVA
