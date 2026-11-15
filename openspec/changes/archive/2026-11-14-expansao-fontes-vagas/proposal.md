# Proposal: Expansão de Fontes e Refinamento de Perfil Profissional

## Why

Atualmente, o pipeline retorna um volume reduzido de novas oportunidades diárias em virtude de limites restritivos de busca na Gupy (apenas 25 vagas por termo e varredura superficial) e da inatividade do coletor Adzuna por ausência de carregamento de credenciais locais via `.env`. Além disso, a busca por oportunidades gerais ("atendente") gerou falsos positivos indesejados (como atendente de lanchonete e fast-food), quando o objetivo real do usuário é buscar posições em sua área de atuação atual: **Operador de Telemarketing / Atendimento ao Cliente / SAC** acima do piso salarial na região do Rio de Janeiro. Ao mesmo tempo, a busca de TI carece de termos específicos focados em **Estágios, Análise de Dados e Banco de Dados** para ampliar o volume de vagas de entrada.

## What Changes

- **Refinamento do Perfil de Telemarketing e Descarte de Alimentação (Prioridade 2)**:
  - Substituição de termos genéricos de "atendente" por termos específicos do setor: `operador de telemarketing`, `telemarketing`, `operador de atendimento`, `atendente de sac` e `atendimento ao cliente`.
  - Adição de termos eliminatórios no título para evitar vagas operacionais de restaurantes/lanchonetes (`restaurante`, `lanchonete`, `cozinha`, `garçom`, `garcom`).
- **Expansão de Termos de Entrada para Banco de Dados e TI (Prioridade 1)**:
  - Inclusão explícita de termos de busca voltados a vagas de estágio e cargos iniciais em dados/TI: `estágio dados`, `estagio dados`, `estágio ti`, `estagio ti`, `estágio banco de dados`, `analista de dados`, `suporte ti`.
- **Escala e Paginação Profunda no Coletor Gupy**:
  - Aumento do limite por requisição de 25 para 50 vagas e varredura automatizada de todos os termos configurados.
- **Ativação e Suporte a `.env` no Coletor Adzuna**:
  - Implementação de carregamento automático de variáveis de ambiente a partir de arquivo `.env` local (`ADZUNA_APP_ID` e `ADZUNA_APP_KEY`), permitindo que a Adzuna colete vagas sem intervenção manual no código.
  - Suporte a filtro de localização nativo na API da Adzuna (`where="Rio de Janeiro"` para vagas gerais e `country="br"` para TI).

## Capabilities

### New Capabilities

*(Nenhuma nova capacidade durable criada; as capacidades existentes cobrem ingestão e filtragem).*

### Modified Capabilities

- `job-ingestion`: Ampliação da coleta na Gupy com suporte a maior densidade por página/termos e ativação da Adzuna via carregamento de `.env` com parâmetros geográficos.
- `job-filtering`: Refinamento de termos eliminatórios de título para descarte de cargos de alimentação/restaurantes e ajuste dos termos-chave para operadoras de telemarketing/SAC.

## Impact

- `config/filtros.yaml`: Adição de termos de exclusão de lanchonete/restaurante e novos termos-chave segmentados de TI e telemarketing.
- `src/collectors/gupy.py`: Suporte a limite de 50 vagas/página e iteração profunda.
- `src/collectors/adzuna.py`: Inclusão de suporte ao parâmetro de localização `where` e leitura transparente de credenciais via `.env`.
- `src/utils.py` ou módulo de configuração: Utilitário para leitura/carregamento simples de arquivo `.env`.
- `main.py`: Disparo automático de termos combinados de TI e Telemarketing/SAC nas fontes ativas.
- Dependências: Opcionalmente uso de `python-dotenv` ou parser leve embutido sem dependências externas.
