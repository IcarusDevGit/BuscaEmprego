# Spec Delta: freelance-ingestion

## Purpose

Permite coletar, normalizar e filtrar projetos e contratos freelance sob demanda (e opcionalmente via CLI) a partir de fontes abertas em português e inglês (`99Freelas`, `Freelancer.com`, `Reddit` e `Himalayas`).

## ADDED Requirements

### Requirement: Coleta de projetos do 99Freelas
O sistema SHALL/DEVE consultar a listagem pública do 99Freelas por termo de busca em HTML, extraindo título, identificador do projeto, link direto, descrição resumida, data de publicação e atributos extras.

#### Scenario: Coleta bem-sucedida de projetos no 99Freelas
- **WHEN** o usuário dispara uma busca freelance com o termo `"python"` e a fonte 99Freelas habilitada
- **THEN** o sistema consulta a listagem de projetos do 99Freelas, converte os itens em oportunidades `FREELANCE` válidas e remove parâmetros de rastreamento dos links

### Requirement: Coleta de projetos públicos do Freelancer.com
O sistema SHALL/DEVE consultar a API pública de projetos ativos do Freelancer.com aceitando termos em português e inglês, preservando faixa de orçamento, código de moeda e tipo de contratação (`fixed` ou `hourly`).

#### Scenario: Normalização de orçamento e moeda no Freelancer.com
- **WHEN** a API do Freelancer.com retorna um projeto ativo com `budget` mínimo/máximo e moeda (`USD`, `GBP`, `BRL` etc.)
- **THEN** o sistema registra o valor formatado com moeda e tipo (fixo/hora) sem aplicar descarte pelo piso salarial mensal CLT de R$ 1.500

### Requirement: Coleta filtrada de pedidos no Reddit
O sistema SHALL/DEVE consultar feeds RSS públicos de comunidades freelance do Reddit (ex.: `r/forhire`, `r/freelance_forhire`, `r/brdev`) utilizando `User-Agent` dedicado, mantendo apenas postagens de contratação (`[Hiring]`) compatíveis com os termos buscados.

#### Scenario: Descarte de auto-promoções `[For Hire]`
- **WHEN** o feed RSS do Reddit retorna publicações `[For Hire]` junto com publicações `[Hiring]`
- **THEN** o sistema ignora integralmente as postagens `[For Hire]` e coleta apenas os anúncios `[Hiring]` que correspondam aos termos solicitados

### Requirement: Coleta de contratos freelance/remotos do Himalayas
O sistema SHALL/DEVE consultar a API pública do Himalayas filtrando oportunidades de contrato/temporárias (`Contractor` e `Part Time`) cuja restrição geográfica seja compatível com trabalho remoto a partir do Brasil (ex.: global/`Worldwide`, `Brazil`, `LatAm` ou sem restrição de país exclusivo).

#### Scenario: Exclusão de vagas full-time ou restritas a outros países
- **WHEN** a API do Himalayas retorna uma mistura de vagas `Full Time`, vagas restritas exclusivamente a residentes nos EUA e vagas `Contractor` globais
- **THEN** o sistema descarta as vagas `Full Time` e as restritas geograficamente, mantendo apenas os contratos compatíveis

### Requirement: Janela curta e execução via serviço sob demanda e CLI
O sistema SHALL/DEVE aplicar janela de expiração reduzida (padrão de 14 dias) para oportunidades freelance durante a coleta/orquestração e permitir execução tanto sob demanda quanto por linha de comando.

#### Scenario: Execução via CLI com flag freelance
- **WHEN** o usuário executa o ponto de entrada CLI informando a opção de modo freelance e termos de busca em português ou inglês
- **THEN** o sistema aciona os coletores freelance habilitados, salva novas oportunidades como `FREELANCE` e exibe o resumo de coleta e deduplicação
