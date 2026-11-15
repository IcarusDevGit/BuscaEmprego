# Design: sistema-busca-vagas

## Context

O projeto parte de um repositório vazio com foco em uso pessoal para busca automatizada de vagas. A solução precisa rodar localmente no ambiente Windows do usuário via CLI/scripts Python e sincronizar dados com o Turso na nuvem. A motivação e os requisitos comportamentais estão definidos em `proposal.md` e nos deltas de especificação em `specs/`.

## Goals / Non-Goals

**Goals:**
- Arquitetura de coletores modulares extensível para múltiplas fontes com dados estruturados.
- Motor de filtros desacoplado do código, orientado a arquivo declarativo (`config/filtros.yaml`).
- Armazenamento em modelo híbrido no Turso/libSQL (tabela relacional indexada + JSON para atributos polimórficos) com suporte a réplica local (embedded replica).
- Tratamento robusto de edge cases de parsing de salário, deduplicação sem ruído de UTM e prevenção de falsos positivos em termos eliminatórios.
- Geração de relatório diário em Markdown categorizado por prioridade.

**Non-Goals:**
- Criação de interface gráfica (GUI ou Web Frontend) nesta etapa.
- Autenticação de múltiplos usuários ou permissões.
- Candidatura automática ("auto-apply") em portais.
- Scraping agressivo de páginas com proteções anti-bot pesadas (ex: LinkedIn com login obrigatório).

## Decisions

### 1. Linguagem e Ecossistema: Python 3
- **Decisão**: Utilizar Python com `pydantic` para validação de dados de vagas, `httpx` para requisições HTTP assíncronas/síncronas e `pyyaml` para configuração.
- **Alternativas consideradas**: Node.js/TypeScript (descartado por maior atrito no setup do SQLite no Windows e menor sinergia com o perfil de estudante de banco de dados).

### 2. Banco de Dados: Turso (libSQL) com Modelo Híbrido
- **Decisão**: Usar libSQL/SQLite com esquema híbrido:
  - Colunas relacionais indexadas: `id`, `hash_uid`, `titulo`, `empresa`, `localizacao`, `modalidade`, `salario_min`, `salario_max`, `categoria`, `prioridade`, `link`, `fonte`, `data_publicacao`, `data_coleta`, `status`.
  - Coluna JSON: `atributos_extras` para dados específicos de cada fonte (tags, requisitos brutos, payload).
  - Modo Embedded Replica: grava localmente em `vagas.db` e sincroniza com o banco remoto Turso quando configurado.
- **Alternativas consideradas**: MongoDB puro (exigiria servidor/daemon local ou dependência estrita de nuvem) e SQLite 100% relacional rígido (quebraria a cada novo formato de portal).

### 3. Motor de Filtros em 2 Níveis
- **Decisão**:
  - *Nível 1 (Título - Rígido)*: Termos eliminatórios no título descartam imediatamente a vaga (ex: "Sênior", "Lead", "Especialista").
  - *Nível 2 (Descrição - Contextual)*: Na descrição, avaliar padrões compostos (ex: `r"\b(\d+)\s+anos\s+de\s+experi[êe]ncia\b"`) para evitar descartar vagas Júnior que apenas citem seniores como mentores.
  - *Validação Salarial*: Salário `0.00` ou ausente é normalizado para `None` (não descarta a vaga); corte de piso salarial só atua quando `salario > 0`.
- **Alternativas consideradas**: Busca simples de substring na descrição inteira (descartada pelo alto índice de falsos positivos).

### 4. Deduplicação com Normalização de URLs
- **Decisão**: Gerar `hash_uid` via `SHA256(limpar(empresa) + "_" + limpar(titulo) + "_" + id_externo_ou_url_limpa)`. Limpar query parameters (como `utm_*`, `ref`, etc.) da URL antes do hash.
- **Alternativas consideradas**: Confiar na URL bruta da vaga (descartada porque URLs com parâmetros de rastreamento variáveis causariam alertas duplicados).

### 5. Saída e Relatórios
- **Decisão**: Geração de arquivos em formato Markdown `relatorios/vagas_YYYY-MM-DD.md`, agrupados por:
  - 🎯 **Prioridade 1: Banco de Dados & TI**
  - 💼 **Prioridade 2: Oportunidades Gerais (> 1 Salário Mínimo)**
  - Tabela com colunas: Título, Empresa, Local/Modalidade, Salário, Link de Candidatura.

## Architecture Diagram

```text
+--------------------------------------------------------------------------+
|                             ESTRUTURA DO CÓDIGO                          |
+--------------------------------------------------------------------------+
  busca_emprego/
  ├── config/
  │   └── filtros.yaml             <-- Regras, palavras-chave e pisos
  ├── src/
  │   ├── models.py                <-- Schemas Pydantic (VagaRaw, Vaga)
  │   ├── database.py              <-- Conexão Turso/libSQL e DDL híbrido
  │   ├── filter_engine.py         <-- Avaliador de regras e prioridades
  │   ├── report_generator.py      <-- Exportador de relatórios Markdown
  │   └── collectors/
  │       ├── base.py              <-- Classe base abstrata de coletor
  │       ├── gupy.py              <-- Coletor da API Gupy
  │       └── adzuna.py            <-- Coletor da API Adzuna
  └── main.py                      <-- CLI e orquestrador do pipeline
```

## Risks / Trade-offs

- **[Mudanças de API ou Rate Limiting nas Fontes]** → Mitigação: Isolamento dos coletores em blocos `try/except` independentes com throttling entre chamadas; se uma fonte falhar, o pipeline continua com as demais.
- **[Instabilidade de Conexão com a Nuvem]** → Mitigação: Uso do padrão Embedded Replica do Turso ou fallback para arquivo SQLite local direto caso os tokens de nuvem não estejam configurados no ambiente.
- **[Falsos Negativos/Positivos no Filtro]** → Mitigação: Armazenar o campo `status = 'DESCARTADA'` junto com a coluna explicativa `motivo_descarte` no banco de dados para possibilitar auditoria posterior.

