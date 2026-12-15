# ResolvIQ — Environment Configuration

## Templates
- **Local Development**: `.env.example` (copy to `.env` for local runs).
- **Production**: `.env.production.example` (supply real secrets via secret manager; never commit `.env.production`).

## Key Variables
| Variable | Development | Production | Notes |
| :--- | :--- | :--- | :--- |
| `APP_ENV` | `development` | `production` | Disables OpenAPI/Swagger when `production` and `DEBUG=false` |
| `DEBUG` | `true` | `false` | Disables SQLAlchemy `echo` and debug tracebacks |
| `REFRESH_COOKIE_SECURE` | `false` | `true` | Requires HTTPS in production |
| `JWT_SECRET_KEY` | dev placeholder | 64-char random secret | Used for HS256 JWT signing |
| `WRITE_OFF_APPROVAL_THRESHOLD` | `100.00` | configurable | Amount threshold requiring supervisor approval |
| `CARD_MANAGEMENT_MODE` | `simulated` | `simulated` | Explicit mock adapter flag until live integration |
| `CARD_NETWORK_MODE` | `simulated` | `simulated` | Explicit mock adapter flag until live integration |
| `NOTIFICATION_EMAIL_MODE` | `simulated` | `simulated` | Explicit mock adapter flag until SMTP/provider configured |
| `NOTIFICATION_SMS_MODE` | `simulated` | `simulated` | Explicit mock adapter flag until SMS gateway configured |
