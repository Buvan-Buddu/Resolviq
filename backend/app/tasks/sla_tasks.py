import asyncio
import uuid

from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from app.core.celery_app import celery_app
from app.core.config import settings
from app.core.logging import get_logger
from app.services.sla_automation_service import (
    escalate_case_to_supervisor,
    run_sla_monitoring_scan,
)

logger = get_logger(__name__)


async def _run_in_fresh_session(coro_fn):
    engine = create_async_engine(settings.DATABASE_URL, echo=False)
    factory = async_sessionmaker(bind=engine, class_=AsyncSession, expire_on_commit=False)
    try:
        async with factory() as session:
            return await coro_fn(session)
    finally:
        await engine.dispose()


@celery_app.task(
    bind=True,
    name="resolviq.monitor_sla_deadlines",
    max_retries=3,
    retry_backoff=True,
    retry_backoff_max=60,
)
def monitor_sla_deadlines_task(self) -> dict[str, int]:
    """Periodic SLA monitoring scan for all open disputes."""
    try:
        summary = asyncio.run(_run_in_fresh_session(lambda db: run_sla_monitoring_scan(db, mode="ALL")))
        return {
            "scanned_open_cases": summary.scanned_open_cases,
            "at_risk_detected": summary.at_risk_detected,
            "breached_detected": summary.breached_detected,
            "escalations_created": summary.escalations_created,
        }
    except Exception as exc:
        logger.exception("SLA monitoring scan failed")
        raise self.retry(exc=exc)


@celery_app.task(
    bind=True,
    name="resolviq.detect_at_risk_cases",
    max_retries=3,
    retry_backoff=True,
)
def detect_at_risk_cases_task(self) -> dict[str, int]:
    """Detect disputes within the 2-day AT_RISK SLA window."""
    try:
        summary = asyncio.run(
            _run_in_fresh_session(lambda db: run_sla_monitoring_scan(db, mode="AT_RISK"))
        )
        return {"scanned_open_cases": summary.scanned_open_cases, "at_risk_detected": summary.at_risk_detected}
    except Exception as exc:
        raise self.retry(exc=exc)


@celery_app.task(
    bind=True,
    name="resolviq.detect_breached_cases",
    max_retries=3,
    retry_backoff=True,
)
def detect_breached_cases_task(self) -> dict[str, int]:
    """Detect disputes whose SLA deadline has expired."""
    try:
        summary = asyncio.run(
            _run_in_fresh_session(lambda db: run_sla_monitoring_scan(db, mode="BREACHED"))
        )
        return {
            "scanned_open_cases": summary.scanned_open_cases,
            "breached_detected": summary.breached_detected,
            "escalations_created": summary.escalations_created,
        }
    except Exception as exc:
        raise self.retry(exc=exc)


@celery_app.task(
    bind=True,
    name="resolviq.escalate_breached_case",
    max_retries=3,
    retry_backoff=True,
)
def escalate_breached_case_task(self, dispute_id: str, notes: str = "Automated breach escalation") -> dict[str, str]:
    """Idempotently escalate a specific breached dispute to supervisors."""
    try:
        ev = asyncio.run(
            _run_in_fresh_session(
                lambda db: escalate_case_to_supervisor(
                    db,
                    dispute_id=uuid.UUID(dispute_id),
                    actor_id=None,
                    notes=notes,
                )
            )
        )
        return {"sla_event_id": str(ev.id), "event_type": ev.event_type.value}
    except Exception as exc:
        raise self.retry(exc=exc)


@celery_app.task(name="resolviq.recover_sla_monitoring")
def recover_sla_monitoring_task() -> dict[str, int]:
    """Recovery scan catching any missed AT_RISK or BREACHED SLA transitions."""
    summary = asyncio.run(_run_in_fresh_session(lambda db: run_sla_monitoring_scan(db, mode="ALL")))
    return {
        "scanned_open_cases": summary.scanned_open_cases,
        "at_risk_detected": summary.at_risk_detected,
        "breached_detected": summary.breached_detected,
        "escalations_created": summary.escalations_created,
    }
