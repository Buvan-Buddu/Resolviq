import asyncio
import uuid

from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from app.core.celery_app import celery_app
from app.core.config import settings
from app.core.logging import get_logger
from app.integrations.notification_channels import RecoverableDeliveryError
from app.services.notification_service import deliver_notification

logger = get_logger(__name__)


async def _run_in_fresh_session(coro_fn):
    engine = create_async_engine(settings.DATABASE_URL, echo=False)
    factory = async_sessionmaker(bind=engine, class_=AsyncSession, expire_on_commit=False)
    try:
        async with factory() as session:
            result = await coro_fn(session)
            await session.commit()
            return result
    finally:
        await engine.dispose()


@celery_app.task(
    bind=True,
    name="resolviq.deliver_notification",
    max_retries=3,
    retry_backoff=True,
    retry_backoff_max=60,
    acks_late=True,
)
def deliver_notification_task(self, notification_id: str) -> dict[str, str]:
    """Asynchronously deliver a notification with bounded retries for transient errors."""

    async def _op(db: AsyncSession):
        notif = await deliver_notification(
            db, notification_id=uuid.UUID(notification_id)
        )
        return {
            "notification_id": str(notif.id),
            "delivery_status": notif.delivery_status.value,
            "attempts": str(notif.delivery_attempts),
        }

    try:
        return asyncio.run(_run_in_fresh_session(_op))
    except RecoverableDeliveryError as exc:
        logger.warning(
            "Recoverable notification delivery failure for %s: %s",
            notification_id,
            exc,
        )
        raise self.retry(exc=exc)
