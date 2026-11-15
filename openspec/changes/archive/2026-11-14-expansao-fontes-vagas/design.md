# Design: Expansão de Fontes e Refinamento de Perfil

## Context

O sistema `BuscaEmprego` possui um pipeline modular composto por coletores (`src/collectors/`), motor de filtragem (`src/filter_engine.py`), banco SQLite/libSQL (`src/database.py`) e gerador de relatórios (`src/report_generator.py`).
Ver `proposal.md` para a motivação detalhada da necessidade de aumento de volume de vagas e ajuste no perfil profissional.

## Goals / Non-Goals

**Goals:**
- Ampliar a capacidade de coleta do `GupyCollector` (aumento de lote para até 50 vagas/página e profundidade configurável).
- Ativar o `AdzunaCollector` através de suporte transparente a arquivo `.env` para leitura de credenciais locais.
- Suportar filtro de localidade `where` no `AdzunaCollector` para direcionar consultas gerais diretamente para "Rio de Janeiro".
- Refinar `config/filtros.yaml` com termos específicos de Telemarketing/SAC (P2) e estágios/vagas iniciais de Dados/TI (P1).
- Adicionar termos eliminatórios de estabelecimentos alimentícios/lanchonetes para evitar posições de fast-food.

**Non-Goals:**
- Criação de scrapers para plataformas que impõem bloqueios pesados por Cloudflare/CAPTCHA (ex: InfoJobs, Catho).
- Alteração na estrutura relacional do banco de dados (o campo `atributos_extras JSON` já absorve metadados extras).

## Decisions

### 1. Carregamento de `.env` Leve e Resiliente
- **Decisão**: Implementar uma função utilitária `load_env()` em `src/utils.py` que lê o arquivo `.env` da raiz do projeto e preenche `os.environ` caso as variáveis não estejam previamente setadas, com suporte opcional a `python-dotenv` se instalado.
- **Alternativa Considerada**: Exigir `python-dotenv` obrigatório via pip.
  - *Razão da Escolha*: O carregador nativo garante funcionamento imediato sem risco de falha de importação em ambientes com dependências mínimas.

### 2. Segmentação de Busca no Coletor Adzuna
- **Decisão**: Permitir que `AdzunaCollector.coletar` receba parâmetros direcionados ou determine `where="Rio de Janeiro"` quando consultar termos da categoria geral, e busca nacional para termos de TI.
- **Alternativa Considerada**: Buscar tudo sem parâmetro `where` e descartar no filtro pós-coleta.
  - *Razão da Escolha*: Passar `where="Rio de Janeiro"` direto na API economiza a cota diária de requisições da Adzuna e traz apenas dados relevantes da região metropolitana.

### 3. Eliminação Rígida de Cargos de Restaurante/Lanchonete
- **Decisão**: Incluir termos como `restaurante`, `lanchonete`, `garçom`, `garcom`, `cozinha` e `chapeiro` na lista `eliminatorios_titulo` em `config/filtros.yaml`.
- **Alternativa Considerada**: Criar uma lista eliminatória separada só para a categoria 2.
  - *Razão da Escolha*: Nenhuma vaga de TI ou Telemarketing desejada contém essas palavras no título; eliminá-las globalmente no nível 1 é mais rápido e seguro.

## Risks / Trade-offs

- **[Cota de requisições da Adzuna]** → A API gratuita da Adzuna possui limite diário de chamadas. *Mitigação*: Agrupar termos principais e usar paginação controlada (ex: 20 a 50 resultados por página em vez de muitas páginas rasas).
- **[Aumento no tempo de execução do pipeline]** → Consultar mais termos e páginas maiores na Gupy pode elevar o tempo de execução de ~8s para ~20s. *Mitigação*: Uso de requisições HTTP eficientes via `httpx` e logs de progresso claros no terminal.
