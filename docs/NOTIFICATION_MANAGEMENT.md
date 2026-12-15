# ResolvIQ — Notification Management

## Overview
Phase 7 introduces a unified, PostgreSQL-backed notification management system (`notifications` and `notification_preferences` tables) with idempotent event creation, ownership enforcement, category filtering, read/unread tracking, and user channel/category preferences.

## Database Schema Changes
Migration `fc3d1012464f_phase7_notifications_and_preferences.py`:
- Extended `notifications`: `category`, `channel`, `title`, `action_url`, `idempotency_key` (unique), `delivery_attempts`, `last_error`.
- Added `notification_preferences`: `user_id` (unique FK -> `users.id`), `in_app_enabled`, `email_enabled`, `sms_enabled`, `category_preferences` (JSONB).
- Extended `notification_type_enum` with dispute, financial, SLA, approval, operational, and security event types.

## Protected Categories
Critical categories (`SECURITY`, `FINANCIAL`) cannot be disabled by user preferences (`PROTECTED_CATEGORIES` in `backend/app/services/notification_service.py`).

## API Endpoints (`/api/v1/notifications`)
- `GET /notifications` — List authenticated user's notifications (`category`, `unread_only`, `page`, `page_size`).
- `PATCH /notifications/{notification_id}/read` — Mark a notification read (owner-only; 403 otherwise).
- `POST /notifications/mark-all-read` — Mark all unread notifications for the authenticated user as read.
- `GET /notifications/preferences` — Retrieve or initialize user preferences.
- `PATCH /notifications/preferences` — Update preferences while keeping `SECURITY` and `FINANCIAL` enabled.
