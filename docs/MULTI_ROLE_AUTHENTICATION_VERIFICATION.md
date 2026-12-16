# ResolvIQ — Multi-Role Authentication Verification

## 1. Five Canonical Role Definitions
Verified identical across `backend/app/models/enums.py` (`RoleCode`), PostgreSQL `roles` table, `backend/app/core/rbac.py`, `frontend/src/types/auth.ts`, `frontend/src/routes/AppRouter.tsx`, and `frontend/src/layouts/AppLayout.tsx`:

1. `CARDHOLDER`
2. `DISPUTE_ANALYST`
3. `DISPUTE_SUPERVISOR`
4. `OPERATIONS_MANAGER`
5. `ADMINISTRATOR`

## 2. Role-to-Dashboard & Route Mapping

| Role | Default Route | Workspace Heading | Authorized Frontend Routes | Key Backend Permissions |
| :--- | :--- | :--- | :--- | :--- |
| `CARDHOLDER` | `/cardholder` | `Welcome, <name>` | `/cardholder`, `/cardholder/cards*`, `/cardholder/transactions*`, `/cardholder/disputes*`, `/notifications`, `/profile` | `profile:read_own`, `cards:read_own`, `transactions:read_own`, `disputes:read_own`, `disputes:create_own` |
| `DISPUTE_ANALYST` | `/analyst` | `Analyst Dashboard` | `/analyst`, `/analyst/cases*`, `/analyst/unassigned`, `/notifications`, `/profile` | `cases:read_assigned`, `cases:investigate`, `cases:add_notes`, `cases:perform_actions`, `network:submit_chargeback`, `credits:request` |
| `DISPUTE_SUPERVISOR` | `/supervisor` | `Supervisor Workspace` | `/supervisor`, `/supervisor/workload`, `/analyst*`, `/audit-logs`, `/notifications`, `/profile` | `queues:read`, `cases:read_team`, `cases:reassign`, `approvals:review`, `sla:escalate` |
| `OPERATIONS_MANAGER` | `/operations` | `Operations Management Dashboard` | `/operations`, `/operations/reconciliation`, `/analytics`, `/reports`, `/audit-logs`, `/notifications`, `/profile` | `reports:read_operational`, `metrics:read_org`, `management:operate`, `reconciliation:read` |
| `ADMINISTRATOR` | `/admin` | `Administration Console` | `/admin`, `/analyst*`, `/supervisor*`, `/operations*`, `/analytics`, `/reports`, `/audit-logs`, `/notifications`, `/profile` | `users:manage`, `roles:manage`, `config:manage`, plus operational/team permissions |

## 3. Public Registration & Staff Account Creation
- **Public Registration (`/register`, `POST /api/v1/auth/register`)**: Strictly `CARDHOLDER`-only. Extra role fields are ignored/rejected; duplicate emails return `409 Conflict`.
- **Staff & Admin Provisioning**:
  - First Administrator: `python -m app.database.bootstrap_admin` (CLI with operator-supplied credentials; refuses repeated unauthorized bootstrap).
  - Subsequent Staff Accounts: Provisioned/assigned by an authenticated `ADMINISTRATOR` via `PUT /api/v1/admin/users/{user_id}/roles` (`AdminDashboardPage` -> User & Role Management).
  - Isolated E2E Test Accounts: `E2E_TEST_PASSWORD="<local-password>" .venv/bin/python -m scripts.seed_e2e` (refuses execution when `APP_ENV=production`).

## 4. Login, Session & Multi-Role Handling
- **Common Login (`/login`)**: Email + password form without any role selector.
- **Session Lifecycle**: `POST /api/v1/auth/login` sets an `HttpOnly`, `SameSite` refresh cookie and returns a short-lived access JWT in memory (no `localStorage` tokens). Browser refresh calls `POST /api/v1/auth/refresh` to rotate tokens and restore authoritative roles. Already-authenticated visitors to `/login` are redirected to `getDefaultRouteForRoles(user.roles)`.
- **Multi-Role Accounts**: Supported via `user_roles`; `getDefaultRouteForRoles` picks a deterministic primary dashboard, while `AppLayout.tsx` renders deduplicated links for all authorized workspaces without elevating backend permissions.

## 5. Verification Results (Latest Runs)

| Suite / Check | Result | Exact Details |
| :--- | :--- | :--- |
| **Backend Pytest** (`pytest -v`) | **PASS** | `44 passed, 0 failed, 0 skipped` (`15.63s`), including `test_multi_role_auth.py` (`6 passed`) |
| **Frontend Vitest** (`npm test`) | **PASS** | `7 test files passed (7), 27 tests passed (27), 0 failed` (`1.78s`), including all 5 role login redirects |
| **TypeScript & Production Build** | **PASS** | `tsc -b && vite build` (`0` errors, `1.24s`) |
| **Playwright Browser E2E** (`npm run test:e2e`) | **PASS** | `11 passed, 0 failed` (`3.1s`) across all 5 roles, full workflows, session reload on `/admin`, unauthenticated `/login` redirects, and cross-role `/access-denied` guards |
| **Live Health & DB Roles** | **PASS** | `GET /api/v1/health` -> `HTTP 200` (`database: connected`, `redis: connected`); all 5 roles verified in `roles` table |

## 6. Remaining Limitations
- External banking, card network, email, and SMS integrations remain simulated via mock adapters.
- `AdminDashboardPage` displays Reason Code and SLA configurations read-only (`GET /api/v1/admin/reason-codes`, `GET /api/v1/admin/sla-configs`); inline editing of reason-code/SLA rules can be added later if needed.
