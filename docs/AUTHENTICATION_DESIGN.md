# ResolvIQ Authentication Design

## 1. Architecture Overview
ResolvIQ uses a dual-token authentication model designed for banking applications:
- **Short-lived Access JWT** (`15 minutes`, HS256, claims: `sub`, `iss`, `aud`, `jti`, `iat`, `exp`, `type="access"`, `roles`): held **only in memory** on the React frontend (`setAccessToken`), never stored in `localStorage` or `sessionStorage`.
- **Rotating Refresh Token** (`7 days`, HS256, claims: `sub`, `iss`, `aud`, `jti`, `family_id`, `iat`, `exp`, `type="refresh"`): delivered in an `HttpOnly`, `SameSite=Lax`, `Secure` (in production) cookie scoped to `/api/v1/auth`.

## 2. Authentication Flow

```mermaid
sequenceDiagram
    participant U as React Frontend
    participant A as FastAPI (/api/v1/auth)
    participant R as Redis Rate Limiter
    participant P as PostgreSQL

    U->>A: POST /login (email, password)
    A->>R: Check login attempt counter (IP + email hash)
    A->>P: Verify user & Argon2id hash
    A->>P: Insert AuthSession (family_id, token_id, sha256(token))
    A->>P: Insert AuditLog (LOGIN_SUCCESS)
    A-->>U: 200 OK { access_token, user } + Set-Cookie (HttpOnly refresh)
```

## 3. Token Lifecycle & Reuse Detection

```mermaid
stateDiagram-v2
    [*] --> Issued: Login creates family_id + AuthSession
    Issued --> Rotated: POST /refresh (marks old revoked, issues new jti)
    Rotated --> RevokedFamily: Reuse of old token detected -> revokes entire family_id
    Issued --> LoggedOut: POST /logout (is_revoked=true)
    Issued --> Expired: expires_at <= now()
```

## 4. Password Reset & Bootstrap
- **Password Reset**: `POST /forgot-password` creates a SHA-256 hashed, single-use, 30-minute `PasswordResetToken` and dispatches it via `PasswordResetDeliveryAdapter` (`InMemoryDevResetDeliveryAdapter` in dev/test).
- **First Administrator Bootstrap**: No hardcoded admin passwords exist. Operators run:
  ```bash
  cd backend && .venv/bin/python -m app.database.bootstrap_admin --email admin@resolviq.local --full-name "System Admin"
  ```
  The command aborts if any `ADMINISTRATOR` account already exists.
