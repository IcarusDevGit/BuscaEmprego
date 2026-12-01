# Spec Delta: ai-matching-ui

## Purpose

Exibe na interface web Streamlit o parecer de compatibilidade gerado pelo agente para cada oportunidade e permite filtrar rapidamente vagas tradicionais e projetos freelance por aderência ao perfil.

## ADDED Requirements

### Requirement: Exibição do parecer IA nos cards de vagas e freelance
O sistema SHALL/DEVE exibir nos cards das abas `📂 Explorar Vagas` e `🛠️ Vagas Freelance` o selo visual da compatibilidade salva (`ALTA`, `MEDIA` ou `BAIXA` acompanhada do score), um bloco detalhando resumo, pontos fortes e gaps identificados, e um aviso discreto quando o parecer tiver sido gerado para um `perfil_hash` diferente do perfil ativo atual.

#### Scenario: Visualização de card avaliado com perfil vigente e perfil desatualizado
- **WHEN** uma vaga possui parecer IA salvo no banco e é exibida na listagem da aba correspondente
- **THEN** o card mostra o selo de compatibilidade com seu resumo, pontos fortes e gaps, sinalizando caso o `perfil_hash` da análise seja anterior ao perfil atual

### Requirement: Filtro por nível de compatibilidade IA nas abas de listagem
O sistema SHALL/DEVE oferecer filtro por compatibilidade IA (`Todas`, `🟢 Alta`, `🟡 Média`, `🔴 Baixa`, `⏳ Não analisada`) e opção de ordenação por maior score tanto na aba `📂 Explorar Vagas` quanto na aba `🛠️ Vagas Freelance`, funcionando em conjunto com os filtros já existentes.

#### Scenario: Filtragem combinada por compatibilidade Alta em empregos e freelance
- **WHEN** o usuário seleciona apenas compatibilidade `ALTA` nos filtros de uma das abas de listagem
- **THEN** o sistema exibe somente as oportunidades daquele tipo cujo parecer salvo seja `ALTA`, preservando paginação, ações individuais e cópia em lote
