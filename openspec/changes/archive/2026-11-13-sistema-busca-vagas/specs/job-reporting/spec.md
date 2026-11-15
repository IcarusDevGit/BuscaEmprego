# Spec Delta: job-reporting

## Purpose

Gera relatórios diários em arquivos Markdown com as vagas novas coletadas, organizadas visualmente por grupos de prioridade e com links diretos.

## ADDED Requirements

### Requirement: Geração de relatório diário em Markdown
O sistema SHALL/DEVE gerar um arquivo Markdown nomeado com a data da coleta no diretório de relatórios contendo apenas as vagas com status NOVA.

#### Scenario: Relatório gerado com sucesso
- **WHEN** o pipeline de coleta e triagem é concluído
- **THEN** o sistema cria ou atualiza o arquivo `relatorios/vagas_YYYY-MM-DD.md` com as novidades do dia

### Requirement: Agrupamento por prioridade no relatório
O sistema SHALL/DEVE apresentar as vagas agrupadas por nível de prioridade, destacando primeiro as vagas de Banco de Dados/TI e em seguida as Oportunidades Gerais.

#### Scenario: Visualização categorizada
- **WHEN** o relatório Markdown é gerado com vagas de prioridade 1 e 2
- **THEN** as vagas de prioridade 1 aparecem na primeira seção e as de prioridade 2 na seção subsequente
