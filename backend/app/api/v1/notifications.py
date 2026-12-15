import uuid

from fastapi import APIRouter, Depends, Query
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.rbac import AuthenticatedPrincipal, require_authenticated_user
from app.database.session import get_db
from app.models.enums import NotificationCategory
from app.schemas.notification import (
    MarkAllReadResponse,
    NotificationListResponse,
    NotificationOut,
    NotificationPreferenceOut,
    NotificationPreferenceUpdate,
)
from app.services.notification_service import (
    get_or_create_preferences,
    list_user_notifications,
    mark_all_notifications_read,
    mark_notification_read,
    update_preferences,
)

router = APIRouter(prefix="/notifications", tags=["Notifications"])


@router.get("", response_model=NotificationListResponse)
async def get_notifications(
    category: NotificationCategory | None = Query(default=None),
    unread_only: bool = Query(default=False),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    principal: AuthenticatedPrincipal = Depends(require_authenticated_user),
    db: AsyncSession = Depends(get_db),
) -> NotificationListResponse:
    items, total, unread_count = await list_user_notifications(
        db,
        user_id=principal.user.id,
        category=category,
        unread_only=unread_only,
        page=page,
        page_size=page_size,
    )
    return NotificationListResponse(
        items=[NotificationOut.model_validate(n) for n in items],
        total=total,
        unread_count=unread_count,
        page=page,
        page_size=page_size,
    )


@router.patch("/{notification_id}/read", response_model=NotificationOut)
async def mark_read(
    notification_id: uuid.UUID,
    principal: AuthenticatedPrincipal = Depends(require_authenticated_user),
    db: AsyncSession = Depends(get_db),
) -> NotificationOut:
    notif = await mark_notification_read(
        db, user_id=principal.user.id, notification_id=notification_id
    )
    await db.commit()
    await db.refresh(notif)
    return NotificationOut.model_validate(notif)


@router.post("/mark-all-read", response_model=MarkAllReadResponse)
async def mark_all_read(
    principal: AuthenticatedPrincipal = Depends(require_authenticated_user),
    db: AsyncSession = Depends(get_db),
) -> MarkAllReadResponse:
    count = await mark_all_notifications_read(db, user_id=principal.user.id)
    await db.commit()
    return MarkAllReadResponse(marked_count=count)


@router.get("/preferences", response_model=NotificationPreferenceOut)
async def get_preferences(
    principal: AuthenticatedPrincipal = Depends(require_authenticated_user),
    db: AsyncSession = Depends(get_db),
) -> NotificationPreferenceOut:
    pref = await get_or_create_preferences(db, principal.user.id)
    await db.commit()
    await db.refresh(pref)
    return NotificationPreferenceOut.model_validate(pref)


@router.patch("/preferences", response_model=NotificationPreferenceOut)
async def patch_preferences(
    payload: NotificationPreferenceUpdate,
    principal: AuthenticatedPrincipal = Depends(require_authenticated_user),
    db: AsyncSession = Depends(get_db),
) -> NotificationPreferenceOut:
    pref = await update_preferences(
        db,
        principal.user.id,
        in_app_enabled=payload.in_app_enabled,
        email_enabled=payload.email_enabled,
        sms_enabled=payload.sms_enabled,
        category_preferences=payload.category_preferences,
    )
    await db.commit()
    await db.refresh(pref)
    return NotificationPreferenceOut.model_validate(pref)
