# job-filtering Specification

## Purpose

Fornece um motor configurável de avaliação, triagem e pontuação de vagas com base em critérios eliminatórios, faixas salariais e interesses de carreira.

## Requirements

### Requirement: Filtro eliminatório de título
O sistema SHALL/DEVE descartar imediatamente qualquer vaga cujo título contenha termos eliminatórios configurados (como Sênior, Especialista, Lead, ou termos de setores operacionais alimentícios e restaurantes não desejados).

#### Scenario: Vaga descartada por título eliminatório
- **WHEN** uma vaga possui título contendo "Desenvolvedor Python Sênior" e o termo "sênior" está na lista eliminatória
- **THEN** o sistema marca a vaga como descartada com o motivo explicativo correspondente

#### Scenario: Vaga de restaurante ou lanchonete descartada
- **WHEN** uma vaga de atendimento possui título como "Atendente de Restaurante" ou "Atendente de Lanchonete" e o termo "restaurante" ou "lanchonete" constar nos eliminatórios
- **THEN** o sistema marca a vaga como descartada com o motivo explicativo correspondente

### Requirement: Filtro eliminatório de descrição contextual
O sistema SHALL/DEVE avaliar a descrição da vaga buscando expressões eliminatórias compostas, evitando falsos positivos causados por palavras isoladas.

#### Scenario: Vaga aceita com palavra eliminatória em contexto não impeditivo
- **WHEN** a descrição contém "você terá mentoria de desenvolvedores seniores" mas a vaga é júnior
- **THEN** o sistema não descarta a vaga pelo filtro contextual de descrição

### Requirement: Validação de piso salarial
O sistema SHALL/DEVE validar o salário da vaga contra o piso mínimo configurado quando o valor for explicitamente informado e maior que zero.

#### Scenario: Vaga com salário abaixo do piso
- **WHEN** a vaga informa salário explícito de R$ 1.200,00 e o piso configurado é de R$ 1.500,00
- **THEN** o sistema descarta a vaga por remuneração abaixo do mínimo

#### Scenario: Vaga com salário a combinar ou zero
- **WHEN** a vaga informa salário como "A combinar" ou valor zero (0.00)
- **THEN** o sistema trata o valor como não informado e não descarta a vaga pelo critério de piso salarial

### Requirement: Classificação por prioridade
O sistema SHALL/DEVE classificar vagas aprovadas em grupos de prioridade (Prioridade 1 para Banco de Dados/TI e Prioridade 2 para Geral / Telemarketing e Atendimento).

#### Scenario: Classificação de vaga de banco de dados
- **WHEN** a vaga aprovada atende aos termos do grupo de interesse "Banco de Dados/TI" (incluindo estágios em dados e TI)
- **THEN** o sistema atribui prioridade 1 à vaga

#### Scenario: Classificação de vaga de telemarketing e atendimento
- **WHEN** a vaga aprovada atende aos termos de operador de telemarketing, operador de atendimento ou SAC e cumpre o piso salarial
- **THEN** o sistema atribui prioridade 2 à vaga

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


