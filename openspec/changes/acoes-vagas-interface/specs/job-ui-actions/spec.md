# Spec Delta: job-ui-actions

## Purpose

Fornece controles de interação na interface do usuário para favoritar, descartar, navegar para a página oficial e copiar links de vagas de emprego.

## ADDED Requirements

### Requirement: Alternância de favorito em vagas
O sistema SHALL/DEVE permitir ao usuário alternar a marcação de favorito de qualquer vaga exibida na interface, persistindo o estado imediatamente no banco de dados.

#### Scenario: Vaga marcada como favorita
- **WHEN** o usuário clica no botão de favoritar de uma vaga ativa
- **THEN** o sistema atualiza o status da vaga para FAVORITA e reflete visualmente a marcação

#### Scenario: Vaga desmarcada de favoritos
- **WHEN** o usuário clica novamente no botão de favoritar de uma vaga já favoritada
- **THEN** o sistema remove a marcação de favorito e retorna o status da vaga para ativa

### Requirement: Descarte de vagas com proteção contra reingestão
O sistema SHALL/DEVE fornecer ação de descarte imediato de vagas indesejadas, aplicando soft delete com registro de motivo para que coletas futuras não a reativem.

#### Scenario: Vaga descartada manualmente na interface
- **WHEN** o usuário clica no botão de descarte de uma vaga
- **THEN** o sistema atualiza o status para DESCARTADA, remove o card da listagem ativa e impede sua reinserção em coletas futuras

#### Scenario: Vaga restaurada a partir da lixeira
- **WHEN** o usuário acessa a listagem de descartadas e clica no botão de restaurar
- **THEN** o sistema restaura o status da vaga para ativa e a reexibe na visualização principal

### Requirement: Acesso direto ao site oficial da vaga
O sistema SHALL/DEVE exibir botão visual destacado em cada vaga para encaminhar o usuário diretamente à página oficial de candidatura em nova aba do navegador.

#### Scenario: Clique para encaminhamento externo
- **WHEN** o usuário clica no botão de acesso à vaga
- **THEN** o sistema abre a URL original de candidatura em uma nova aba do navegador sem recarregar a interface

### Requirement: Cópia da URL da vaga para a área de transferência
O sistema SHALL/DEVE disponibilizar botão para copiar o link da vaga diretamente para a área de transferência do usuário com confirmação visual temporária.

#### Scenario: Copiar link de vaga com sucesso
- **WHEN** o usuário clica no botão de copiar link de uma vaga
- **THEN** o sistema copia o endereço web da vaga para a área de transferência e exibe confirmação visual de sucesso
