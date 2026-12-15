# ResolvIQ

Enterprise-grade banking dispute resolution and case management platform built as a modular monolith.

## Project Structure

```text
.
├── backend/            # FastAPI, SQLAlchemy 2, Alembic, Celery, Pytest
├── frontend/           # React, TypeScript, Vite, Tailwind CSS, TanStack Query, Vitest, Playwright
├── docs/               # Architecture, development log, and implementation roadmap
├── docker-compose.yml  # PostgreSQL 16 and Redis 7 infrastructure
├── .env.example        # Environment variable template
└── .gitignore
```

## Prerequisites

- **Node.js** >= 20 (tested on v24.18.0) & **npm**
- **Python** >= 3.11 (tested on 3.14.6)
- **Docker** & **Docker Compose**

## Quick Start

### 1. Environment Variables

```bash
cp .env.example .env
```

### 2. Start & Stop Infrastructure (PostgreSQL & Redis)

```bash
docker compose up -d
# Stop infrastructure without deleting volumes:
docker compose down
```

### 3. Database Migrations & Seed Data

```bash
cd backend
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
alembic upgrade head
python -m app.database.seed
```

### 4. Start Backend (FastAPI), Celery Worker & Celery Beat

```bash
cd backend
source .venv/bin/activate
uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
# In separate terminals:
celery -A app.core.celery_app worker --loglevel=info
celery -A app.core.celery_app beat --loglevel=info
```

API docs will be available at `http://localhost:8000/docs` and health check at `http://localhost:8000/api/v1/health`.

### 5. Start Frontend (React + Vite)

```bash
cd frontend
npm install
npm run dev
```

Frontend will be available at `http://localhost:5173`.

## Documentation

- [Architecture](docs/ARCHITECTURE.md)
- [Development Log](docs/DEVELOPMENT_LOG.md)
- [Implementation Roadmap](docs/IMPLEMENTATION_ROADMAP.md)
- [Final Project Status](docs/FINAL_PROJECT_STATUS.md)
- [Deployment Guide](docs/DEPLOYMENT_GUIDE.md)
- [Final Release Checklist](docs/FINAL_RELEASE_CHECKLIST.md)
- [Project Demonstration Guide](docs/PROJECT_DEMONSTRATION_GUIDE.md)
