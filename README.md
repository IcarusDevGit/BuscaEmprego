# BuscaEmprego

Automação pessoal de busca, triagem, análise de compatibilidade por IA e exploração de vagas de emprego e projetos freelance.

## Arquitetura (AWS Free Plan + Neon PostgreSQL)

- **Agendamento & Coleta Diária na Nuvem (`src/lambda_handler.py` + `template.yaml`):**
  - **Amazon EventBridge Scheduler** (`ScheduleV2`) dispara diariamente a **AWS Lambda** (`python3.12`, pacote enxuto via `requirements-lambda.txt`).
  - Executa em paralelo os pipelines de **Empregos** (fontes sem cota restritiva por padrão: Gupy, GitHub Brasil e Remotive; `Adzuna` e `Google Jobs` desativadas por padrão) e **Freelance** (99Freelas, Freelancer.com, Reddit e Himalayas), descartando vagas expiradas em lote ao final.
  - Credenciais (`DATABASE_URL`) são lidas via **AWS SSM Parameter Store** e logs do CloudWatch têm retenção de **14 dias** para permanecer dentro dos limites gratuitos.
- **Banco de Dados (`src/database.py`):**
  - Quando `DATABASE_URL` está configurada, utiliza **PostgreSQL remoto (Neon)**.
  - Quando ausente (ou com banco SQLite customizado), utiliza **SQLite local (`vagas.db`)** como fallback automático.
- **Uso Local (`app.py` + skill `analisar-vagas`):**
  - O painel Streamlit (`app.py`) e a skill `.agents/skills/analisar-vagas/SKILL.md` conectam ao mesmo banco configurado no `.env`.

---

## Uso Local

1. Crie e ative o ambiente virtual e instale as dependências:
   ```powershell
   .\.venv\Scripts\python -m pip install -r requirements.txt
   ```
2. Copie `.env.example` para `.env` e preencha `DATABASE_URL` (opcional localmente; sem ela, usa `vagas.db`):
   ```powershell
   Copy-Item .env.example .env
   ```
3. (Opcional) Migrar histórico local de `vagas.db` para o Neon:
   ```powershell
   .\.venv\Scripts\python -m scripts.migrate_sqlite_to_postgres --sqlite vagas.db
   ```
4. Abrir o painel Streamlit:
   ```powershell
   .\.venv\Scripts\streamlit run app.py
   ```
5. Executar coleta manual via CLI:
   ```powershell
   .\.venv\Scripts\python main.py --dry-run
   ```

---

## Deploy na AWS (Free Plan com AWS SAM)

> Pré-requisitos: conta AWS no **AWS Free Plan** (sandbox com créditos sem risco de cobrança), **AWS CLI** e **AWS SAM CLI** instalados.

1. Salve a URL do Neon no **AWS SSM Parameter Store** (na sua região selecionada, ex.: `us-east-2`) como **`SecureString`**:
   ```powershell
   aws ssm put-parameter `
     --name "/buscaemprego/database-url" `
     --type "SecureString" `
     --value "postgresql://USUARIO:SENHA@HOST.neon.tech/neondb?sslmode=require" `
     --overwrite `
     --region us-east-2 `
     --profile aws-dev
   ```
2. Gere o pacote Linux `x86_64` compatível com a AWS Lambda usando `uv` (sem precisar de Docker):
   ```powershell
   .\.venv\Scripts\python -m scripts.build_lambda
   ```
   *(Se tiver Docker rodando, também é possível usar `sam build --use-container`.)*
3. Valide e faça o deploy na sua região selecionada (`us-east-2`):
   ```powershell
   sam validate --template-file template.yaml --region us-east-2 --profile aws-dev
   sam deploy --template-file .aws-sam/build/template.yaml --stack-name buscaemprego-aws --resolve-s3 --capabilities CAPABILITY_IAM --region us-east-2 --profile aws-dev
   ```
4. Teste uma execução manual antes de aguardar o agendamento diário:
   ```powershell
   sam remote invoke BuscaEmpregoDailyFunction --stack-name buscaemprego-aws --region us-east-2 --profile aws-dev
   ```
