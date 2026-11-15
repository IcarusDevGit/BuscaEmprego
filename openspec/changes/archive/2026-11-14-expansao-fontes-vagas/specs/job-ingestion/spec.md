# Spec Delta: job-ingestion

## MODIFIED Requirements

### Requirement: Coleta de vagas da Gupy
O sistema SHALL/DEVE consultar a API pública da Gupy para coletar vagas disponíveis conforme termos de busca configurados, suportando lotes de até 50 vagas por página e paginação iterativa.

#### Scenario: Coleta bem-sucedida de vagas da Gupy com paginação
- **WHEN** o coletor da Gupy é acionado com um termo de busca e limite configurado (até 50 vagas por página)
- **THEN** o sistema percorre as páginas de resultados e retorna lista de registros brutos de vagas

#### Scenario: Falha de conexão ou erro HTTP na Gupy
- **WHEN** a requisição à API da Gupy falhar por timeout ou status HTTP de erro
- **THEN** o sistema registra o erro em log e retorna lista vazia sem interromper os demais coletores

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
