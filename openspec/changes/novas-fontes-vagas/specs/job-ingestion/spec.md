# Spec Delta: job-ingestion

## ADDED Requirements

### Requirement: Coleta de vagas do Jooble Brasil
O sistema SHALL/DEVE consultar a API REST oficial do Jooble Brasil utilizando autenticação por chave de API configurada no ambiente ou arquivo `.env`, com suporte a pesquisa por palavras-chave, localização e paginação.

#### Scenario: Coleta bem-sucedida de vagas do Jooble
- **WHEN** o coletor do Jooble Brasil for acionado com termo de busca e localização (ex: "Rio de Janeiro")
- **THEN** o sistema envia a requisição POST para a API e retorna a lista de vagas normalizadas com título, empresa, remuneração, localização e link original

#### Scenario: Falha de autenticação ou ausência de chave Jooble
- **WHEN** a chave de API do Jooble não estiver configurada no ambiente ou no arquivo `.env`
- **THEN** o sistema registra aviso em log e pula a coleta do Jooble sem interromper os demais coletores

### Requirement: Coleta de vagas do Google Jobs
O sistema SHALL/DEVE permitir consultar oportunidades indexadas pelo motor do Google Jobs quando a credencial de integração correspondente estiver configurada no ambiente.

#### Scenario: Coleta bem-sucedida do Google Jobs
- **WHEN** o coletor do Google Jobs for acionado com termo de busca e credencial disponível
- **THEN** o sistema retorna vagas indexadas com informações de cargo, empresa, localização e link original

#### Scenario: Coletor do Google Jobs sem credencial
- **WHEN** a credencial de acesso ao Google Jobs não estiver configurada
- **THEN** o sistema pula a coleta do Google Jobs registrando aviso informativo em log sem interromper o pipeline

## MODIFIED Requirements

### Requirement: Coleta de vagas do GitHub Brasil
O sistema SHALL/DEVE consultar as APIs de repositórios comunitários de vagas abertos do GitHub Brasil (incluindo backend-br, frontendbr, datascience-br, react-brasil, php-brasil, dotnet-brasil e qa-brasil) para extrair vagas ativas.

#### Scenario: Coleta bem-sucedida de vagas do GitHub
- **WHEN** o coletor do GitHub Brasil é acionado com termos de busca
- **THEN** o sistema retorna vagas abertas correspondentes com links diretos para as issues

#### Scenario: Consulta a repositórios especializados adicionais
- **WHEN** o coletor do GitHub Brasil é executado com lista expandida de repositórios
- **THEN** o sistema percorre repositórios comunitários especializados (como datascience-br e qa-brasil) normalizando os resultados
