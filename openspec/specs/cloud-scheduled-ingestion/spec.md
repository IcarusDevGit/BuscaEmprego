# cloud-scheduled-ingestion Specification

## Purpose

Orquestra a execução diária automatizada e de custo zero em infraestrutura serverless na nuvem (AWS Free Plan), coletando oportunidades de Emprego e Freelance com proteção de cotas de APIs externas e persistência direta no banco remoto.

## Requirements

### Requirement: Execução diária agendada de Empregos e Freelance
O sistema SHALL/DEVE executar automaticamente, por agendamento diário em runtime serverless efêmero, tanto o pipeline de vagas de `EMPREGO` quanto o pipeline de oportunidades `FREELANCE`, persistindo os resultados no banco remoto sem depender de sistema de arquivos local persistente nem disparar notificações externas.

#### Scenario: Execução diária completa com sucesso
- **WHEN** o agendador diário aciona o handler serverless na nuvem
- **THEN** o sistema coleta, filtra e persiste vagas de `EMPREGO` e projetos `FREELANCE` no banco remoto e retorna resumo estruturado da execução nos logs

#### Scenario: Falha parcial de uma fonte durante execução agendada
- **WHEN** uma das fontes externas falha ou excede o timeout durante a execução agendada
- **THEN** o sistema registra o erro em log, conclui a coleta das demais fontes e persiste as vagas válidas obtidas sem abortar toda a execução

### Requirement: Proteção automática de cotas em execução agendada
O sistema SHALL/DEVE restringir o agendamento diário automático às fontes sem cota mensal/teste restritiva (Gupy, GitHub Brasil, Remotive, 99Freelas, Freelancer.com, Reddit e Himalayas, além de Jooble quando habilitada por flag), mantendo fontes de cota estrita (Adzuna e Google Jobs) desativadas por padrão no cron diário.

#### Scenario: Fontes de cota estrita permanecem desativadas por padrão
- **WHEN** o pipeline agendado é disparado com a configuração padrão diária
- **THEN** o sistema não consome chamadas das fontes Adzuna nem Google Jobs, salvo se explicitamente habilitadas via variável de configuração

### Requirement: Descarte automático em lote de vagas expiradas
O sistema SHALL/DEVE identificar e descartar em lote, ao término da coleta diária, as vagas ainda em status `NOVA` que estejam encerradas ou fora da janela máxima de publicação configurada, preservando vagas com status manual (`FAVORITA`, `VISTA`, `CANDIDATADO`).

#### Scenario: Vaga nova expirada é descartada sem afetar favoritas
- **WHEN** existem no banco remoto uma vaga `NOVA` expirada e uma vaga `FAVORITA` expirada
- **THEN** o sistema marca apenas a vaga `NOVA` como `DESCARTADA` e preserva a vaga `FAVORITA` intacta

### Requirement: Empacotamento enxuto e configuração por ambiente
O sistema SHALL/DEVE manter o artefato de execução serverless desacoplado de dependências exclusivas da interface web local ou de testes automatizados, lendo todas as credenciais e a string de conexão exclusivamente de variáveis de ambiente / parâmetros seguros.

#### Scenario: Falta de string de conexão remota no ambiente agendado
- **WHEN** o handler serverless é invocado sem string de conexão de banco remoto configurada
- **THEN** o sistema falha explicitamente com erro claro de configuração em vez de gravar silenciosamente em disco efêmero local
