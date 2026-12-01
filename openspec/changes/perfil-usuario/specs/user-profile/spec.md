# Spec Delta: user-profile

## Purpose

Permite registrar, validar, proteger contra exposição acidental em Git e manter atualizado um perfil estruturado de candidato (em arquivo YAML e interface web) para servir de referência às análises de compatibilidade de vagas e projetos freelance.

## ADDED Requirements

### Requirement: Estrutura completa de perfil baseada nos requisitos das vagas
O sistema SHALL/DEVE manter um perfil estruturado contendo elegibilidade e momento acadêmico (escolaridade, curso, status, período/semestre, turno livre, enquadramento em vagas afirmativas/PcD e aceite de banco de talentos), experiência formal e portfólio de projetos, competências técnicas por nível e competências gerais, idiomas por habilidade, logística e preferências (emprego e freelance) e régua de tolerância para triagem.

#### Scenario: Validação bem-sucedida de perfil completo
- **WHEN** um arquivo de perfil válido é carregado contendo os blocos estruturados e listas de competências por nível
- **THEN** o sistema valida todos os campos com valores padrão seguros para campos opcionais e disponibiliza os dados normalizados para consumo pelo agente e pela interface

### Requirement: Persistência local segura e template versionado
O sistema SHALL/DEVE armazenar o perfil ativo em arquivo local ignorado pelo controle de versão (`config/perfil.yaml`) e fornecer um arquivo de exemplo versionado (`config/perfil.example.yaml`), inicializando automaticamente valores padrão a partir do exemplo quando o arquivo pessoal ainda não existir.

#### Scenario: Carga inicial sem perfil pessoal criado
- **WHEN** o usuário abre o gerenciador de perfil antes de existir `config/perfil.yaml` no workspace
- **THEN** o sistema carrega o perfil base a partir do template seguro sem sobrescrever arquivos existentes até que o usuário salve alterações explícitas

#### Scenario: Proteção contra exposição acidental no Git
- **WHEN** o perfil pessoal é salvo em `config/perfil.yaml`
- **THEN** o arquivo pessoal permanece ignorado pelas regras do `.gitignore`, mantendo apenas `config/perfil.example.yaml` rastreável no repositório

### Requirement: Identificador determinístico de versão do perfil (`perfil_hash`)
O sistema SHALL/DEVE calcular um hash determinístico sobre o conteúdo normalizado do perfil de modo que alterações reais em requisitos, experiência, stacks ou restrições alterem o hash, enquanto reordenações equivalentes de chaves ou espaços não o invalidem.

#### Scenario: Detecção de alteração relevante no perfil
- **WHEN** o usuário atualiza seu período acadêmico, meses de experiência ou adiciona uma nova competência ao perfil e salva
- **THEN** o `perfil_hash` gerado muda imediatamente em relação ao hash anterior, preservando um sinal inequívoco de que o perfil foi atualizado

### Requirement: Edição interativa via aba dedicada no Streamlit
O sistema SHALL/DEVE disponibilizar uma aba própria (`👤 Meu Perfil`) na interface web exibindo todos os blocos do perfil de forma organizada, permitindo editar valores, competências, idiomas, restrições e critérios e salvá-los diretamente no arquivo YAML local com feedback visual de confirmação.

#### Scenario: Atualização e persistência do perfil pela interface web
- **WHEN** o usuário edita campos do perfil na aba `👤 Meu Perfil` e aciona o botão de salvar
- **THEN** o sistema valida e persiste os dados em `config/perfil.yaml`, atualiza o `perfil_hash` exibido e mantém os novos valores visíveis após recarregar a aplicação
