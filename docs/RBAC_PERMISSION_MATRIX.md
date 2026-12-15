# ResolvIQ RBAC Permission Matrix

All authorization rules are enforced on the FastAPI backend via `app/core/rbac.py` (`get_current_user`, `require_authenticated_user`, `require_roles`, `require_permissions`, `ensure_cardholder_ownership`).

| Role | Permissions | Access Scope |
| :--- | :--- | :--- |
| **CARDHOLDER** | `profile:read_own`, `profile:update_own`, `cards:read_own`, `transactions:read_own`, `disputes:read_own`, `disputes:create_own` | Own profile, cards, transactions, and disputes only (`ensure_cardholder_ownership`). |
| **DISPUTE_ANALYST** | `profile:read_own`, `profile:update_own`, `cases:read_assigned`, `cases:note_add`, `cases:operate` | Assigned cases & case operations; no admin/user-management privileges. |
| **DISPUTE_SUPERVISOR** | `profile:read_own`, `profile:update_own`, `queues:read`, `cases:read_team`, `cases:reassign`, `approvals:review` | Team queues, reassignments, and approval reviews. |
| **OPERATIONS_MANAGER** | `profile:read_own`, `profile:update_own`, `reports:read_operational`, `metrics:read_org`, `management:operate` | Organization-level metrics and operational reporting. |
| **ADMINISTRATOR** | `profile:read_own`, `profile:update_own`, `users:manage`, `roles:manage`, `config:manage`, `admin:operate` | Internal user/role management and system configuration. Cannot self-demote or self-deactivate. |
