# Design: filtro-localizacao

## Context

O sistema já possui motor de triagem por eliminatórios e salários, além de categorização em TI/Banco de Dados e Geral. Para detalhes de motivação, consulte `proposal.md`. Atualmente, a seção `localizacao` do `config/filtros.yaml` está simplificada. Esta alteração detalha e implementa a lógica de filtragem geográfica segmentada por perfil de vaga.

## Goals / Non-Goals

**Goals:**
- Filtragem geográfica segmentada conforme a categoria da vaga:
  - **Computação/TI (Prioridade 1):** Permitir todas as regiões do Brasil (presencial ou remota), bloqueando apenas vagas com atuação sediada no exterior.
  - **Vagas Gerais (Prioridade 2):** Restringir estritamente à cidade do Rio de Janeiro e municípios da região metropolitana.
- Separação declarativa em `config/filtros.yaml` para permitir ao usuário adicionar/remover cidades ou termos internacionais sem alterar código.
- Identificação robusta de siglas de estado com word boundary (`\brj\b`) para evitar falsos positivos com palavras como "projeto".

**Non-Goals:**
- Integração com APIs externas de geolocalização ou cálculo de distância por coordenadas geográficas (o matching textual de strings de localidade é suficiente e mais rápido).
- Alteração no esquema do banco de dados Turso/SQLite (o modelo existente já suporta o campo `motivo_descarte`).

## Decisions

### 1. Posição da Validação de Localização no Pipeline
- **Decisão**: A validação de localização ocorre **após** a identificação da categoria da vaga.
- **Fluxo**:
  1. Eliminatórios de Título
  2. Eliminatórios de Descrição
  3. Validação de Piso Salarial
  4. Classificação de Categoria (`TI_BANCO_DADOS` vs `GERAL`)
  5. **Filtro de Localização por Categoria**:
     - Se `TI_BANCO_DADOS`: se contiver termos da lista `termos_internacionais`, descarta. Senão, aprova.
     - Se `GERAL`: se a modalidade não for 100% remota com atuação no RJ, exige que o campo de localização contenha `Rio de Janeiro`, `\brj\b` ou alguma das cidades metropolitanas permitidas. Caso contrário, descarta.

### 2. Estrutura do `config/filtros.yaml`
- **Decisão**: Dividir a chave `localizacao` em dois blocos claros:
  ```yaml
  localizacao:
    ti_computacao:
      bloquear_internacional: true
      termos_internacionais:
        - "uruguay"
        - "montevideo"
        - "united states"
        - "usa"
        - "portugal"
        - "europa"
    geral:
      estado_permitido: "RJ"
      cidades_permitidas:
        - "Rio de Janeiro"
        - "Niterói"
        - "Niteroi"
        - "Duque de Caxias"
        - "Nova Iguaçu"
        - "São Gonçalo"
        - "São João de Meriti"
        - "Belford Roxo"
  ```

## Risks / Trade-offs

- **[Vaga de TI sem localização explícita]** → Mitigação: Em TI, vagas sem localização ou com apenas "Remoto" são aceitas por padrão, a menos que contenham marcadores internacionais explícitos.
- **[Sigla de estado em caixa baixa/alta]** → Mitigação: Uso de regex `\brj\b` case-insensitive para capturar "RJ", "rj", "Rio de Janeiro, RJ" sem casar com partes de palavras.
