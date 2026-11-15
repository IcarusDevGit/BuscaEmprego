# Design: interface-streamlit-vagas

## Context

O projeto conta com um banco SQLite local (`vagas.db`) gerenciado por `JobDatabase`, contendo mais de 900 registros (entre aprovados e descartados) e coletores modulares para Gupy, Adzuna, GitHub e Remotive. A navegação atual dependia exclusivamente de relatórios Markdown estáticos (`relatorios/vagas_YYYY-MM-DD.md`). Para detalhes de motivação e escopo, veja `proposal.md`.

## Goals / Non-Goals

**Goals:**
- Criar aplicação web local em Streamlit (`app.py`), funcional com um único comando (`streamlit run app.py`).
- Implementar catálogo extensível de taxonomia profissional em `config/categorias.yaml` com 13 macro-áreas e palavras-chave de busca.
- Disponibilizar na Aba 1 visualização interativa das vagas salvas com filtros reativos por Macro-Área, Cargo/Especialidade, Modalidade, Localização, Prioridade e busca textual livre.
- Disponibilizar na Aba 2 formulário de busca sob demanda para coletar novas vagas em tempo real para qualquer área profissional, persistindo e deduplicando automaticamente em `vagas.db`.
- Proteger a cota da Adzuna (25 chamadas gratuitas de teste), mantendo-a desmarcada por padrão e destacando aviso na interface.

**Non-Goals:**
- Autenticação de usuários, controle de permissões ou publicação pública em nuvem (uso estritamente local e pessoal).
- Substituição do script CLI agendado (`main.py`), que continua operando para a rotina diária.
- Raspagem de sites com bloqueios ou desafios anti-bot (LinkedIn, Indeed).

## Decisions

### 1. Streamlit como framework de interface
- **Escolha:** Utilizar Streamlit para construir `app.py`.
- **Racional:** Permite construir uma interface reativa, limpa e com tabelas interativas escrevendo 100% em Python, sem necessidade de servidores Node, HTML, CSS ou frameworks JavaScript.
- **Alternativas consideradas:**
  - *FastAPI + Jinja/HTML/Bootstrap:* Exigiria gerenciar rotas de API, templates HTML e JavaScript para os filtros dinâmicos.
  - *Tkinter/CustomTkinter:* Mais complexo para renderizar tabelas ricas com links clicáveis e menos ergonômico.

### 2. Taxonomia declarativa em `config/categorias.yaml`
- **Escolha:** Estruturar as macro-áreas e suas subcategorias em formato YAML desacoplado do código.
- **Racional:** Facilita adicionar novas áreas, cargos ou sinônimos sem modificar o código-fonte da aplicação.
- **Estrutura:**
  ```yaml
  macro_areas:
    tecnologia_dados:
      nome: "Tecnologia & Dados"
      subcategorias:
        banco_dados:
          nome: "Banco de Dados & DBA"
          termos_busca: ["banco de dados", "dba", "administrador de dados"]
        analise_dados:
          nome: "Análise de Dados & BI"
          termos_busca: ["analista de dados", "business intelligence", "power bi"]
    logistica_suprimentos:
      nome: "Logística & Suprimentos"
      subcategorias:
        estoque:
          nome: "Almoxarifado & Estoque"
          termos_busca: ["almoxarife", "estoquista", "auxiliar de estoque"]
  ```

### 3. Módulo de serviço sob demanda (`src/services/search_service.py`)
- **Escolha:** Encapsular a lógica de disparo dos coletores sob demanda em uma classe `SearchService` independente da UI.
- **Racional:** Permite testar a lógica de busca e integração via testes unitários (`pytest`) sem depender do runtime do Streamlit.

### 4. Proteção da cota da Adzuna
- **Escolha:** Checkbox da Adzuna desmarcado por padrão com aviso visual (`⚠️ Consome 1 chamada da sua cota de teste`). Gupy ativada por padrão como fonte aberta.
- **Racional:** Evita consumo acidental das 25 chamadas do plano gratuito durante buscas experimentais para amigos.

## Risks / Trade-offs

- **[Streamlit script rerun]** Streamlit reexecuta o script a cada interação de filtro → **Mitigação:** Utilizar `@st.cache_data(ttl=60)` para carregar a taxonomia e ler o banco SQLite, com botão de "Atualizar Dados" para limpar o cache.
- **[Tempo de resposta na busca sob demanda]** Chamar APIs externas pode levar de 3 a 8 segundos → **Mitigação:** Utilizar `st.spinner("Buscando oportunidades...")` e exibir feedback claro de quantidade de vagas adicionadas.
- **[Vagas sem links diretos de candidatura]** Algumas vagas trazem apenas o link original → **Mitigação:** Tratar a coluna de URL na tabela do Streamlit exibindo link clicável padronizado (`[Candidatar-se](url)`).

## Migration Plan

1. Adicionar `streamlit>=1.32.0` ao arquivo `requirements.txt`.
2. Executar instalação no ambiente virtual: `.\.venv\Scripts\pip install -r requirements.txt`.
3. Para iniciar a interface: `.\.venv\Scripts\streamlit run app.py`.
