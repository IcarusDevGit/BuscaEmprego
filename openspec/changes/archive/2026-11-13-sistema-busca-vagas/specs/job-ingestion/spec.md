# Spec Delta: job-ingestion

## Purpose

Permite coletar e normalizar dados de vagas de emprego a partir de portais externos com APIs públicas ou dados estruturados (Gupy, GitHub Brasil, Remotive e Adzuna).

## ADDED Requirements

### Requirement: Coleta de vagas da Gupy
O sistema SHALL/DEVE consultar a API pública da Gupy para coletar vagas disponíveis conforme termos de busca configurados, respeitando limites e paginação múltipla.

#### Scenario: Coleta bem-sucedida de vagas da Gupy com paginação
- **WHEN** o coletor da Gupy é acionado com um termo de busca e limite configurado
- **THEN** o sistema percorre as páginas de resultados e retorna lista de registros brutos de vagas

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
O sistema SHALL/DEVE consultar a API oficial da Adzuna para coletar vagas no Brasil, com parâmetros de pesquisa e paginação.

#### Scenario: Coleta bem-sucedida da Adzuna
- **WHEN** o coletor da Adzuna é acionado com parâmetros de busca
- **THEN** o sistema retorna uma lista de vagas com dados de remuneração, título, empresa e link original

### Requirement: Normalização de dados e URLs
O sistema SHALL/DEVE normalizar os dados coletados de cada fonte em uma estrutura uniforme e remover parâmetros de rastreamento (UTMs) das URLs.

#### Scenario: Remoção de UTMs da URL da vaga
- **WHEN** uma vaga contém link com parâmetros de query como `utm_source` ou `utm_campaign`
- **THEN** o sistema limpa os parâmetros de rastreamento mantendo apenas o endereço canônico da vaga
