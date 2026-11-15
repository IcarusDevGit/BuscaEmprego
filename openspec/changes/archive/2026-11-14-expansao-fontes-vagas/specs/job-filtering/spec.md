# Spec Delta: job-filtering

## MODIFIED Requirements

### Requirement: Filtro eliminatório de título
O sistema SHALL/DEVE descartar imediatamente qualquer vaga cujo título contenha termos eliminatórios configurados (como Sênior, Especialista, Lead, ou termos de setores operacionais alimentícios e restaurantes não desejados).

#### Scenario: Vaga descartada por título eliminatório
- **WHEN** uma vaga possui título contendo "Desenvolvedor Python Sênior" e o termo "sênior" está na lista eliminatória
- **THEN** o sistema marca a vaga como descartada com o motivo explicativo correspondente

#### Scenario: Vaga de restaurante ou lanchonete descartada
- **WHEN** uma vaga de atendimento possui título como "Atendente de Restaurante" ou "Atendente de Lanchonete" e o termo "restaurante" ou "lanchonete" constar nos eliminatórios
- **THEN** o sistema marca a vaga como descartada com o motivo explicativo correspondente

### Requirement: Classificação por prioridade
O sistema SHALL/DEVE classificar vagas aprovadas em grupos de prioridade (Prioridade 1 para Banco de Dados/TI e Prioridade 2 para Geral / Telemarketing e Atendimento).

#### Scenario: Classificação de vaga de banco de dados
- **WHEN** a vaga aprovada atende aos termos do grupo de interesse "Banco de Dados/TI" (incluindo estágios em dados e TI)
- **THEN** o sistema atribui prioridade 1 à vaga

#### Scenario: Classificação de vaga de telemarketing e atendimento
- **WHEN** a vaga aprovada atende aos termos de operador de telemarketing, operador de atendimento ou SAC e cumpre o piso salarial
- **THEN** o sistema atribui prioridade 2 à vaga
