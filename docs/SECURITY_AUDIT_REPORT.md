# ResolvIQ — Security Audit Report

## 1. Authentication & Token Security — PASS
- Passwords hashed with Argon2id (`passlib`/`argon2-cffi`); plaintext passwords are never stored or logged.
- Short-lived Access JWTs (`HS256`, validated `iss`, `aud`, `exp`, `jti`).
- Refresh tokens stored as hashes in `auth_sessions`, transported via `HttpOnly` `SameSite` cookies (no `localStorage` token storage), with rotation and reuse-detection family revocation.
- Redis-backed login rate limiting (`LOGIN_RATE_LIMIT_MAX_ATTEMPTS=5` / `300s`).
- Single-use expiring `password_reset_tokens` stored hashed.

## 2. Authorization & RBAC — PASS
- Five roles (`CARDHOLDER`, `DISPUTE_ANALYST`, `DISPUTE_SUPERVISOR`, `OPERATIONS_MANAGER`, `ADMINISTRATOR`) enforced server-side via `require_roles` and `require_permissions`.
- Cardholder object-level ownership enforced on cards, transactions, disputes, evidence, and notifications.
- Analyst self-approval of write-offs blocked (`403`).
- Horizontal and vertical privilege escalation verified via automated tests.

## 3. API, Data, Financial & CSV Security — PASS
- `SecurityHeadersMiddleware` sets `X-Content-Type-Options: nosniff`, `X-Frame-Options: DENY`, `Referrer-Policy: strict-origin-when-cross-origin`, and `Cache-Control: no-store` on `/api/v1/*`.
- SQLAlchemy parameterized queries prevent SQL injection (`test_security_headers_and_injection_guards`).
- No full PAN or CVV stored anywhere (`cards` stores `masked_pan` + `last_four` only).
- Financial ledger (`credit_ledgers`) is append-only; amounts use `Decimal` / `NUMERIC(18,2)`.
- CSV exports escape `=`, `+`, `-`, `@`, `\t`, `\r`, mask PAN-like sequences, and record `REPORT_EXPORTED` in `audit_logs`.

*Note: This is an internal engineering security audit and automated test verification, not a third-party penetration test or formal compliance certification.*
