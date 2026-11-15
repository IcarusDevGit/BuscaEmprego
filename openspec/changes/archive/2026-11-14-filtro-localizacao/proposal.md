# Proposal: filtro-localizacao

## Why

Atualmente, o motor de filtragem não avalia restrições geográficas de forma segmentada, permitindo que vagas operacionais e gerais (Prioridade 2) sejam aprovadas mesmo quando localizadas em outros estados distantes da residência do usuário (Rio de Janeiro). Além disso, oportunidades de tecnologia e computação (Prioridade 1) devem cobrir todo o território nacional (incluindo vagas remotas brasileiras), mas descartar oportunidades sediadas no exterior. Esta mudança estabelece regras de localização diferenciadas por perfil de vaga para maximizar a assertividade dos relatórios.

## What Changes

- Implementação de filtro de localização diferenciado por perfil/categoria no motor de triagem (`src/filter_engine.py`):
  - **Vagas de Computação / TI (Prioridade 1):** Aceitar oportunidades de todo o Brasil (presenciais ou remotas no país) e descartar vagas explicitamente internacionais/fora do Brasil.
  - **Vagas Gerais (Prioridade 2):** Restringir estritamente à cidade do Rio de Janeiro e sua região metropolitana, descartando vagas gerais de outras cidades/estados.
- Atualização da configuração declarativa em `config/filtros.yaml` com as novas seções de regras de localização por grupo.
- Atualização e expansão da suíte de testes unitários para validar os novos comportamentos de filtro de localização.

## Capabilities

### New Capabilities
<!-- None -->

### Modified Capabilities
- `job-filtering`: Adiciona requisitos formais para filtragem geográfica segmentada (abrangência nacional sem exterior para TI e abrangência regional do Rio de Janeiro para vagas gerais).

## Impact

- Alteração no arquivo de configuração `config/filtros.yaml`.
- Atualização da classe `FilterEngine` em `src/filter_engine.py`.
- Adição de novos testes em `tests/test_filter_engine.py`.
