import asyncio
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
from app.core.config import settings
from app.core.redis import redis_client
from app.core.security import hash_password
from app.database.seed import seed_initial_data
from app.database.session import get_db
from app.main import app
from app.models.audit import AuditLog
from app.models.card import Card
from app.models.dispute import DisputeCase, ReasonCode
from app.models.enums import (
    CardStatus,
    CardType,
    CreditLedgerEntryType,
    DisputeStatus,
    ReasonCodeType,
    RoleCode,
    SLAEventType,
    TransactionStatus,
)
from app.models.financial import CreditLedger
from app.models.sla import SLAEvent
from app.models.transaction import Transaction
from app.models.user import Role, User, UserRole
from app.tasks.sla_tasks import (
    detect_at_risk_cases_task,
    detect_breached_cases_task,
    escalate_breached_case_task,
    monitor_sla_deadlines_task,
    recover_sla_monitoring_task,
)

TEST_DATABASE_URL = os.getenv(
    "TEST_DATABASE_URL",
    "postgresql+asyncpg://resolviq:changeme_local_dev_only@localhost:5432/resolviq_test_db",
)


@pytest.fixture
async def phase6_env():
    engine = create_async_engine(TEST_DATABASE_URL, echo=False)
    async with engine.begin() as conn:
        await conn.execute(
            text(
                "TRUNCATE TABLE approval_requests, notifications, merchant_responses, network_submissions, "
                "credit_ledgers, provisional_credits, information_requests, audit_logs, "
                "sla_events, case_actions, case_notes, evidences, dispute_cases, transactions, "
                "cards, cardholders, password_reset_tokens, auth_sessions, user_roles, users "
                "RESTART IDENTITY CASCADE"
            )
        )
    factory = async_sessionmaker(bind=engine, class_=AsyncSession, expire_on_commit=False)
    async with factory() as s:
        await seed_initial_data(s)

    async def _override_get_db() -> AsyncIterator[AsyncSession]:
        async with factory() as s:
            yield s

    app.dependency_overrides[get_db] = _override_get_db
    keys = await redis_client.keys("rate:*")
    if keys:
        await redis_client.delete(*keys)

    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as ac:
        yield ac, factory

    await redis_client.aclose()
    app.dependency_overrides.clear()
    await engine.dispose()


async def _create_user(factory, email: str, role_code: RoleCode) -> User:
    async with factory() as db:
        role = await db.scalar(select(Role).where(Role.code == role_code))
        u = User(
            email=email,
            password_hash=hash_password("StrongPassword!2026"),
            full_name=f"{role_code.value} {email.split('@')[0]}",
            is_active=True,
        )
        db.add(u)
        await db.flush()
        db.add(UserRole(user_id=u.id, role_id=role.id))
        await db.commit()
        return u


async def _login(client: AsyncClient, email: str) -> str:
    res = await client.post("/api/v1/auth/login", json={"email": email, "password": "StrongPassword!2026"})
    assert res.status_code == 200
    return res.json()["access_token"]


async def _create_dispute(
    client: AsyncClient,
    factory,
    *,
    email: str,
    amount: Decimal,
    suffix: str,
    sla_offset_hours: int = 100,
    assigned_analyst_id: uuid.UUID | None = None,
) -> tuple[str, DisputeCase]:
    reg = await client.post(
        "/api/v1/auth/register",
        json={"email": email, "full_name": "Holder", "password": "StrongPassword!2026"},
    )
    ch_id = uuid.UUID(reg.json()["cardholder_id"])
    ch_tok = await _login(client, email)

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
            external_tx_ref=f"P6-TX-{suffix}",
            merchant_name="Phase 6 Store",
            amount=amount,
            currency="USD",
            transaction_date=now - timedelta(days=5),
            posting_date=now - timedelta(days=4),
            status=TransactionStatus.POSTED,
        )
        db.add(tx)
        await db.flush()
        reason = await db.scalar(select(ReasonCode).where(ReasonCode.code == ReasonCodeType.FRAUD))
        dispute = DisputeCase(
            case_reference=f"DSP-P6-{suffix}",
            cardholder_id=ch_id,
            transaction_id=tx.id,
            reason_code_id=reason.id,
            assigned_analyst_id=assigned_analyst_id,
            dispute_amount=amount,
            currency="USD",
            description="Phase 6 test dispute",
            status=DisputeStatus.UNDER_REVIEW,
            sla_started_at=now - timedelta(days=1),
            sla_due_at=now + timedelta(hours=sla_offset_hours),
        )
        db.add(dispute)
        await db.commit()
        return ch_tok, dispute


async def test_write_off_threshold_approval_self_approval_rejection_and_processing(phase6_env) -> None:
    client, factory = phase6_env
    analyst = await _create_user(factory, "ana6@example.com", RoleCode.DISPUTE_ANALYST)
    sup = await _create_user(factory, "sup6@example.com", RoleCode.DISPUTE_SUPERVISOR)
    ops = await _create_user(factory, "ops6@example.com", RoleCode.OPERATIONS_MANAGER)

    a_tok = await _login(client, "ana6@example.com")
    s_tok = await _login(client, "sup6@example.com")
    ops_tok = await _login(client, "ops6@example.com")

    ch_tok, d_high = await _create_dispute(client, factory, email="ch6a@example.com", amount=Decimal("750.00"), suffix="9001", assigned_analyst_id=analyst.id)
    _, d_low = await _create_dispute(client, factory, email="ch6b@example.com", amount=Decimal("250.00"), suffix="9002", assigned_analyst_id=analyst.id)

    # Cardholder blocked from approvals, supervisor, and operations endpoints
    assert (await client.get("/api/v1/approvals", headers={"Authorization": f"Bearer {ch_tok}"})).status_code == 403
    assert (await client.get("/api/v1/supervisor/overview", headers={"Authorization": f"Bearer {ch_tok}"})).status_code == 403
    assert (await client.get("/api/v1/operations/dashboard", headers={"Authorization": f"Bearer {ch_tok}"})).status_code == 403

    # Analyst cannot access supervisor overview or operations dashboard
    assert (await client.get("/api/v1/supervisor/overview", headers={"Authorization": f"Bearer {a_tok}"})).status_code == 403
    assert (await client.get("/api/v1/operations/dashboard", headers={"Authorization": f"Bearer {a_tok}"})).status_code == 403

    # Above threshold (750 > 500) direct write-off blocked -> 403
    blocked_direct = await client.post(
        "/api/v1/approvals/write-offs/direct",
        headers={"Authorization": f"Bearer {a_tok}"},
        json={"dispute_id": str(d_high.id), "amount": "750.00", "reason": "Bypass attempt"},
    )
    assert blocked_direct.status_code == 403

    # Below threshold (250 <= 500) direct write-off succeeds
    ok_direct = await client.post(
        "/api/v1/approvals/write-offs/direct",
        headers={"Authorization": f"Bearer {a_tok}"},
        json={"dispute_id": str(d_low.id), "amount": "250.00", "reason": "Small balance write-off"},
    )
    assert ok_direct.status_code == 201

    # Concurrent approval requests for d_high -> 1 created (201), 1 conflict (409)
    r1, r2 = await asyncio.gather(
        client.post(
            "/api/v1/approvals/write-offs",
            headers={"Authorization": f"Bearer {a_tok}"},
            json={"dispute_id": str(d_high.id), "requested_amount": "750.00", "reason": "High-value write-off", "assigned_supervisor_id": str(sup.id)},
        ),
        client.post(
            "/api/v1/approvals/write-offs",
            headers={"Authorization": f"Bearer {a_tok}"},
            json={"dispute_id": str(d_high.id), "requested_amount": "750.00", "reason": "Duplicate concurrent"},
        ),
    )
    assert sorted([r1.status_code, r2.status_code]) == [201, 409]
    apr_id = r1.json()["id"] if r1.status_code == 201 else r2.json()["id"]

    # Analyst cannot approve own request -> 403
    self_apr = await client.post(
        f"/api/v1/approvals/{apr_id}/approve",
        headers={"Authorization": f"Bearer {a_tok}"},
        json={"decision_notes": "Self approval attempt"},
    )
    assert self_apr.status_code == 403

    # Supervisor approves
    sup_apr = await client.post(
        f"/api/v1/approvals/{apr_id}/approve",
        headers={"Authorization": f"Bearer {s_tok}"},
        json={"decision_notes": "Verified documentation; approved."},
    )
    assert sup_apr.status_code == 200
    assert sup_apr.json()["status"] == "APPROVED"

    # Process write-off + idempotent repeat
    proc1 = await client.post(f"/api/v1/approvals/{apr_id}/process-write-off", headers={"Authorization": f"Bearer {a_tok}"})
    assert proc1.status_code == 200
    assert proc1.json()["write_off_ledger_id"] is not None

    proc2 = await client.post(f"/api/v1/approvals/{apr_id}/process-write-off", headers={"Authorization": f"Bearer {a_tok}"})
    assert proc2.status_code == 200
    assert proc2.json()["write_off_ledger_id"] == proc1.json()["write_off_ledger_id"]

    # Rejected request cannot be processed
    _, d_rej = await _create_dispute(client, factory, email="ch6c@example.com", amount=Decimal("800.00"), suffix="9003")
    rej_req = (
        await client.post(
            "/api/v1/approvals/write-offs",
            headers={"Authorization": f"Bearer {a_tok}"},
            json={"dispute_id": str(d_rej.id), "requested_amount": "800.00", "reason": "Insufficient proof"},
        )
    ).json()
    await client.post(
        f"/api/v1/approvals/{rej_req['id']}/reject",
        headers={"Authorization": f"Bearer {s_tok}"},
        json={"decision_notes": "Insufficient evidence for write-off."},
    )
    proc_rej = await client.post(
        f"/api/v1/approvals/{rej_req['id']}/process-write-off",
        headers={"Authorization": f"Bearer {a_tok}"},
    )
    assert proc_rej.status_code == 400

    # Operations Manager dashboard reflects real PostgreSQL totals
    ops_dash = await client.get("/api/v1/operations/dashboard", headers={"Authorization": f"Bearer {ops_tok}"})
    assert ops_dash.status_code == 200
    assert ops_dash.json()["total_disputes"] == 3
    assert Decimal(ops_dash.json()["write_off_total"]) == Decimal("1000.00")

    # Verify AuditLog & CreditLedger records
    async with factory() as db:
        wo_ledgers = (await db.scalars(select(CreditLedger).where(CreditLedger.transaction_type == CreditLedgerEntryType.WRITE_OFF))).all()
        assert len(wo_ledgers) == 2
        audits = (await db.scalars(select(AuditLog))).all()
        assert any(a.action == "WRITE_OFF_PROCESSED" for a in audits)


async def test_sla_automation_celery_tasks_and_supervisor_overview(phase6_env, monkeypatch) -> None:
    client, factory = phase6_env
    await _create_user(factory, "sup_sla@example.com", RoleCode.DISPUTE_SUPERVISOR)
    s_tok = await _login(client, "sup_sla@example.com")

    await _create_dispute(client, factory, email="sla1@example.com", amount=Decimal("100.00"), suffix="9101", sla_offset_hours=12)
    _, d_breached = await _create_dispute(client, factory, email="sla2@example.com", amount=Decimal("200.00"), suffix="9102", sla_offset_hours=-4)

    monkeypatch.setattr(settings, "DATABASE_URL", TEST_DATABASE_URL)
    celery_app.conf.task_always_eager = True
    celery_app.conf.task_eager_propagates = True

    try:
        def _run_sla_tasks():
            at_risk_res = detect_at_risk_cases_task.apply().get()
            assert at_risk_res["at_risk_detected"] == 1

            breach_res = detect_breached_cases_task.apply().get()
            assert breach_res["breached_detected"] == 1
            assert breach_res["escalations_created"] == 1

            # Re-running scan must NOT create duplicate escalation events
            repeat_res = monitor_sla_deadlines_task.apply().get()
            assert repeat_res["escalations_created"] == 0

            rec_res = recover_sla_monitoring_task.apply().get()
            assert rec_res["escalations_created"] == 0

            esc_res = escalate_breached_case_task.apply(args=[str(d_breached.id)]).get()
            assert esc_res["event_type"] == "BREACHED"

        await asyncio.to_thread(_run_sla_tasks)
    finally:
        celery_app.conf.task_always_eager = False
        celery_app.conf.task_eager_propagates = False

    async with factory() as db:
        breach_events = (await db.scalars(select(SLAEvent).where(SLAEvent.dispute_id == d_breached.id, SLAEvent.event_type == SLAEventType.BREACHED))).all()
        assert len(breach_events) == 1

    sup_ov = await client.get("/api/v1/supervisor/overview", headers={"Authorization": f"Bearer {s_tok}"})
    assert sup_ov.status_code == 200
    assert sup_ov.json()["at_risk_count"] == 1
    assert sup_ov.json()["breached_count"] == 1
