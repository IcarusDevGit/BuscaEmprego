# Spec Delta: job-persistence

## MODIFIED Requirements

### Requirement: Gestão de status da vaga
O sistema SHALL/DEVE controlar o ciclo de vida da vaga através de status estruturados (incluindo NOVA, VISTA, CANDIDATADO, FAVORITA e DESCARTADA), protegendo status manipulados pelo usuário contra sobreescrita por rotinas automáticas de coleta.

#### Scenario: Vaga nova registrada com status inicial
- **WHEN** uma nova vaga passa pelos filtros e é salva pela primeira vez
- **THEN** o sistema define o status da vaga como NOVA

#### Scenario: Preservação de status de favorito ou descarte em novas coletas
- **WHEN** uma vaga já possui status FAVORITA ou DESCARTADA e o coletor automático encontra a mesma vaga novamente
- **THEN** o sistema mantém o status atribuído pelo usuário sem sobrescrever para NOVA
