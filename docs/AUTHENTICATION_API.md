# ResolvIQ Authentication & User Management API (`/api/v1`)

## Authentication (`/api/v1/auth`)
| Method | Endpoint | Auth | Description |
| :--- | :--- | :--- | :--- |
| `POST` | `/auth/register` | Public | Register a `CARDHOLDER` account + `Cardholder` profile. |
| `POST` | `/auth/login` | Public (Rate-limited) | Authenticate email/password; returns access JWT & sets `HttpOnly` refresh cookie. |
| `POST` | `/auth/refresh` | Refresh Cookie | Rotate refresh token & issue new access JWT; revokes family on reuse. |
| `POST` | `/auth/logout` | Refresh Cookie | Revoke active `AuthSession` and clear refresh cookie. |
| `POST` | `/auth/forgot-password` | Public | Issue single-use hashed reset token (generic response). |
| `POST` | `/auth/reset-password` | Public | Reset password with valid single-use token & revoke active sessions. |
| `GET` | `/auth/me` | Bearer JWT | Return current user profile, roles, permissions, and `cardholder_id`. |
| `PATCH` | `/auth/change-password` | Bearer JWT | Verify current password, update hash, and revoke active sessions. |

## User Profile (`/api/v1/users`)
| Method | Endpoint | Permission | Description |
| :--- | :--- | :--- | :--- |
| `GET` | `/users/me` | `profile:read_own` | Get current user profile. |
| `PATCH` | `/users/me` | `profile:update_own` | Update own `full_name`. |

## Administration (`/api/v1/admin`)
| Method | Endpoint | Permission | Description |
| :--- | :--- | :--- | :--- |
| `GET` | `/admin/users` | `users:manage` | List all users. |
| `GET` | `/admin/users/{user_id}` | `users:manage` | Get user details by ID. |
| `PATCH` | `/admin/users/{user_id}/status` | `users:manage` | Activate or deactivate a user account. |
| `PUT` | `/admin/users/{user_id}/roles` | `roles:manage` | Assign roles to another user. |
