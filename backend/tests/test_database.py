import os
from collections.abc import AsyncIterator
from datetime import datetime, timedelta, timezone
from decimal import Decimal

import pytest
from sqlalchemy import func, select, text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from app.core.security import hash_password
from app.database.seed import seed_initial_data
from app.models import (
    Card,
    Cardholder,
    DisputeCase,
    ReasonCode,
    Role,
    SLAConfig,
    Transaction,
    User,
    UserRole,
)
from app.models.enums import (
    CardStatus,
    CardType,
    DisputeStatus,
    ReasonCodeType,
    ResolutionOutcome,
    RoleCode,
    TransactionStatus,
)

TEST_DATABASE_URL = os.getenv(
    "TEST_DATABASE_URL",
    "postgresql+asyncpg://resolviq:changeme_local_dev_only@localhost:5432/resolviq_test_db",
)


@pytest.fixture
async def db_session() -> AsyncIterator[AsyncSession]:
    """Provide an isolated async session against the dedicated test database."""
    engine = create_async_engine(TEST_DATABASE_URL, echo=False)
    session_factory = async_sessionmaker(bind=engine, class_=AsyncSession, expire_on_commit=False)
    async with session_factory() as session:
        yield session
        await session.rollback()
    await engine.dispose()


async def _create_sample_chain(session: AsyncSession, suffix: str) -> tuple[User, Cardholder, Card, Transaction, ReasonCode]:
    user = User(
        email=f"holder-{suffix}@example.com",
        password_hash=hash_password("StrongTestPass!2026"),
        full_name="Test Cardholder",
    )
    session.add(user)
    await session.flush()

    cardholder = Cardholder(
        user_id=user.id,
        customer_ref=f"CUST-{suffix}",
        phone_number="+15550100",
    )
    session.add(cardholder)
    await session.flush()

    card = Card(
        cardholder_id=cardholder.id,
        masked_pan="****-****-****-4242",
        last_four="4242",
        card_type=CardType.CREDIT,
        expiry_month=12,
        expiry_year=2029,
        status=CardStatus.ACTIVE,
    )
    session.add(card)
    await session.flush()

    now = datetime.now(timezone.utc)
    tx = Transaction(
        card_id=card.id,
        external_tx_ref=f"TX-{suffix}",
        merchant_name="Acme Merchant",
        merchant_category_code="5411",
        merchant_country="USA",
        amount=Decimal("149.99"),
        currency="USD",
        transaction_date=now - timedelta(days=2),
        posting_date=now - timedelta(days=1),
        status=TransactionStatus.POSTED,
    )
    session.add(tx)

    reason = await session.scalar(select(ReasonCode).where(ReasonCode.code == ReasonCodeType.FRAUD))
    if reason is None:
        reason = ReasonCode(
            code=ReasonCodeType.FRAUD,
            display_name="Unauthorized / Fraudulent Transaction",
            description="Unauthorized transaction",
            default_sla_days=10,
        )
        session.add(reason)
    await session.flush()
    return user, cardholder, card, tx, reason


async def test_database_connection(db_session: AsyncSession) -> None:
    result = await db_session.execute(text("SELECT 1"))
    assert result.scalar_one() == 1


async def test_seed_idempotency(db_session: AsyncSession) -> None:
    # Seed using a dedicated session so commits inside seed_initial_data persist in test DB
    await seed_initial_data(db_session)
    second = await seed_initial_data(db_session)
    assert second == {"roles_created": 0, "reason_codes_created": 0, "sla_configs_created": 0}

    role_count = await db_session.scalar(select(func.count()).select_from(Role))
    reason_count = await db_session.scalar(select(func.count()).select_from(ReasonCode))
    sla_count = await db_session.scalar(select(func.count()).select_from(SLAConfig))
    assert role_count == 5
    assert reason_count == 6
    assert sla_count == 6


async def test_unique_email_constraint(db_session: AsyncSession) -> None:
    u1 = User(
        email="unique-check@example.com",
        password_hash=hash_password("StrongTestPass!2026"),
        full_name="User One",
    )
    u2 = User(
        email="unique-check@example.com",
        password_hash=hash_password("StrongTestPass!2026"),
        full_name="User Two",
    )
    db_session.add(u1)
    await db_session.flush()
    db_session.add(u2)

    with pytest.raises(IntegrityError):
        await db_session.flush()
    await db_session.rollback()


async def test_role_and_transaction_and_dispute_relationships(db_session: AsyncSession) -> None:
    await seed_initial_data(db_session)
    user, cardholder, card, tx, reason = await _create_sample_chain(db_session, "rel-001")

    role = await db_session.scalar(select(Role).where(Role.code == RoleCode.CARDHOLDER))
    assert role is not None
    user_role = UserRole(user_id=user.id, role_id=role.id)
    db_session.add(user_role)

    dispute = DisputeCase(
        case_reference="DSP-2026-00001",
        cardholder_id=cardholder.id,
        transaction_id=tx.id,
        reason_code_id=reason.id,
        dispute_amount=Decimal("149.99"),
        currency="USD",
        description="Unrecognized merchant charge on statement",
        status=DisputeStatus.SUBMITTED,
    )
    db_session.add(dispute)
    await db_session.flush()

    assert dispute.id is not None
    assert dispute.dispute_amount == Decimal("149.99")
    assert isinstance(dispute.dispute_amount, Decimal)
    assert dispute.created_at.tzinfo is not None
    assert tx.card_id == card.id
    assert card.cardholder_id == cardholder.id


async def test_partial_unique_index_prevents_duplicate_open_dispute(db_session: AsyncSession) -> None:
    await seed_initial_data(db_session)
    _, cardholder, _, tx, reason = await _create_sample_chain(db_session, "dup-001")

    first = DisputeCase(
        case_reference="DSP-2026-10001",
        cardholder_id=cardholder.id,
        transaction_id=tx.id,
        reason_code_id=reason.id,
        dispute_amount=Decimal("149.99"),
        currency="USD",
        description="First open dispute",
        status=DisputeStatus.SUBMITTED,
    )
    db_session.add(first)
    await db_session.flush()

    second_open = DisputeCase(
        case_reference="DSP-2026-10002",
        cardholder_id=cardholder.id,
        transaction_id=tx.id,
        reason_code_id=reason.id,
        dispute_amount=Decimal("149.99"),
        currency="USD",
        description="Second open dispute on same transaction",
        status=DisputeStatus.UNDER_REVIEW,
    )
    db_session.add(second_open)

    with pytest.raises(IntegrityError):
        await db_session.flush()
    await db_session.rollback()


async def test_closed_dispute_allows_new_dispute_for_same_transaction(db_session: AsyncSession) -> None:
    await seed_initial_data(db_session)
    _, cardholder, _, tx, reason = await _create_sample_chain(db_session, "closed-001")

    closed_dispute = DisputeCase(
        case_reference="DSP-2026-20001",
        cardholder_id=cardholder.id,
        transaction_id=tx.id,
        reason_code_id=reason.id,
        dispute_amount=Decimal("50.00"),
        currency="USD",
        description="Previously closed dispute",
        status=DisputeStatus.CLOSED,
        resolution_outcome=ResolutionOutcome.MERCHANT_WON,
        closed_at=datetime.now(timezone.utc),
    )
    db_session.add(closed_dispute)
    await db_session.flush()

    new_open = DisputeCase(
        case_reference="DSP-2026-20002",
        cardholder_id=cardholder.id,
        transaction_id=tx.id,
        reason_code_id=reason.id,
        dispute_amount=Decimal("50.00"),
        currency="USD",
        description="New open dispute after prior closed",
        status=DisputeStatus.SUBMITTED,
    )
    db_session.add(new_open)
    await db_session.flush()
    assert new_open.id is not None
