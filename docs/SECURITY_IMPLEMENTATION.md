# ResolvIQ Security Implementation

## Implemented Controls
1. **Password Hashing**: Argon2id (`argon2-cffi`) with complexity policy (>=12 chars, upper, lower, digit, special char).
2. **JWT Validation**: Validates signature, expiry, `iss` (`JWT_ISSUER`), `aud` (`JWT_AUDIENCE`), `jti`, and token `type`.
3. **Refresh Token Rotation & Reuse Detection**: Tracked in `auth_sessions` using SHA-256 token hashes and `family_id`. Reusing a rotated token revokes the entire token family and writes an `AuditLog` entry.
4. **Redis Login Rate Limiting**: Keyed by client IP and SHA-256 email digest (`LOGIN_RATE_LIMIT_MAX_ATTEMPTS=5`, `LOGIN_RATE_LIMIT_WINDOW_SECONDS=300`), returning `HTTP 429` when exceeded.
5. **Cookie & CSRF Defense**: Refresh tokens use `HttpOnly`, `SameSite=Lax`, `Secure` (in production) cookies, paired with strict `CORS_ORIGINS` and `Origin` header validation on `/auth/refresh` and `/auth/logout`.
6. **Privilege Escalation Guards**:
   - Public `/auth/register` only assigns `CARDHOLDER`.
   - Users cannot modify their own roles (`403`).
   - Administrators cannot deactivate themselves (`400`) or remove `ADMINISTRATOR` from the last active administrator (`400`).
7. **Audit Logging**: All logins, failed logins, logouts, password changes/resets, status changes, role updates, and token reuse events are persisted in `audit_logs` without storing passwords, JWTs, or reset tokens.

## Security Assumptions & Environment Variables
- Replace `JWT_SECRET_KEY` in `.env` with a cryptographically random >=64-character secret before any non-local deployment.
- Set `APP_ENV=production` and `REFRESH_COOKIE_SECURE=true` behind HTTPS in production.
- Replace `InMemoryDevResetDeliveryAdapter` in `app/integrations/notification_delivery.py` with an authenticated SMTP/email provider before production use.
