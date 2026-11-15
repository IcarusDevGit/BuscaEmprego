# Spec Delta: job-filtering

## ADDED Requirements

### Requirement: Filtro de localização para vagas de Computação e TI
O sistema SHALL/DEVE aceitar vagas da área de Computação/TI de qualquer estado ou município do Brasil, assim como vagas 100% remotas no país, descartando vagas explicitamente sediadas no exterior.

#### Scenario: Vaga de TI nacional ou remota aceita
- **WHEN** uma vaga de Computação/TI estiver sediada em qualquer estado brasileiro ou for remota no Brasil
- **THEN** o sistema aprova a vaga pelo critério de localização

#### Scenario: Vaga de TI internacional descartada
- **WHEN** uma vaga de Computação/TI for sediada fora do Brasil (ex: Uruguai, Estados Unidos ou Europa)
- **THEN** o sistema descarta a vaga com motivo explicativo de oportunidade internacional fora do escopo

### Requirement: Filtro de localização para vagas gerais
O sistema SHALL/DEVE restringir vagas gerais (Prioridade 2) exclusivamente à cidade do Rio de Janeiro e sua região metropolitana configurada, descartando vagas de outras cidades ou estados.

#### Scenario: Vaga geral no Rio de Janeiro aceita
- **WHEN** uma vaga da categoria geral estiver localizada na cidade do Rio de Janeiro ou municípios metropolitanos permitidos
- **THEN** o sistema aprova a vaga pelo critério de localização regional

#### Scenario: Vaga geral fora do Rio de Janeiro descartada
- **WHEN** uma vaga da categoria geral estiver localizada em outro estado ou município fora da região do Rio de Janeiro
- **THEN** o sistema descarta a vaga com motivo explicativo de localização fora da região metropolitana do Rio de Janeiro
