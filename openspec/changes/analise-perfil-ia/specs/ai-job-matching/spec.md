# Spec Delta: ai-job-matching

## Purpose

Coordena a análise assistida por skill de agente comparando vagas ativas (`EMPREGO` e `FREELANCE`) com o perfil estruturado do usuário, garantindo leitura incremental em lotes, critérios distintos por tipo de oportunidade e geração de ranking comentado.

## ADDED Requirements

### Requirement: Validação prévia do perfil ativo antes da análise
O sistema SHALL/DEVE carregar o perfil do usuário e seu `perfil_hash` antes de extrair lotes de vagas para análise, sinalizando explicitamente quando o perfil pessoal ainda não tiver sido personalizado em relação ao modelo inicial.

#### Scenario: Bloqueio preventivo quando o perfil pessoal não existe
- **WHEN** a extração de lote é iniciada sem arquivo pessoal salvo e sem confirmação explícita para usar o modelo padrão
- **THEN** o sistema interrompe a seleção de lote informando que o perfil deve ser preenchido na aba `👤 Meu Perfil` ou em `config/perfil.yaml`

### Requirement: Extração incremental em lotes evitando reanálise
O sistema SHALL/DEVE selecionar lotes configuráveis de vagas ativas com descrição preenchida, filtráveis por tipo de oportunidade (`EMPREGO`, `FREELANCE` ou ambos), excluindo registros já avaliados para o `perfil_hash` vigente e vagas descartadas.

#### Scenario: Detecção automática de vagas pendentes após atualização do perfil
- **WHEN** uma vaga já possui análise gravada para um `perfil_hash` anterior e o usuário altera seu perfil gerando um novo hash
- **THEN** a consulta incremental volta a incluir essa vaga entre as pendentes para reavaliação com os novos critérios

#### Scenario: Desconsideração de vagas descartadas ou já avaliadas no hash atual
- **WHEN** uma vaga está com status `DESCARTADA` ou já possui parecer gravado com o mesmo `perfil_hash` vigente
- **THEN** o lote retornado exclui essa vaga para evitar desperdício de contexto e reprocessamento

### Requirement: Suporte opcional a enriquecimento prévio de descrições
O sistema SHALL/DEVE permitir consultar ou enriquecer descrições ausentes antes da formação dos lotes de análise, evitando avaliar oportunidades apenas pelo título quando os requisitos ainda não foram obtidos.

#### Scenario: Exclusão padrão de vagas sem descrição nos lotes de análise
- **WHEN** existem vagas `NOVA` com descrição vazia no banco durante a extração padrão de lote
- **THEN** o sistema omite essas vagas do lote de requisitos e contabiliza quantas aguardam enriquecimento

### Requirement: Skill do agente com critérios diferenciados e gravação segura
O sistema SHALL/DEVE disponibilizar uma skill no workspace definindo como o agente extrai lotes, aplica critérios específicos para `EMPREGO` (formação, experiência, elegibilidade PcD/banco de talentos, turno e localização) versus `FREELANCE` (escopo entregável, stack prática, idioma escrito e viabilidade), grava os pareceres no banco e gera curadoria ranqueada sem alterar status manuais.

#### Scenario: Execução completa de análise via skill do agente
- **WHEN** o usuário solicita a análise das vagas usando a skill do agente para o perfil atual
- **THEN** o agente processa um ou mais lotes, persiste os pareceres (`ALTA`, `MEDIA` ou `BAIXA`, score, pontos fortes, gaps e resumo) com o `perfil_hash` atual e apresenta o ranking das melhores vagas com justificativas e pontos de atenção
