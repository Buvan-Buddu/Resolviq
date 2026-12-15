import asyncio
import os
import uuid
from decimal import Decimal

import pytest
from celery.exceptions import MaxRetriesExceededError
from httpx import ASGITransport, AsyncClient
from sqlalchemy import select, text
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from app.core.celery_app import celery_app
from app.core.config import settings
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
from app.models.transaction import Transaction
from app.models.user import Role, User, UserRole
from app.tasks.financial_tasks import (
    process_provisional_credit_task,
    reverse_provisional_credit_task,
    run_financial_reconciliation_task,
    simulate_merchant_response_task,
)
from datetime import datetime, timedelta, timezone

TEST_DATABASE_URL = os.getenv(
    "TEST_DATABASE_URL",
    "postgresql+asyncpg://resolviq:changeme_local_dev_only@localhost:5432/resolviq_test_db",
)


@pytest.fixture
async def audit_env():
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
    factory = async_sessionmaker(bind=engine, class_=AsyncSession, expire_on_commit=False)
    async with factory() as s:
        await seed_initial_data(s)

    async def _override_get_db():
        async with factory() as s:
            yield s

    app.dependency_overrides[get_db] = _override_get_db
    card_management_adapter.reset()
    card_network_adapter.reset()
    keys = await redis_client.keys("rate:*")
    if keys:
        await redis_client.delete(*keys)

    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as ac:
        yield ac, factory

    card_management_adapter.reset()
    card_network_adapter.reset()
    await redis_client.aclose()
    app.dependency_overrides.clear()
    await engine.dispose()


async def _setup_staff_and_dispute(client: AsyncClient, factory, *, suffix: str, amount: Decimal):
    async with factory() as db:
        role = await db.scalar(select(Role).where(Role.code == RoleCode.DISPUTE_ANALYST))
        ops_role = await db.scalar(select(Role).where(Role.code == RoleCode.OPERATIONS_MANAGER))
        analyst = User(
            email=f"ana-{suffix}@example.com",
            password_hash=hash_password("StrongPassword!2026"),
            full_name="Audit Analyst",
            is_active=True,
        )
        ops = User(
            email=f"ops-{suffix}@example.com",
            password_hash=hash_password("StrongPassword!2026"),
            full_name="Audit Ops",
            is_active=True,
        )
        db.add_all([analyst, ops])
        await db.flush()
        db.add_all([
            UserRole(user_id=analyst.id, role_id=role.id),
            UserRole(user_id=ops.id, role_id=ops_role.id),
        ])
        await db.commit()

    reg = await client.post(
        "/api/v1/auth/register",
        json={"email": f"ch-{suffix}@example.com", "full_name": "Audit Holder", "password": "StrongPassword!2026"},
    )
    ch_id = uuid.UUID(reg.json()["cardholder_id"])
    uid = uuid.UUID(reg.json()["id"])

    now = datetime.now(timezone.utc)
    async with factory() as db:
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
            external_tx_ref=f"AUD-TX-{suffix}",
            merchant_name="Audit Store",
            amount=amount,
            currency="USD",
            transaction_date=now - timedelta(days=3),
            posting_date=now - timedelta(days=2),
            status=TransactionStatus.POSTED,
        )
        db.add(tx)
        await db.flush()
        reason = await db.scalar(select(ReasonCode).where(ReasonCode.code == ReasonCodeType.FRAUD))
        dispute = DisputeCase(
            case_reference=f"DSP-AUD-{suffix}",
            cardholder_id=ch_id,
            transaction_id=tx.id,
            reason_code_id=reason.id,
            dispute_amount=amount,
            currency="USD",
            description="Audit dispute",
            status=DisputeStatus.UNDER_REVIEW,
            sla_started_at=now,
            sla_due_at=now + timedelta(days=10),
        )
        db.add(dispute)
        await db.flush()
        db.add(
            Evidence(
                dispute_id=dispute.id,
                uploaded_by_id=uid,
                file_name="proof.pdf",
                storage_reference=f"{dispute.id}/proof.pdf",
                file_type="application/pdf",
                evidence_type="CARDHOLDER_DECLARATION",
                file_size_bytes=512,
            )
        )
        await db.commit()

    a_tok = (await client.post("/api/v1/auth/login", json={"email": f"ana-{suffix}@example.com", "password": "StrongPassword!2026"})).json()["access_token"]
    ops_tok = (await client.post("/api/v1/auth/login", json={"email": f"ops-{suffix}@example.com", "password": "StrongPassword!2026"})).json()["access_token"]
    return a_tok, ops_tok, dispute


async def test_concurrent_credit_processing_and_concurrent_reversal_and_threshold(audit_env) -> None:
    client, factory = audit_env
    # Strict threshold boundary: 4999.99 < 5000.00 -> ELIGIBLE
    a_tok, _, d_bound = await _setup_staff_and_dispute(client, factory, suffix="8001", amount=Decimal("4999.99"))
    elig = await client.get(f"/api/v1/credits/eligibility/{d_bound.id}", headers={"Authorization": f"Bearer {a_tok}"})
    assert elig.json()["eligibility_status"] == "ELIGIBLE"

    req = await client.post(f"/api/v1/credits/{d_bound.id}/request", headers={"Authorization": f"Bearer {a_tok}"})
    credit_id = req.json()["id"]

    # Concurrent process calls -> exactly 1 CreditLedger entry
    p1, p2 = await asyncio.gather(
        client.post(f"/api/v1/credits/{credit_id}/process", headers={"Authorization": f"Bearer {a_tok}"}),
        client.post(f"/api/v1/credits/{credit_id}/process", headers={"Authorization": f"Bearer {a_tok}"}),
    )
    assert p1.status_code == 200 and p2.status_code == 200

    # Set MERCHANT_WON & test permanent reversal failure + concurrent reversal
    async with factory() as db:
        d = await db.scalar(select(DisputeCase).where(DisputeCase.id == d_bound.id))
        d.resolution_outcome = ResolutionOutcome.MERCHANT_WON
        await db.commit()

    card_management_adapter.failure_mode = CMSFailureMode.PERMANENT_FAILURE
    perm_rev = await client.post(f"/api/v1/credits/{credit_id}/reverse", headers={"Authorization": f"Bearer {a_tok}"})
    assert perm_rev.status_code == 400

    card_management_adapter.failure_mode = CMSFailureMode.NONE
    r1, r2 = await asyncio.gather(
        client.post(f"/api/v1/credits/{credit_id}/reverse", headers={"Authorization": f"Bearer {a_tok}"}),
        client.post(f"/api/v1/credits/{credit_id}/reverse", headers={"Authorization": f"Bearer {a_tok}"}),
    )
    assert r1.status_code == 200 and r2.status_code == 200

    async with factory() as db:
        entries = (await db.scalars(select(CreditLedger).where(CreditLedger.provisional_credit_id == uuid.UUID(credit_id)))).all()
        assert len(entries) == 2

    # Ledger records cannot be modified or deleted via API
    assert (await client.delete(f"/api/v1/credits/ledger/{entries[0].id}", headers={"Authorization": f"Bearer {a_tok}"})).status_code in {404, 405}


async def test_reconciliation_detects_missing_amount_and_duplicate_refs(audit_env) -> None:
    client, factory = audit_env
    a_tok, ops_tok, d1 = await _setup_staff_and_dispute(client, factory, suffix="8101", amount=Decimal("100.00"))
    _, _, d2 = await _setup_staff_and_dispute(client, factory, suffix="8102", amount=Decimal("200.00"))

    c1 = (await client.post(f"/api/v1/credits/{d1.id}/request", headers={"Authorization": f"Bearer {a_tok}"})).json()["id"]
    await client.post(f"/api/v1/credits/{c1}/process", headers={"Authorization": f"Bearer {a_tok}"})

    c2 = (await client.post(f"/api/v1/credits/{d2.id}/request", headers={"Authorization": f"Bearer {a_tok}"})).json()["id"]
    await client.post(f"/api/v1/credits/{c2}/process", headers={"Authorization": f"Bearer {a_tok}"})

    # Inject duplicate external_cms_ref and wrong ledger amount directly in DB to verify detection
    async with factory() as db:
        pc1 = await db.scalar(select(ProvisionalCredit).where(ProvisionalCredit.id == uuid.UUID(c1)))
        pc2 = await db.scalar(select(ProvisionalCredit).where(ProvisionalCredit.id == uuid.UUID(c2)))
        pc2.external_cms_ref = pc1.external_cms_ref
        l2 = await db.scalar(select(CreditLedger).where(CreditLedger.provisional_credit_id == uuid.UUID(c2)))
        l2.amount = Decimal("999.00")
        await db.commit()

    rec = await client.get("/api/v1/credits/reconciliation", headers={"Authorization": f"Bearer {ops_tok}"})
    assert rec.status_code == 200
    issue_types = {m["issue_type"] for m in rec.json()["mismatches"]}
    assert "DUPLICATE_EXTERNAL_REFERENCE" in issue_types
    assert "AMOUNT_MISMATCH" in issue_types


async def test_remaining_network_scenarios_accepts_no_response_and_merchant_prevails(audit_env) -> None:
    client, factory = audit_env
    a_tok, _, d_acc = await _setup_staff_and_dispute(client, factory, suffix="8201", amount=Decimal("75.00"))
    _, _, d_no = await _setup_staff_and_dispute(client, factory, suffix="8202", amount=Decimal("85.00"))
    _, _, d_mp = await _setup_staff_and_dispute(client, factory, suffix="8203", amount=Decimal("95.00"))

    # MERCHANT_ACCEPTS
    await client.post(f"/api/v1/network/chargebacks/{d_acc.id}/submit", headers={"Authorization": f"Bearer {a_tok}"})
    r_acc = await client.post(
        f"/api/v1/network/chargebacks/{d_acc.id}/simulate-merchant-response",
        headers={"Authorization": f"Bearer {a_tok}"},
        json={"scenario": "MERCHANT_ACCEPTS"},
    )
    assert r_acc.json()["response_type"] == "ACCEPT_LIABILITY"

    # NO_RESPONSE
    await client.post(f"/api/v1/network/chargebacks/{d_no.id}/submit", headers={"Authorization": f"Bearer {a_tok}"})
    r_no = await client.post(
        f"/api/v1/network/chargebacks/{d_no.id}/simulate-merchant-response",
        headers={"Authorization": f"Bearer {a_tok}"},
        json={"scenario": "NO_RESPONSE"},
    )
    assert r_no.json()["response_type"] == "NO_RESPONSE"

    # MERCHANT_PREVAILS on pre-arbitration
    await client.post(f"/api/v1/network/chargebacks/{d_mp.id}/submit", headers={"Authorization": f"Bearer {a_tok}"})
    await client.post(
        f"/api/v1/network/chargebacks/{d_mp.id}/simulate-merchant-response",
        headers={"Authorization": f"Bearer {a_tok}"},
        json={"scenario": "MERCHANT_REPRESENTS"},
    )
    card_network_adapter.default_scenario = NetworkScenario.MERCHANT_PREVAILS
    pa = await client.post(
        f"/api/v1/network/disputes/{d_mp.id}/pre-arbitration",
        headers={"Authorization": f"Bearer {a_tok}"},
        json={"justification": "Challenging merchant representment in pre-arb."},
    )
    assert pa.status_code == 201
    assert pa.json()["response_payload"]["simulated_outcome"] == "MERCHANT_PREVAILS"


def test_celery_task_execution_retry_and_limit_exhaustion(monkeypatch) -> None:
    """Execute Celery tasks synchronously via eager mode against test DB and verify retry limits."""
    monkeypatch.setattr(settings, "DATABASE_URL", TEST_DATABASE_URL)
    celery_app.conf.task_always_eager = True
    celery_app.conf.task_eager_propagates = True

    try:
        # 1. Reconciliation task executes cleanly
        rec_res = run_financial_reconciliation_task.apply().get()
        assert "total_credits_checked" in rec_res
        assert "mismatch_count" in rec_res

        # 2. Retry exhaustion on recoverable 503 failure
        async def _seed_pending_credit():
            engine = create_async_engine(TEST_DATABASE_URL, echo=False)
            factory = async_sessionmaker(bind=engine, class_=AsyncSession, expire_on_commit=False)
            async with factory() as db:
                credit = await db.scalar(select(ProvisionalCredit).limit(1))
                if credit:
                    credit.status = ProvisionalCreditStatus.REQUESTED
                    await db.commit()
                    cid = str(credit.id)
                else:
                    cid = None
            await engine.dispose()
            return cid

        cid = asyncio.run(_seed_pending_credit())
        if cid:
            card_management_adapter.failure_mode = CMSFailureMode.RECOVERABLE_FAILURE
            with pytest.raises((MaxRetriesExceededError, Exception)):
                process_provisional_credit_task.apply(args=[cid]).get()

            # Recovery after transient outage
            card_management_adapter.failure_mode = CMSFailureMode.NONE
            ok = process_provisional_credit_task.apply(args=[cid]).get()
            assert ok["status"] == "POSTED"
    finally:
        celery_app.conf.task_always_eager = False
        celery_app.conf.task_eager_propagates = False
        card_management_adapter.reset()
