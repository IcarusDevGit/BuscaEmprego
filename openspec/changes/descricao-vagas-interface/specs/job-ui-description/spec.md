# Spec Delta: job-ui-description

## Purpose

Exibe a descrição e os requisitos completos de cada oportunidade dentro de um controle expansível (dropdown) recolhido por padrão nos cards da interface, permitindo leitura rápida sem abrir o link externo.

## ADDED Requirements

### Requirement: Exibição sob demanda da descrição em dropdown recolhido
O sistema SHALL/DEVE disponibilizar, nos cards de vagas que possuem descrição armazenada, um dropdown recolhido por padrão que revele o texto integral higienizado da descrição/requisitos somente após o clique do usuário; quando a vaga não possuir descrição disponível, o dropdown não deve ser exibido e o card deve informar que os requisitos estão indisponíveis.

#### Scenario: Card com descrição renderizado em estado inicial
- **WHEN** a listagem exibe uma vaga que possui descrição armazenada
- **THEN** o card exibe o dropdown de descrição no estado recolhido, mantendo a lista compacta

#### Scenario: Expansão da descrição com conteúdo disponível
- **WHEN** o usuário clica no dropdown de uma vaga que possui descrição armazenada
- **THEN** o sistema exibe o texto completo higienizado (sem tags HTML brutas) retornado pela coleta

#### Scenario: Vaga sem descrição armazenada oculta o dropdown
- **WHEN** a listagem exibe uma vaga antiga ou proveniente de fonte que não forneceu descrição
- **THEN** o sistema não exibe o dropdown expansível e apresenta a indicação "Requisitos indisponíveis" no card
