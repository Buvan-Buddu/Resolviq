# ResolvIQ Implementation Roadmap

## Phase 0: Project Foundation & Environment Setup (Current)
- [x] Root workspace structure, `.env.example`, `.gitignore`, `docker-compose.yml`
- [x] FastAPI modular monolith skeleton, health check, logging, security & Celery foundations
- [x] React + TypeScript + Vite + Tailwind CSS shell, routing, API client, test foundations
- [x] Architecture and roadmap documentation

## Phase 1: Core Identity, Auth & Database Schema (Planned — Awaiting Approval)
- [ ] User, Role, and AuditLog SQLAlchemy models + initial Alembic migration
- [ ] Auth endpoints (register, login, token refresh, current user) using Argon2 & JWT
- [ ] Frontend login/session flow and protected route guards

## Phase 2: Dispute Intake & Case Management (Planned)
- [ ] Dispute, Transaction, and Evidence models and repositories
- [ ] Dispute intake API & React Hook Form + Zod intake workflow
- [ ] Case queue, status transitions, and SLA tracking

## Phase 3: Workflows, Async Processing & Analytics (Planned)
- [ ] Celery background tasks (notifications, SLA escalations, report exports)
- [ ] Recharts operational dashboards and audit trail views
- [ ] End-to-end Playwright test coverage
