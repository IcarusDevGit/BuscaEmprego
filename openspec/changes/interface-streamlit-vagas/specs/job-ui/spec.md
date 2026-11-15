# Spec Delta: job-ui

## Purpose

Fornece uma interface gráfica interativa local para visualização, exploração dinâmica por filtros profissionais e acionamento sob demanda de buscas de vagas em portais de emprego.

## ADDED Requirements

### Requirement: Visualização interativa de vagas com filtros dinâmicos
O sistema SHALL/DEVE apresentar uma visualização gráfica interativa das vagas armazenadas no banco de dados local, permitindo ao usuário filtrar por prioridade, modalidade, localização geográfica e termo de busca textual em tempo real.

#### Scenario: Filtragem dinâmica de vagas armazenadas
- **WHEN** o usuário seleciona filtros de modalidade remota e digita "SQL" na busca textual da interface
- **THEN** o sistema atualiza a listagem exibindo apenas as vagas correspondentes com título, empresa, salário, local e link direto de candidatura

### Requirement: Filtragem por taxonomia profissional configurável
O sistema SHALL/DEVE carregar um arquivo declarativo de taxonomia de cargos e apresentar opções hierárquicas de Macro-Área e Especialidade/Cargo para filtrar as vagas salvas.

#### Scenario: Seleção de macro-área na interface
- **WHEN** o usuário seleciona uma macro-área (ex: "Logística & Suprimentos") no seletor da interface
- **THEN** o sistema filtra as vagas cujos títulos correspondam aos termos e sinônimos associados àquela área na taxonomia

### Requirement: Disparo de coleta sob demanda
O sistema SHALL/DEVE permitir ao usuário acionar coletas imediatas de vagas informando cargo ou categoria desejada, cidade e modalidade, integrando os coletores externos e persistindo novos resultados diretamente no banco de dados local.

#### Scenario: Coleta sob demanda bem-sucedida
- **WHEN** o usuário preenche o formulário de busca sob demanda com um cargo (ex: "Almoxarife") e clica no botão de busca
- **THEN** o sistema consulta os coletores selecionados, deduplica as oportunidades encontradas, armazena as novas vagas no banco e atualiza a exibição

### Requirement: Proteção de cota em fontes de coleta tarifadas ou limitadas
O sistema SHALL/DEVE manter a consulta a portais com cota limitada (como Adzuna) desativada por padrão ou protegida por confirmação explícita na interface, exibindo aviso claro sobre consumo de limite de requisições.

#### Scenario: Busca padrão sem consumo de cota limitada
- **WHEN** o usuário dispara uma busca sob demanda mantendo as configurações padrão
- **THEN** o sistema consulta apenas portais de dados abertos e gratuitos (como Gupy), sem consumir requisições da cota restrita
