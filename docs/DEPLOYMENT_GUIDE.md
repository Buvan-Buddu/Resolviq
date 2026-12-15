# ResolvIQ — Production Deployment Guide

## 1. Overview
ResolvIQ is packaged as a modular monolith with containerized services defined in `docker-compose.prod.yml`:
- `postgres` (`postgres:16-alpine`)
- `redis` (`redis:7-alpine`)
- `backend` (`backend/Dockerfile`, Uvicorn with 4 workers)
- `celery_worker` (`celery -A app.core.celery_app worker`)
- `celery_beat` (`celery -A app.core.celery_app beat`)
- `frontend` (`frontend/Dockerfile`, Vite production build served by Nginx)

## 2. Pre-Deployment Steps
1. Copy `.env.production.example` to `.env.production` and inject production secrets (strong `JWT_SECRET_KEY`, `POSTGRES_PASSWORD`, HTTPS `CORS_ORIGINS`, `REFRESH_COOKIE_SECURE=true`).
2. Build and start infrastructure:
   ```bash
   docker compose -f docker-compose.prod.yml --env-file .env.production up -d postgres redis
   ```
3. Run Alembic migrations and seed reference data:
   ```bash
   docker compose -f docker-compose.prod.yml --env-file .env.production run --rm backend alembic upgrade head
   docker compose -f docker-compose.prod.yml --env-file .env.production run --rm backend python -m app.database.seed
   ```
4. Bootstrap the first Administrator via CLI with operator-supplied credentials.
5. Start application, worker, beat, and frontend services:
   ```bash
   docker compose -f docker-compose.prod.yml --env-file .env.production up -d
   ```

## 3. Backup & Recovery
- **PostgreSQL**: Schedule `pg_dump -Fc` snapshots to encrypted off-host storage; test restores periodically against staging.
- **Redis**: AOF persistence (`--appendonly yes`) is enabled for broker/rate-limit resilience.
- **Evidence Files**: When moving beyond local development, replace `LocalEvidenceStorageAdapter` with an object-storage adapter (e.g., S3/GCS) with server-side encryption.
