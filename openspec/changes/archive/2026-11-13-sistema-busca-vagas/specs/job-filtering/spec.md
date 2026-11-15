# Spec Delta: job-filtering

## Purpose

Fornece um motor configurável de avaliação, triagem e pontuação de vagas com base em critérios eliminatórios, faixas salariais e interesses de carreira.

## ADDED Requirements

### Requirement: Filtro eliminatório de título
O sistema SHALL/DEVE descartar imediatamente qualquer vaga cujo título contenha termos eliminatórios configurados (como Sênior, Especialista, Lead).

#### Scenario: Vaga descartada por título eliminatório
- **WHEN** uma vaga possui título contendo "Desenvolvedor Python Sênior" e o termo "sênior" está na lista eliminatória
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
O sistema SHALL/DEVE classificar vagas aprovadas em grupos de prioridade (Prioridade 1 para Banco de Dados/TI e Prioridade 2 para Geral).

#### Scenario: Classificação de vaga de banco de dados
- **WHEN** a vaga aprovada atende aos termos do grupo de interesse "Banco de Dados/TI"
- **THEN** o sistema atribui prioridade 1 à vaga
