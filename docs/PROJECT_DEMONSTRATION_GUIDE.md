# ResolvIQ — Project Demonstration Guide

## 1. Starting the Stack Locally
1. Start PostgreSQL 16 and Redis 7:
   ```bash
   docker compose up -d
   ```
2. Apply migrations and seed reference data:
   ```bash
   cd backend
   source .venv/bin/activate
   alembic upgrade head
   python -m app.database.seed
   ```
3. Start FastAPI, Celery Worker, and Celery Beat (in separate terminals):
   ```bash
   uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
   celery -A app.core.celery_app worker --loglevel=info
   celery -A app.core.celery_app beat --loglevel=info
   ```
4. Start the Vite frontend:
   ```bash
   cd frontend
   npm run dev
   ```

## 2. Setting Up Demonstration Accounts (Without Hardcoded Passwords)
- **Public Cardholder Account**: Register directly at `http://localhost:5173/register`.
- **Internal Staff / E2E Demo Accounts**: Supply a temporary demo password via `E2E_TEST_PASSWORD` when running the non-production seed script:
  ```bash
  cd backend
  E2E_TEST_PASSWORD="<your-local-demo-password>" .venv/bin/python -m scripts.seed_e2e
  ```
  This creates isolated local accounts (refused if `APP_ENV=production`):
  - Cardholder: `e2e_ch@resolviq.com`
  - Analyst: `e2e_an@resolviq.com`
  - Supervisor: `e2e_sup@resolviq.com`
  - Operations Manager: `e2e_ops@resolviq.com`
- **First Administrator**: Bootstrap via the documented CLI command with operator-supplied credentials.

## 3. Recommended Demonstration Flow
1. **Cardholder Portal**: Sign in as Cardholder -> view cards & transactions -> raise a dispute with evidence upload -> inspect Notification Center.
2. **Analyst Workspace**: Sign in as Analyst -> open Case Queue -> open Investigation Workspace -> add an internal note & review SLA status.
3. **Supervisor Workspace**: Sign in as Supervisor -> review pending write-off approval (`APR-E2E-001`) and team workload.
4. **Operations & Analytics**: Sign in as Operations Manager -> view Analytics charts -> preview a report and export a sanitized CSV -> inspect Audit Logs.
