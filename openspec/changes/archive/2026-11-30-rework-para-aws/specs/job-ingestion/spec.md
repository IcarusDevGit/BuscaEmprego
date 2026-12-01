# Spec Delta

## MODIFIED Requirements

### Requirement: Coleta de vagas da Gupy
O sistema SHALL/DEVE consultar a API pública da Gupy para coletar vagas disponíveis conforme termos de busca configurados, suportando lotes de até 50 vagas por página, paginação iterativa e preservação consistente do filtro de modalidade informado em todas as páginas da consulta.

#### Scenario: Coleta bem-sucedida de vagas da Gupy com paginação
- **WHEN** o coletor da Gupy é acionado com um termo de busca e limite configurado (até 50 vagas por página)
- **THEN** o sistema percorre as páginas de resultados mantendo os parâmetros de filtro originais em todas as páginas e retorna lista de registros brutos de vagas

#### Scenario: Preservação do filtro de modalidade entre páginas
- **WHEN** a página 1 da Gupy retorna itens com modalidades variadas e o coletor avança para a página 2
- **THEN** os parâmetros enviados na requisição da página 2 preservam exatamente a modalidade solicitada pelo chamador, sem serem sobrescritos pelos itens da página anterior

#### Scenario: Falha de conexão ou erro HTTP na Gupy
- **WHEN** a requisição à API da Gupy falhar por timeout ou status HTTP de erro
- **THEN** o sistema registra o erro em log e retorna lista vazia sem interromper os demais coletores

## ADDED Requirements

### Requirement: Coleta concorrente entre fontes e consultas independentes
O sistema SHALL/DEVE executar consultas a fontes independentes e blocos de busca compatíveis de forma concorrente com limite controlado de paralelismo, preservando isolamento de falhas por fonte e deduplicação determinística antes da persistência.

#### Scenario: Execução paralela reduz tempo total mantendo isolamento de falhas
- **WHEN** múltiplas fontes de coleta são acionadas em uma mesma execução e uma delas lança exceção ou sofre timeout
- **THEN** as demais fontes concluem em paralelo normalmente e o sistema retorna os resultados consolidados e deduplicados das fontes saudáveis

### Requirement: Enriquecimento limitado de descrições pendentes
O sistema SHALL/DEVE aceitar limite máximo explícito de vagas processadas ao executar o enriquecimento retroativo de descrições pendentes, garantindo compatibilidade com chamadas em lote incrementais.

#### Scenario: Chamada de enriquecimento com limite explícito
- **WHEN** o serviço de enriquecimento é acionado informando um limite máximo de vagas
- **THEN** o sistema processa no máximo essa quantidade de vagas pendentes sem erro de assinatura e atualiza apenas as descrições obtidas
