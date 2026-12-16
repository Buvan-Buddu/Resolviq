"""Idempotent E2E seed helper for Playwright browser verification on resolviq_db."""

from __future__ import annotations

import asyncio
import os
import uuid
from datetime import datetime, timedelta, timezone
from decimal import Decimal

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from app.core.config import settings
from app.core.security import hash_password
from app.database.seed import seed_initial_data
from app.models.approval import ApprovalRequest
from app.models.card import Card, Cardholder
from app.models.dispute import DisputeCase, ReasonCode
from app.models.enums import (
    ApprovalStatus,
    ApprovalType,
    CardStatus,
    CardType,
    DisputeStatus,
    ReasonCodeType,
    RoleCode,
    TransactionStatus,
)
from app.models.transaction import Transaction
from app.models.user import Role, User, UserRole


async def _ensure_user(
    s: AsyncSession, email: str, full_name: str, role_code: RoleCode, password: str
) -> User:
    res = await s.execute(select(User).where(User.email == email))
    user = res.scalar_one_or_none()
    if user is None:
        user = User(
            email=email,
            password_hash=hash_password(password),
            full_name=full_name,
            is_active=True,
        )
        s.add(user)
        await s.flush()
        role = (await s.execute(select(Role).where(Role.code == role_code))).scalar_one()
        s.add(UserRole(user_id=user.id, role_id=role.id))
        if role_code == RoleCode.CARDHOLDER:
            s.add(Cardholder(user_id=user.id, customer_ref=f"CUST-E2E-{uuid.uuid4().hex[:6].upper()}"))
        await s.flush()
    return user


async def main() -> None:
    if settings.APP_ENV.lower() == "production":
        raise RuntimeError("Refusing to run E2E seed script in production environment.")
    e2e_password = os.environ.get("E2E_TEST_PASSWORD")
    if not e2e_password:
        raise RuntimeError("E2E_TEST_PASSWORD environment variable must be set.")
    engine = create_async_engine(settings.DATABASE_URL, echo=False)
    factory = async_sessionmaker(bind=engine, class_=AsyncSession, expire_on_commit=False)
    async with factory() as s:
        await seed_initial_data(s)
        ch_user = await _ensure_user(s, "e2e_ch@resolviq.com", "E2E Cardholder", RoleCode.CARDHOLDER, e2e_password)
        an_user = await _ensure_user(s, "e2e_an@resolviq.com", "E2E Analyst", RoleCode.DISPUTE_ANALYST, e2e_password)
        sup_user = await _ensure_user(s, "e2e_sup@resolviq.com", "E2E Supervisor", RoleCode.DISPUTE_SUPERVISOR, e2e_password)
        await _ensure_user(s, "e2e_ops@resolviq.com", "E2E Operations", RoleCode.OPERATIONS_MANAGER, e2e_password)
        await _ensure_user(s, "e2e_admin@resolviq.com", "E2E Administrator", RoleCode.ADMINISTRATOR, e2e_password)

        ch = (await s.execute(select(Cardholder).where(Cardholder.user_id == ch_user.id))).scalar_one()
        card = (await s.execute(select(Card).where(Card.cardholder_id == ch.id))).scalar_one_or_none()
        if card is None:
            card = Card(
                cardholder_id=ch.id,
                masked_pan="411111******4242",
                last_four="4242",
                card_type=CardType.CREDIT,
                expiry_month=12,
                expiry_year=2029,
                status=CardStatus.ACTIVE,
            )
            s.add(card)
            await s.flush()

        # Ensure at least one eligible posted E2E Coffee Shop transaction has no open dispute
        open_tx_ids = select(DisputeCase.transaction_id).where(
            DisputeCase.status.in_(
                [
                    DisputeStatus.SUBMITTED,
                    DisputeStatus.UNDER_REVIEW,
                    DisputeStatus.INFO_REQUESTED,
                    DisputeStatus.CHARGEBACK_RAISED,
                    DisputeStatus.MERCHANT_RESPONDED,
                    DisputeStatus.PRE_ARBITRATION,
                ]
            )
        )
        existing_elig = (
            await s.execute(
                select(Transaction)
                .where(
                    Transaction.card_id == card.id,
                    Transaction.merchant_name == "E2E Coffee Shop",
                    Transaction.status == TransactionStatus.POSTED,
                    ~Transaction.id.in_(open_tx_ids),
                )
                .limit(1)
            )
        ).scalar_one_or_none()
        if existing_elig is None:
            elig_ref = f"E2E-ELIG-{uuid.uuid4().hex[:6].upper()}"
            txn_elig = Transaction(
                card_id=card.id,
                external_tx_ref=elig_ref,
                merchant_name="E2E Coffee Shop",
                amount=Decimal("45.00"),
                currency="USD",
                transaction_date=datetime.now(timezone.utc) - timedelta(days=2),
                posting_date=datetime.now(timezone.utc) - timedelta(days=1),
                status=TransactionStatus.POSTED,
            )
            s.add(txn_elig)
            await s.flush()

        # Ensure a pending write-off approval exists for Supervisor E2E
        existing_app = (
            await s.execute(
                select(ApprovalRequest).where(
                    ApprovalRequest.approval_reference == "APR-E2E-001"
                )
            )
        ).scalar_one_or_none()
        if existing_app is None:
            txn_wo = Transaction(
                card_id=card.id,
                external_tx_ref=f"E2E-WO-{uuid.uuid4().hex[:6].upper()}",
                merchant_name="E2E Electronics",
                amount=Decimal("180.00"),
                currency="USD",
                transaction_date=datetime.now(timezone.utc) - timedelta(days=4),
                posting_date=datetime.now(timezone.utc) - timedelta(days=3),
                status=TransactionStatus.POSTED,
            )
            s.add(txn_wo)
            await s.flush()
            rc = (await s.execute(select(ReasonCode).where(ReasonCode.code == ReasonCodeType.DUPLICATE))).scalar_one()
            dsp_wo = DisputeCase(
                case_reference=f"DSP-E2E-{uuid.uuid4().hex[:6].upper()}",
                cardholder_id=ch.id,
                transaction_id=txn_wo.id,
                reason_code_id=rc.id,
                assigned_analyst_id=an_user.id,
                assigned_at=datetime.now(timezone.utc),
                dispute_amount=Decimal("180.00"),
                currency="USD",
                description="E2E write-off case",
                status=DisputeStatus.UNDER_REVIEW,
                sla_started_at=datetime.now(timezone.utc) - timedelta(hours=12),
                sla_due_at=datetime.now(timezone.utc) + timedelta(hours=72),
            )
            s.add(dsp_wo)
            await s.flush()
            s.add(
                ApprovalRequest(
                    approval_reference="APR-E2E-001",
                    dispute_id=dsp_wo.id,
                    requested_by_id=an_user.id,
                    assigned_supervisor_id=sup_user.id,
                    approval_type=ApprovalType.WRITE_OFF,
                    requested_amount=Decimal("180.00"),
                    currency="USD",
                    status=ApprovalStatus.PENDING,
                    reason="E2E high-value write-off approval",
                )
            )
        await s.commit()
    await engine.dispose()
    print("E2E seed complete")


if __name__ == "__main__":
    asyncio.run(main())
