import os
import uuid
from collections.abc import AsyncIterator
from datetime import datetime, timedelta, timezone
from decimal import Decimal

import pytest
from httpx import ASGITransport, AsyncClient
from sqlalchemy import select, text
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from app.core.celery_app import celery_app
from app.core.redis import redis_client
from app.core.security import hash_password
from app.database.seed import seed_initial_data
from app.database.session import get_db
from app.integrations.card_management import CMSFailureMode, card_management_adapter
from app.integrations.card_network import NetworkScenario, card_network_adapter
from app.main import app
from app.models.card import Card
from app.models.dispute import DisputeCase, ReasonCode
from app.models.enums import (
    CardStatus,
    CardType,
    CreditLedgerEntryType,
    DisputeStatus,
    ProvisionalCreditStatus,
    ReasonCodeType,
    ResolutionOutcome,
    RoleCode,
    TransactionStatus,
)
from app.models.evidence import Evidence
from app.models.financial import CreditLedger, ProvisionalCredit
from app.models.notification import Notification
from app.models.transaction import Transaction
from app.models.user import Role, User, UserRole

TEST_DATABASE_URL = os.getenv(
    "TEST_DATABASE_URL",
    "postgresql+asyncpg://resolviq:changeme_local_dev_only@localhost:5432/resolviq_test_db",
)


@pytest.fixture
async def fin_env():
    engine = create_async_engine(TEST_DATABASE_URL, echo=False)
    async with engine.begin() as conn:
        await conn.execute(
            text(
                "TRUNCATE TABLE notifications, merchant_responses, network_submissions, "
                "credit_ledgers, provisional_credits, information_requests, audit_logs, "
                "sla_events, case_actions, case_notes, evidences, dispute_cases, transactions, "
                "cards, cardholders, password_reset_tokens, auth_sessions, user_roles, users "
                "RESTART IDENTITY CASCADE"
            )
        )

    session_factory = async_sessionmaker(
        bind=engine,
        class_=AsyncSession,
        expire_on_commit=False,
    )
    async with session_factory() as seed_session:
        await seed_initial_data(seed_session)

    async def _override_get_db() -> AsyncIterator[AsyncSession]:
        async with session_factory() as session:
            yield session

    app.dependency_overrides[get_db] = _override_get_db
    card_management_adapter.reset()
    card_network_adapter.reset()

    keys = await redis_client.keys("rate:*")
    if keys:
        await redis_client.delete(*keys)

    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as ac:
        yield ac, session_factory

    card_management_adapter.reset()
    card_network_adapter.reset()
    await redis_client.aclose()
    app.dependency_overrides.clear()
    await engine.dispose()


async def _create_staff(session_factory, email: str, role_code: RoleCode) -> User:
    async with session_factory() as db:
        role = await db.scalar(select(Role).where(Role.code == role_code))
        assert role is not None
        user = User(
            email=email,
            password_hash=hash_password("StrongPassword!2026"),
            full_name=f"{role_code.value}",
            is_active=True,
        )
        db.add(user)
        await db.flush()
        db.add(UserRole(user_id=user.id, role_id=role.id))
        await db.commit()
        return user


async def _login(client: AsyncClient, email: str) -> str:
    res = await client.post(
        "/api/v1/auth/login",
        json={"email": email, "password": "StrongPassword!2026"},
    )
    assert res.status_code == 200, res.text
    return res.json()["access_token"]


async def _create_dispute(
    client: AsyncClient,
    session_factory,
    *,
    email: str,
    reason_type: ReasonCodeType,
    amount: Decimal,
    suffix: str,
    with_evidence: bool = True,
) -> tuple[str, DisputeCase]:
    reg = await client.post(
        "/api/v1/auth/register",
        json={"email": email, "full_name": "Holder", "password": "StrongPassword!2026"},
    )
    assert reg.status_code == 201
    ch_id = uuid.UUID(reg.json()["cardholder_id"])
    user_id = uuid.UUID(reg.json()["id"])
    ch_tok = await _login(client, email)

    now = datetime.now(timezone.utc)
    async with session_factory() as db:
        card = Card(
            cardholder_id=ch_id,
            masked_pan=f"****-****-****-{suffix[:4]}",
            last_four=suffix[:4],
            card_type=CardType.CREDIT,
            expiry_month=10,
            expiry_year=2029,
            status=CardStatus.ACTIVE,
        )
        db.add(card)
        await db.flush()

        tx = Transaction(
            card_id=card.id,
            external_tx_ref=f"TX-{suffix}",
            merchant_name="Global Goods",
            amount=amount,
            currency="USD",
            transaction_date=now - timedelta(days=4),
            posting_date=now - timedelta(days=3),
            status=TransactionStatus.POSTED,
        )
        db.add(tx)
        await db.flush()

        reason = await db.scalar(select(ReasonCode).where(ReasonCode.code == reason_type))
        assert reason is not None

        dispute = DisputeCase(
            case_reference=f"DSP-2026-{suffix}",
            cardholder_id=ch_id,
            transaction_id=tx.id,
            reason_code_id=reason.id,
            dispute_amount=amount,
            currency="USD",
            description="Financial & network test dispute",
            status=DisputeStatus.UNDER_REVIEW,
            sla_started_at=now,
            sla_due_at=now + timedelta(days=10),
        )
        db.add(dispute)
        await db.flush()

        if with_evidence:
            db.add(
                Evidence(
                    dispute_id=dispute.id,
                    uploaded_by_id=user_id,
                    file_name="proof.pdf",
                    storage_reference=f"{dispute.id}/proof.pdf",
                    file_type="application/pdf",
                    evidence_type="CARDHOLDER_DECLARATION",
                    file_size_bytes=1024,
                )
            )
        await db.commit()
        return ch_tok, dispute


async def test_provisional_credit_eligibility_posting_failures_and_ledger(fin_env) -> None:
    client, session_factory = fin_env
    await _create_staff(session_factory, "analyst@example.com", RoleCode.DISPUTE_ANALYST)
    await _create_staff(session_factory, "ops@example.com", RoleCode.OPERATIONS_MANAGER)
    a_tok = await _login(client, "analyst@example.com")
    ops_tok = await _login(client, "ops@example.com")

    ch_tok, d_elig = await _create_dispute(
        client, session_factory, email="ch1@example.com", reason_type=ReasonCodeType.FRAUD, amount=Decimal("250.00"), suffix="5001"
    )
    _, d_thresh = await _create_dispute(
        client, session_factory, email="ch2@example.com", reason_type=ReasonCodeType.FRAUD, amount=Decimal("5000.00"), suffix="5002"
    )
    _, d_inelig = await _create_dispute(
        client, session_factory, email="ch3@example.com", reason_type=ReasonCodeType.DEFECTIVE_GOODS, amount=Decimal("100.00"), suffix="5003"
    )

    # Cardholder cannot request/process credits or view reconciliation
    assert (await client.post(f"/api/v1/credits/{d_elig.id}/request", headers={"Authorization": f"Bearer {ch_tok}"})).status_code == 403
    assert (await client.get("/api/v1/credits/reconciliation", headers={"Authorization": f"Bearer {ch_tok}"})).status_code == 403

    # Eligibility checks
    e1 = await client.get(f"/api/v1/credits/eligibility/{d_elig.id}", headers={"Authorization": f"Bearer {a_tok}"})
    assert e1.json()["eligibility_status"] == "ELIGIBLE"

    e2 = await client.get(f"/api/v1/credits/eligibility/{d_thresh.id}", headers={"Authorization": f"Bearer {a_tok}"})
    assert e2.json()["eligibility_status"] == "NOT_ELIGIBLE"

    e3 = await client.get(f"/api/v1/credits/eligibility/{d_inelig.id}", headers={"Authorization": f"Bearer {a_tok}"})
    assert e3.json()["eligibility_status"] == "NOT_ELIGIBLE"

    # Request credit + idempotent duplicate request
    req1 = await client.post(f"/api/v1/credits/{d_elig.id}/request", headers={"Authorization": f"Bearer {a_tok}"})
    assert req1.status_code == 201
    credit_id = req1.json()["id"]

    req_dup = await client.post(f"/api/v1/credits/{d_elig.id}/request", headers={"Authorization": f"Bearer {a_tok}"})
    assert req_dup.status_code == 201
    assert req_dup.json()["id"] == credit_id

    # Recoverable failure -> 503, no ledger entry created
    card_management_adapter.failure_mode = CMSFailureMode.RECOVERABLE_FAILURE
    fail_rec = await client.post(f"/api/v1/credits/{credit_id}/process", headers={"Authorization": f"Bearer {a_tok}"})
    assert fail_rec.status_code == 503

    # Recover & process successfully -> POSTED + 1 CreditLedger entry
    card_management_adapter.failure_mode = CMSFailureMode.NONE
    ok_proc = await client.post(f"/api/v1/credits/{credit_id}/process", headers={"Authorization": f"Bearer {a_tok}"})
    assert ok_proc.status_code == 200
    assert ok_proc.json()["status"] == "POSTED"
    assert ok_proc.json()["external_cms_ref"].startswith("CMS-CR-")

    # Idempotent retry of process does not duplicate ledger
    retry_proc = await client.post(f"/api/v1/credits/{credit_id}/process", headers={"Authorization": f"Bearer {a_tok}"})
    assert retry_proc.status_code == 200

    hist = await client.get(f"/api/v1/credits/{credit_id}/history", headers={"Authorization": f"Bearer {ch_tok}"})
    assert hist.status_code == 200
    assert len(hist.json()["ledger_entries"]) == 1
    assert Decimal(hist.json()["ledger_entries"][0]["amount"]) == Decimal("250.00")

    # Permanent failure test
    _, d_perm = await _create_dispute(
        client, session_factory, email="ch4@example.com", reason_type=ReasonCodeType.FRAUD, amount=Decimal("120.00"), suffix="5004"
    )
    req_perm = await client.post(f"/api/v1/credits/{d_perm.id}/request", headers={"Authorization": f"Bearer {a_tok}"})
    perm_id = req_perm.json()["id"]
    card_management_adapter.failure_mode = CMSFailureMode.PERMANENT_FAILURE
    perm_proc = await client.post(f"/api/v1/credits/{perm_id}/process", headers={"Authorization": f"Bearer {a_tok}"})
    assert perm_proc.status_code == 200
    assert perm_proc.json()["status"] == "FAILED"

    # Reconciliation detects FAILED credit mismatch
    rec = await client.get("/api/v1/credits/reconciliation", headers={"Authorization": f"Bearer {ops_tok}"})
    assert rec.status_code == 200
    assert rec.json()["mismatch_count"] == 1
    assert rec.json()["mismatches"][0]["issue_type"] == "FAILED_CREDIT"


async def test_credit_reversal_and_reconciliation_mismatch(fin_env) -> None:
    client, session_factory = fin_env
    await _create_staff(session_factory, "analyst2@example.com", RoleCode.DISPUTE_ANALYST)
    await _create_staff(session_factory, "ops2@example.com", RoleCode.OPERATIONS_MANAGER)
    a_tok = await _login(client, "analyst2@example.com")
    ops_tok = await _login(client, "ops2@example.com")

    _, dispute = await _create_dispute(
        client, session_factory, email="rev@example.com", reason_type=ReasonCodeType.FRAUD, amount=Decimal("300.00"), suffix="6001"
    )
    req = await client.post(f"/api/v1/credits/{dispute.id}/request", headers={"Authorization": f"Bearer {a_tok}"})
    credit_id = req.json()["id"]
    await client.post(f"/api/v1/credits/{credit_id}/process", headers={"Authorization": f"Bearer {a_tok}"})

    # Cardholder wins -> reversal must be rejected
    await client.post(
        f"/api/v1/analyst/cases/{dispute.id}/transition",
        headers={"Authorization": f"Bearer {a_tok}"},
        json={"action": "RECORD_OUTCOME", "resolution_outcome": "CARDHOLDER_WON"},
    )
    blocked_rev = await client.post(f"/api/v1/credits/{credit_id}/reverse", headers={"Authorization": f"Bearer {a_tok}"})
    assert blocked_rev.status_code == 400

    # Set outcome to MERCHANT_WON in DB to test reversal flow + failure retry + idempotency
    async with session_factory() as db:
        d = await db.scalar(select(DisputeCase).where(DisputeCase.id == dispute.id))
        assert d is not None
        d.resolution_outcome = ResolutionOutcome.MERCHANT_WON
        await db.commit()

    card_management_adapter.failure_mode = CMSFailureMode.RECOVERABLE_FAILURE
    fail_rev = await client.post(f"/api/v1/credits/{credit_id}/reverse", headers={"Authorization": f"Bearer {a_tok}"})
    assert fail_rev.status_code == 503

    card_management_adapter.failure_mode = CMSFailureMode.NONE
    ok_rev = await client.post(f"/api/v1/credits/{credit_id}/reverse", headers={"Authorization": f"Bearer {a_tok}"})
    assert ok_rev.status_code == 200
    assert ok_rev.json()["status"] == "REVERSED"

    # Duplicate reversal is idempotent and does not add another ledger entry
    dup_rev = await client.post(f"/api/v1/credits/{credit_id}/reverse", headers={"Authorization": f"Bearer {a_tok}"})
    assert dup_rev.status_code == 200
    hist = await client.get(f"/api/v1/credits/{credit_id}/history", headers={"Authorization": f"Bearer {a_tok}"})
    assert len(hist.json()["ledger_entries"]) == 2

    rec = await client.get("/api/v1/credits/reconciliation", headers={"Authorization": f"Bearer {ops_tok}"})
    assert rec.json()["mismatch_count"] == 0


async def test_network_chargeback_representment_and_pre_arbitration(fin_env) -> None:
    client, session_factory = fin_env
    await _create_staff(session_factory, "analyst3@example.com", RoleCode.DISPUTE_ANALYST)
    a_tok = await _login(client, "analyst3@example.com")

    _, dispute = await _create_dispute(
        client, session_factory, email="net@example.com", reason_type=ReasonCodeType.FRAUD, amount=Decimal("410.00"), suffix="7001"
    )

    # Recoverable failure -> 503, status remains UNDER_REVIEW
    card_network_adapter.default_scenario = NetworkScenario.RECOVERABLE_FAILURE
    fail_cb = await client.post(f"/api/v1/network/chargebacks/{dispute.id}/submit", headers={"Authorization": f"Bearer {a_tok}"})
    assert fail_cb.status_code == 503

    # Network rejects -> 400
    card_network_adapter.default_scenario = NetworkScenario.NETWORK_REJECTS
    rej_cb = await client.post(
        f"/api/v1/network/chargebacks/{dispute.id}/submit",
        headers={"Authorization": f"Bearer {a_tok}"},
        json={"idempotency_key": "cb-rej-1"},
    )
    assert rej_cb.status_code == 400

    # Successful chargeback submission
    card_network_adapter.default_scenario = NetworkScenario.MERCHANT_REPRESENTS
    ok_cb = await client.post(
        f"/api/v1/network/chargebacks/{dispute.id}/submit",
        headers={"Authorization": f"Bearer {a_tok}"},
        json={"idempotency_key": "cb-ok-1"},
    )
    assert ok_cb.status_code == 201
    assert ok_cb.json()["submission_status"] == "ACKNOWLEDGED"

    # Duplicate submission returns existing acknowledged submission
    dup_cb = await client.post(
        f"/api/v1/network/chargebacks/{dispute.id}/submit",
        headers={"Authorization": f"Bearer {a_tok}"},
    )
    assert dup_cb.status_code == 201
    assert dup_cb.json()["id"] == ok_cb.json()["id"]

    # Simulate merchant representment
    mr_res = await client.post(
        f"/api/v1/network/chargebacks/{dispute.id}/simulate-merchant-response",
        headers={"Authorization": f"Bearer {a_tok}"},
        json={"scenario": "MERCHANT_REPRESENTS"},
    )
    assert mr_res.status_code == 201
    assert mr_res.json()["response_type"] == "REPRESENTMENT"
    mr_id = mr_res.json()["id"]

    # Analyst reviews merchant response -> challenge via pre-arbitration
    rev_res = await client.post(
        f"/api/v1/network/merchant-responses/{mr_id}/review",
        headers={"Authorization": f"Bearer {a_tok}"},
        json={"decision": "CHALLENGE_PRE_ARB", "notes": "Merchant delivery proof does not match address."},
    )
    assert rev_res.status_code == 200
    assert rev_res.json()["review_decision"] == "CHALLENGE_PRE_ARB"

    # Submit pre-arbitration
    pa_res = await client.post(
        f"/api/v1/network/disputes/{dispute.id}/pre-arbitration",
        headers={"Authorization": f"Bearer {a_tok}"},
        json={"justification": "Cardholder signed affidavit refutes merchant delivery proof."},
    )
    assert pa_res.status_code == 201
    assert pa_res.json()["submission_type"] == "PRE_ARBITRATION"
    assert pa_res.json()["submission_status"] == "ACCEPTED"

    # Verify notifications were stored
    async with session_factory() as db:
        notifs = (await db.scalars(select(Notification).where(Notification.dispute_id == dispute.id))).all()
        assert len(notifs) >= 2


def test_celery_tasks_registered() -> None:
    import app.tasks.financial_tasks  # noqa: F401

    expected = {
        "resolviq.process_provisional_credit",
        "resolviq.reverse_provisional_credit",
        "resolviq.simulate_merchant_response",
        "resolviq.run_financial_reconciliation",
    }
    assert expected.issubset(set(celery_app.tasks.keys()))
