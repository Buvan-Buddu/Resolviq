# ResolvIQ Architecture

## 1. Architectural Style
ResolvIQ is built as a **modular monolith** with strict separation between the React/TypeScript frontend and the FastAPI/Python backend. Domain capabilities are organized into isolated backend modules (`app/modules/`) while sharing core infrastructure (`app/core/`, `app/database/`).

## 2. System Components

### Frontend (`frontend/`)
- **Framework**: React 19 + TypeScript + Vite 6
- **Styling**: Tailwind CSS v4 (`@tailwindcss/vite`)
- **Routing & State**: React Router v7, TanStack Query v5
- **Forms & Validation**: React Hook Form + Zod
- **Visualization**: Recharts
- **Testing**: Vitest + React Testing Library, Playwright (E2E foundation)

### Backend (`backend/`)
- **Framework**: FastAPI with `/api/v1` versioned routing
- **Persistence**: SQLAlchemy 2 (async via `asyncpg`) + Alembic (sync migrations via `psycopg`) + PostgreSQL 16
- **Caching & Async Jobs**: Redis 7 + Celery worker foundation
- **Security Foundation**: PyJWT (HS256 token issuance/verification) + Argon2id (`argon2-cffi`) password hashing
- **Observability**: Structured JSON logging (`app/core/logging.py`)
- **Testing**: Pytest + `pytest-asyncio` + HTTPX

### Infrastructure (`docker-compose.yml`)
- `postgres`: PostgreSQL 16 Alpine with persistent volume and `pg_isready` healthcheck
- `redis`: Redis 7 Alpine with AOF persistence and `redis-cli ping` healthcheck

## 3. Backend Layering Convention
1. `app/api/v1/` — HTTP route handlers and request/response wiring
2. `app/schemas/` — Pydantic v2 DTOs and validation schemas
3. `app/services/` — Application business logic orchestration
4. `app/repositories/` — Data access and SQLAlchemy query encapsulation
5. `app/models/` — SQLAlchemy ORM models
6. `app/modules/` — Self-contained domain modules (added in Phase 1+)
7. `app/integrations/` — External banking/payment/notification adapters
