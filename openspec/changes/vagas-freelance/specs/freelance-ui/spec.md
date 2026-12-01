# Spec Delta: freelance-ui

## Purpose

Disponibiliza uma aba exclusiva na interface Streamlit para disparar buscas freelance sob demanda e explorar, filtrar, favoritar, descartar e copiar projetos freelance sem misturá-los às vagas de emprego tradicionais.

## ADDED Requirements

### Requirement: Segregação em aba dedicada para oportunidades freelance
O sistema SHALL/DEVE disponibilizar uma aba própria (`🛠️ Vagas Freelance`) na interface web exibindo apenas registros com `tipo_oportunidade = FREELANCE`, mantendo a aba `📂 Explorar Vagas` restrita às vagas tradicionais (`EMPREGO`).

#### Scenario: Isolamento entre vagas tradicionais e freelance
- **WHEN** o banco possui vagas `EMPREGO` e projetos `FREELANCE` salvos simultaneamente
- **THEN** a aba `📂 Explorar Vagas` exibe exclusivamente `EMPREGO` e a aba `🛠️ Vagas Freelance` exibe exclusivamente `FREELANCE`

### Requirement: Busca sob demanda rápida por termo ou stack
O sistema SHALL/DEVE permitir que o usuário digite termos/stacks em português ou inglês e selecione quais fontes freelance consultar (`99Freelas`, `Freelancer.com`, `Reddit`, `Himalayas`), salvando e exibindo imediatamente os resultados encontrados.

#### Scenario: Disparo de busca freelance pela aba dedicada
- **WHEN** o usuário informa termos (ex.: `"python, scraping, automação"`), seleciona fontes freelance desejadas e clica para buscar
- **THEN** o sistema executa a coleta em tempo real, persiste os novos projetos no banco e atualiza a listagem da aba `🛠️ Vagas Freelance`

### Requirement: Gestão e ações sobre projetos freelance
O sistema SHALL/DEVE oferecer nos cards da aba freelance os controles de filtro por texto/fonte/status (`Ativas`, `⭐ Favoritas`, `🗑️ Descartadas`), visualização sob demanda da descrição/requisitos em dropdown recolhido, ações individuais (`Favoritar`, `Descartar`/`Restaurar`, `Acessar`, `Copiar Link`) e seleção/cópia em lote.

#### Scenario: Favoritar e copiar lote de projetos freelance
- **WHEN** o usuário favorita ou seleciona múltiplos projetos na aba `🛠️ Vagas Freelance`
- **THEN** o sistema persiste a ação no banco, oculta itens descartados da visão ativa e gera o resumo formatado para cópia em lote
