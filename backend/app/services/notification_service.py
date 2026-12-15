from __future__ import annotations

import uuid
from datetime import datetime, timezone

from fastapi import HTTPException, status
from sqlalchemy import func, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.integrations.notification_channels import (
    EmailDeliveryAdapter,
    RecoverableDeliveryError,
    SMSDeliveryAdapter,
    get_email_adapter,
    get_sms_adapter,
)
from app.models.enums import (
    NotificationCategory,
    NotificationChannel,
    NotificationDeliveryStatus,
    NotificationType,
)
from app.models.notification import Notification, NotificationPreference
from app.models.user import User

PROTECTED_CATEGORIES: frozenset[NotificationCategory] = frozenset(
    {NotificationCategory.SECURITY, NotificationCategory.FINANCIAL}
)

_TYPE_TO_CATEGORY: dict[NotificationType, NotificationCategory] = {
    NotificationType.DISPUTE_SUBMITTED: NotificationCategory.DISPUTE,
    NotificationType.DISPUTE_STATUS_CHANGED: NotificationCategory.DISPUTE,
    NotificationType.INFO_REQUESTED: NotificationCategory.DISPUTE,
    NotificationType.DISPUTE_RESOLVED: NotificationCategory.DISPUTE,
    NotificationType.DISPUTE_CLOSED: NotificationCategory.DISPUTE,
    NotificationType.CASE_ASSIGNED: NotificationCategory.DISPUTE,
    NotificationType.CASE_REASSIGNED: NotificationCategory.DISPUTE,
    NotificationType.NEW_CARDHOLDER_RESPONSE: NotificationCategory.DISPUTE,
    NotificationType.MERCHANT_RESPONSE_RECEIVED: NotificationCategory.DISPUTE,
    NotificationType.SLA_WARNING: NotificationCategory.SLA,
    NotificationType.SLA_BREACH: NotificationCategory.SLA,
    NotificationType.PROVISIONAL_CREDIT_REQUESTED: NotificationCategory.FINANCIAL,
    NotificationType.PROVISIONAL_CREDIT_POSTED: NotificationCategory.FINANCIAL,
    NotificationType.PROVISIONAL_CREDIT_FAILED: NotificationCategory.FINANCIAL,
    NotificationType.PROVISIONAL_CREDIT_REVERSED: NotificationCategory.FINANCIAL,
    NotificationType.APPROVAL_REQUIRED: NotificationCategory.APPROVAL,
    NotificationType.APPROVAL_DECISION: NotificationCategory.APPROVAL,
    NotificationType.APPROVAL_PROCESSING_FAILED: NotificationCategory.APPROVAL,
    NotificationType.OPERATIONAL_ALERT: NotificationCategory.SYSTEM,
    NotificationType.SECURITY_ALERT: NotificationCategory.SECURITY,
}


def infer_category(notification_type: NotificationType) -> NotificationCategory:
    return _TYPE_TO_CATEGORY.get(notification_type, NotificationCategory.DISPUTE)


def infer_title(notification_type: NotificationType) -> str:
    return notification_type.value.replace("_", " ").title()


async def get_or_create_preferences(
    db: AsyncSession, user_id: uuid.UUID
) -> NotificationPreference:
    res = await db.execute(
        select(NotificationPreference).where(NotificationPreference.user_id == user_id)
    )
    pref = res.scalar_one_or_none()
    if pref is None:
        pref = NotificationPreference(
            user_id=user_id,
            in_app_enabled=True,
            email_enabled=False,
            sms_enabled=False,
            category_preferences={cat.value: True for cat in NotificationCategory},
        )
        db.add(pref)
        await db.flush()
    return pref


async def update_preferences(
    db: AsyncSession,
    user_id: uuid.UUID,
    *,
    in_app_enabled: bool | None = None,
    email_enabled: bool | None = None,
    sms_enabled: bool | None = None,
    category_preferences: dict[str, bool] | None = None,
) -> NotificationPreference:
    pref = await get_or_create_preferences(db, user_id)
    if in_app_enabled is not None:
        pref.in_app_enabled = in_app_enabled
    if email_enabled is not None:
        pref.email_enabled = email_enabled
    if sms_enabled is not None:
        pref.sms_enabled = sms_enabled
    if category_preferences is not None:
        merged = dict(pref.category_preferences or {})
        valid_keys = {c.value for c in NotificationCategory}
        for k, v in category_preferences.items():
            if k in valid_keys:
                merged[k] = bool(v)
        # Critical security and financial alerts cannot be disabled.
        for protected in PROTECTED_CATEGORIES:
            merged[protected.value] = True
        pref.category_preferences = merged
    await db.flush()
    return pref


def is_category_allowed(
    pref: NotificationPreference | None, category: NotificationCategory
) -> bool:
    if category in PROTECTED_CATEGORIES:
        return True
    if pref is None:
        return True
    if not pref.in_app_enabled:
        return False
    cat_map = pref.category_preferences or {}
    return bool(cat_map.get(category.value, True))


async def create_in_app_notification(
    db: AsyncSession,
    *,
    recipient_id: uuid.UUID,
    dispute_id: uuid.UUID | None,
    notification_type: NotificationType,
    message: str,
    title: str | None = None,
    category: NotificationCategory | None = None,
    action_url: str | None = None,
    idempotency_key: str | None = None,
    channel: NotificationChannel = NotificationChannel.IN_APP,
    respect_preferences: bool = False,
) -> Notification | None:
    """Persist a notification record with optional idempotency & preference enforcement.

    Returns the existing notification if ``idempotency_key`` already exists.
    Returns ``None`` only when ``respect_preferences=True`` and the user opted
    out of a non-protected category.
    """
    if idempotency_key:
        existing = await db.execute(
            select(Notification).where(Notification.idempotency_key == idempotency_key)
        )
        found = existing.scalar_one_or_none()
        if found is not None:
            return found

    resolved_category = category or infer_category(notification_type)
    if respect_preferences:
        pref = await get_or_create_preferences(db, recipient_id)
        if not is_category_allowed(pref, resolved_category):
            return None

    resolved_title = title or infer_title(notification_type)
    resolved_url = action_url
    if resolved_url is None and dispute_id is not None:
        resolved_url = f"/disputes/{dispute_id}"

    status_val = (
        NotificationDeliveryStatus.DELIVERED
        if channel == NotificationChannel.IN_APP
        else NotificationDeliveryStatus.PENDING
    )

    notif = Notification(
        recipient_id=recipient_id,
        dispute_id=dispute_id,
        notification_type=notification_type,
        category=resolved_category,
        channel=channel,
        title=resolved_title,
        message=message,
        action_url=resolved_url,
        idempotency_key=idempotency_key,
        delivery_status=status_val,
        delivery_attempts=1 if channel == NotificationChannel.IN_APP else 0,
    )
    db.add(notif)
    await db.flush()
    return notif


async def list_user_notifications(
    db: AsyncSession,
    *,
    user_id: uuid.UUID,
    category: NotificationCategory | None = None,
    unread_only: bool = False,
    page: int = 1,
    page_size: int = 20,
) -> tuple[list[Notification], int, int]:
    base_filter = [Notification.recipient_id == user_id]
    if category is not None:
        base_filter.append(Notification.category == category)
    if unread_only:
        base_filter.append(Notification.read_at.is_(None))

    total_res = await db.execute(select(func.count(Notification.id)).where(*base_filter))
    total = int(total_res.scalar_one() or 0)

    unread_res = await db.execute(
        select(func.count(Notification.id)).where(
            Notification.recipient_id == user_id,
            Notification.read_at.is_(None),
        )
    )
    unread_count = int(unread_res.scalar_one() or 0)

    offset = max(page - 1, 0) * page_size
    rows = await db.execute(
        select(Notification)
        .where(*base_filter)
        .order_by(Notification.created_at.desc())
        .offset(offset)
        .limit(page_size)
    )
    return list(rows.scalars().all()), total, unread_count


async def mark_notification_read(
    db: AsyncSession,
    *,
    user_id: uuid.UUID,
    notification_id: uuid.UUID,
) -> Notification:
    res = await db.execute(
        select(Notification).where(Notification.id == notification_id)
    )
    notif = res.scalar_one_or_none()
    if notif is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Notification not found")
    if notif.recipient_id != user_id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You are not authorized to access this notification",
        )
    if notif.read_at is None:
        notif.read_at = datetime.now(timezone.utc)
        notif.delivery_status = NotificationDeliveryStatus.READ
        await db.flush()
    return notif


async def mark_all_notifications_read(
    db: AsyncSession,
    *,
    user_id: uuid.UUID,
) -> int:
    now = datetime.now(timezone.utc)
    res = await db.execute(
        update(Notification)
        .where(
            Notification.recipient_id == user_id,
            Notification.read_at.is_(None),
        )
        .values(
            read_at=now,
            delivery_status=NotificationDeliveryStatus.READ,
        )
    )
    await db.flush()
    return int(res.rowcount or 0)


async def deliver_notification(
    db: AsyncSession,
    *,
    notification_id: uuid.UUID,
    email_adapter: EmailDeliveryAdapter | None = None,
    sms_adapter: SMSDeliveryAdapter | None = None,
) -> Notification:
    """Deliver a notification via its configured channel (idempotent)."""
    res = await db.execute(
        select(Notification).where(Notification.id == notification_id)
    )
    notif = res.scalar_one_or_none()
    if notif is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Notification not found")

    # Already delivered or read — idempotent no-op
    if notif.delivery_status in {
        NotificationDeliveryStatus.DELIVERED,
        NotificationDeliveryStatus.SENT,
        NotificationDeliveryStatus.READ,
    }:
        return notif

    notif.delivery_attempts += 1

    if notif.channel == NotificationChannel.IN_APP:
        notif.delivery_status = NotificationDeliveryStatus.DELIVERED
        notif.last_error = None
        await db.flush()
        return notif

    user_res = await db.execute(select(User).where(User.id == notif.recipient_id))
    recipient = user_res.scalar_one_or_none()
    recipient_email = recipient.email if recipient else "unknown@resolviq.local"

    if notif.channel == NotificationChannel.EMAIL:
        adapter = email_adapter or get_email_adapter()
        result = adapter.send_email(
            recipient_email=recipient_email,
            subject=notif.title,
            body=notif.message,
            idempotency_key=notif.idempotency_key or str(notif.id),
        )
    else:
        adapter_sms = sms_adapter or get_sms_adapter()
        result = adapter_sms.send_sms(
            recipient_identifier=str(notif.recipient_id),
            message=notif.message,
            idempotency_key=notif.idempotency_key or str(notif.id),
        )

    if result.success:
        notif.delivery_status = NotificationDeliveryStatus.SENT
        notif.last_error = None
        await db.flush()
        return notif

    notif.last_error = result.error_message or "Delivery failed"
    if result.recoverable:
        await db.flush()
        raise RecoverableDeliveryError(notif.last_error)

    notif.delivery_status = NotificationDeliveryStatus.FAILED
    await db.flush()
    return notif
