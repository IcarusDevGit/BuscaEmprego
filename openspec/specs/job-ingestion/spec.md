# job-ingestion Specification

## Purpose

Permite coletar e normalizar dados de vagas de emprego a partir de portais externos com APIs públicas ou dados estruturados (Gupy, GitHub Brasil, Remotive e Adzuna).

## Requirements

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

### Requirement: Coleta de vagas do GitHub Brasil
O sistema SHALL/DEVE consultar as APIs de repositórios de vagas de tecnologia abertos do GitHub Brasil (ex: backend-br/vagas, frontendbr/vagas) para extrair vagas ativas.

#### Scenario: Coleta bem-sucedida de vagas do GitHub
- **WHEN** o coletor do GitHub Brasil é acionado com termos de busca
- **THEN** o sistema retorna vagas abertas correspondentes com links diretos para as issues

### Requirement: Coleta de vagas da Remotive
O sistema SHALL/DEVE consultar a API pública da Remotive para coletar oportunidades de tecnologia com modalidade remota.

#### Scenario: Coleta bem-sucedida da Remotive
- **WHEN** o coletor da Remotive é acionado com parâmetros de busca
- **THEN** o sistema retorna vagas remotas de tecnologia contendo cargo, empresa e link

### Requirement: Coleta de vagas da Adzuna
O sistema SHALL/DEVE consultar a API oficial da Adzuna utilizando credenciais configuradas diretamente ou carregadas de arquivo `.env` local, com suporte a parâmetros de busca e restrição geográfica por localização (`where`).

#### Scenario: Coleta bem-sucedida da Adzuna
- **WHEN** o coletor da Adzuna é acionado com parâmetros de busca e credenciais disponíveis via ambiente ou arquivo `.env`
- **THEN** o sistema retorna uma lista de vagas com dados de remuneração, título, empresa e link original

#### Scenario: Coleta da Adzuna com restrição geográfica
- **WHEN** o coletor da Adzuna for acionado com um parâmetro de localização (ex: "Rio de Janeiro")
- **THEN** o sistema envia o parâmetro `where` na consulta para restringir os resultados à localidade informada

#### Scenario: Coleta da Adzuna sem credenciais
- **WHEN** nenhuma credencial for localizada no ambiente ou no arquivo `.env`
- **THEN** o sistema registra aviso em log e pula a coleta da Adzuna sem interromper o restante do pipeline

### Requirement: Normalização de dados e URLs
O sistema SHALL/DEVE normalizar os dados coletados de cada fonte em uma estrutura uniforme e remover parâmetros de rastreamento (UTMs) das URLs.

#### Scenario: Remoção de UTMs da URL da vaga
- **WHEN** uma vaga contém link com parâmetros de query como `utm_source` ou `utm_campaign`
- **THEN** o sistema limpa os parâmetros de rastreamento mantendo apenas o endereço canônico da vaga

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

