# Spec Delta: job-batch-export

## Purpose

Permite a seleção em lote de vagas na interface, oferecendo seleção individual ou por filtro ativo e cópia de pacote formatado de links para a área de transferência.

## ADDED Requirements

### Requirement: Seleção manual e em lote de vagas na interface
O sistema SHALL/DEVE permitir ao usuário selecionar vagas individualmente por caixa de seleção e fornecer ação para marcar ou desmarcar todas as vagas visíveis no filtro atual.

#### Scenario: Seleção individual de vagas via checkbox
- **WHEN** o usuário marca a caixa de seleção de um card de vaga
- **THEN** o sistema adiciona a vaga à lista de seleção em lote e atualiza o contador de selecionadas

#### Scenario: Seleção em lote de todas as vagas visíveis no filtro
- **WHEN** o usuário clica no botão "Selecionar Todas as Visíveis" com um filtro ativo
- **THEN** o sistema seleciona exclusivamente todas as vagas exibidas pelo filtro corrente e atualiza o total selecionado

#### Scenario: Limpeza de seleção em lote
- **WHEN** o usuário clica no botão "Desmarcar Todas"
- **THEN** o sistema limpa todas as seleções ativas e zera o contador de selecionadas

### Requirement: Cópia formatada de pacote de vagas para área de transferência
O sistema SHALL/DEVE gerar um resumo textual formatado contendo cargo, empresa, localização, remuneração e link de cada vaga marcada, copiando o texto para a área de transferência do usuário.

#### Scenario: Cópia bem-sucedida de múltiplas vagas selecionadas
- **WHEN** o usuário possui ao menos uma vaga selecionada e clica no botão "Copiar Vagas Selecionadas"
- **THEN** o sistema compila o texto estruturado com os dados e links das vagas marcadas, envia para a área de transferência e exibe notificação de confirmação

#### Scenario: Tentativa de cópia sem vagas selecionadas
- **WHEN** o usuário tenta acionar a cópia sem nenhuma vaga marcada
- **THEN** o sistema exibe aviso informando que nenhuma vaga foi selecionada para cópia
