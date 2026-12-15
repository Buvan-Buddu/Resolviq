import asyncio
import uuid

from fastapi import HTTPException
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from app.core.celery_app import celery_app
from app.core.config import settings
from app.core.logging import get_logger
from app.services.financial_service import (
    process_provisional_credit,
    reverse_provisional_credit,
    run_financial_reconciliation,
)
from app.services.network_service import record_simulated_merchant_response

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
    name="resolviq.process_provisional_credit",
    max_retries=3,
    retry_backoff=True,
    retry_backoff_max=60,
)
def process_provisional_credit_task(self, credit_id: str, actor_id: str | None = None) -> dict[str, str]:
    """Idempotently process a provisional credit request with bounded exponential backoff."""
    logger.info("Processing provisional credit task for credit_id=%s", credit_id)
    try:
        result = asyncio.run(
            _run_in_fresh_session(
                lambda db: process_provisional_credit(
                    db,
                    actor_id=uuid.UUID(actor_id) if actor_id else None,
                    credit_id=uuid.UUID(credit_id),
                )
            )
        )
        return {"credit_id": str(result.id), "status": result.status.value}
    except HTTPException as exc:
        if exc.status_code == 503:
            raise self.retry(exc=exc)
        raise


@celery_app.task(
    bind=True,
    name="resolviq.reverse_provisional_credit",
    max_retries=3,
    retry_backoff=True,
    retry_backoff_max=60,
)
def reverse_provisional_credit_task(self, credit_id: str, actor_id: str | None = None) -> dict[str, str]:
    """Idempotently retry provisional credit reversal on recoverable CMS failures."""
    logger.info("Reversing provisional credit task for credit_id=%s", credit_id)
    try:
        result = asyncio.run(
            _run_in_fresh_session(
                lambda db: reverse_provisional_credit(
                    db,
                    actor_id=uuid.UUID(actor_id) if actor_id else None,
                    credit_id=uuid.UUID(credit_id),
                )
            )
        )
        return {"credit_id": str(result.id), "status": result.status.value}
    except HTTPException as exc:
        if exc.status_code == 503:
            raise self.retry(exc=exc)
        raise


@celery_app.task(
    bind=True,
    name="resolviq.simulate_merchant_response",
    max_retries=2,
    retry_backoff=True,
)
def simulate_merchant_response_task(self, dispute_id: str, actor_id: str | None = None) -> dict[str, str]:
    """Fetch and record a simulated merchant response for an acknowledged chargeback."""
    logger.info("Simulating merchant response for dispute_id=%s", dispute_id)
    result = asyncio.run(
        _run_in_fresh_session(
            lambda db: record_simulated_merchant_response(
                db,
                actor_id=uuid.UUID(actor_id) if actor_id else None,
                dispute_id=uuid.UUID(dispute_id),
            )
        )
    )
    return {"response_id": str(result.id), "response_type": result.response_type.value}


@celery_app.task(name="resolviq.run_financial_reconciliation")
def run_financial_reconciliation_task() -> dict[str, int]:
    """Run financial reconciliation comparing credits against ledger entries."""
    result = asyncio.run(_run_in_fresh_session(run_financial_reconciliation))
    logger.info(
        "Reconciliation complete: checked=%s mismatches=%s",
        result.total_credits_checked,
        result.mismatch_count,
    )
    return {
        "total_credits_checked": result.total_credits_checked,
        "mismatch_count": result.mismatch_count,
    }
