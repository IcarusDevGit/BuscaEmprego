# Proposal: sistema-busca-vagas

## Why

A busca manual por vagas de emprego em múltiplos portais consome muito tempo e frequentemente expõe o candidato a vagas repetidas, com requisitos incompatíveis (ex: vagas sênior quando se busca estágio/júnior) ou com remuneração indesejada. Como estudante de Banco de Dados buscando oportunidades prioritariamente na área de computação e dados (mas receptivo a vagas gerais acima de um salário mínimo), faz-se necessária uma ferramenta de automação pessoal que centralize a coleta, filtre vagas fora do perfil através de regras configuráveis, evite duplicatas e entregue resumos diários consolidados.

## What Changes

- Criação de uma aplicação Python para automação do fluxo completo de busca e triagem de vagas de emprego.
- Implementação de arquitetura modular de coletores de vagas, com suporte inicial a fontes com dados estruturados (Gupy e Adzuna).
- Implementação de um motor de filtros configurável (`config/filtros.yaml`) com suporte a critérios eliminatórios em 2 níveis (título e descrição contextual), validação de piso salarial e classificação de prioridades (Prioridade 1: Banco de Dados/TI; Prioridade 2: Geral).
- Implementação de camada de persistência híbrida no Turso (libSQL/SQLite), combinando colunas relacionais estruturadas com coluna JSON para atributos dinâmicos, com deduplicação baseada em hash normalizado.
- Implementação de gerador de relatórios locais em Markdown (`relatorios/vagas_YYYY-MM-DD.md`) destacando apenas as vagas novas coletadas no dia.

## Capabilities

### New Capabilities
- `job-ingestion`: Coleta modular e padronização de dados de vagas a partir de múltiplos portais/APIs (Gupy, Adzuna).
- `job-filtering`: Motor de regras para avaliação de requisitos, exclusão de vagas fora do perfil e classificação de prioridades com base em configuração externa.
- `job-persistence`: Armazenamento de dados no Turso/libSQL em modelo híbrido (relacional + JSON), com deduplicação de vagas e suporte a réplica local.
- `job-reporting`: Geração automatizada de relatórios em arquivos Markdown locais agrupados por prioridade.

### Modified Capabilities
<!-- None: Greenfield project -->

## Impact

- Novo projeto Python no repositório.
- Dependências principais: `httpx` (requisições HTTP), `libsql-client` ou `turso-python` (conexão Turso/SQLite), `pyyaml` (leitura de configurações de filtro), `pydantic` (modelos de dados).
- Arquivos de configuração locais em `config/` e relatórios gerados em `relatorios/`.

