import uuid
from datetime import datetime

from pydantic import BaseModel, Field

from app.models.enums import (
    NotificationCategory,
    NotificationChannel,
    NotificationDeliveryStatus,
    NotificationType,
)


class NotificationOut(BaseModel):
    id: uuid.UUID
    recipient_id: uuid.UUID
    dispute_id: uuid.UUID | None
    notification_type: NotificationType
    category: NotificationCategory
    channel: NotificationChannel
    title: str
    message: str
    action_url: str | None
    delivery_status: NotificationDeliveryStatus
    delivery_attempts: int
    last_error: str | None
    read_at: datetime | None
    created_at: datetime

    model_config = {"from_attributes": True}


class NotificationListResponse(BaseModel):
    items: list[NotificationOut]
    total: int
    unread_count: int
    page: int
    page_size: int


class MarkAllReadResponse(BaseModel):
    marked_count: int


class NotificationPreferenceOut(BaseModel):
    user_id: uuid.UUID
    in_app_enabled: bool
    email_enabled: bool
    sms_enabled: bool
    category_preferences: dict[str, bool]
    protected_categories: list[str] = Field(
        default_factory=lambda: [NotificationCategory.SECURITY.value, NotificationCategory.FINANCIAL.value]
    )

    model_config = {"from_attributes": True}


class NotificationPreferenceUpdate(BaseModel):
    in_app_enabled: bool | None = None
    email_enabled: bool | None = None
    sms_enabled: bool | None = None
    category_preferences: dict[str, bool] | None = None
