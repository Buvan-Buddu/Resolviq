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

from app.core.redis import redis_client
from app.core.security import hash_password
from app.database.seed import seed_initial_data
from app.database.session import get_db
from app.main import app
from app.models.audit import AuditLog
from app.models.card import Card, Cardholder
from app.models.case_management import CaseAction
from app.models.dispute import DisputeCase, ReasonCode
from app.models.enums import (
    CardStatus,
    CardType,
    DisputeStatus,
    ReasonCodeType,
    RoleCode,
    TransactionStatus,
)
from app.models.transaction import Transaction
from app.models.user import Role, User, UserRole

TEST_DATABASE_URL = os.getenv(
    "TEST_DATABASE_URL",
    "postgresql+asyncpg://resolviq:changeme_local_dev_only@localhost:5432/resolviq_test_db",
)


@pytest.fixture
async def analyst_env():
    engine = create_async_engine(TEST_DATABASE_URL, echo=False)
    async with engine.begin() as conn:
        await conn.execute(
            text(
                "TRUNCATE TABLE information_requests, audit_logs, sla_events, case_actions, "
                "case_notes, evidences, dispute_cases, transactions, cards, cardholders, "
                "password_reset_tokens, auth_sessions, user_roles, users RESTART IDENTITY CASCADE"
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

    keys = await redis_client.keys("rate:*")
    if keys:
        await redis_client.delete(*keys)

    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as ac:
        yield ac, session_factory

    await redis_client.aclose()
    app.dependency_overrides.clear()
    await engine.dispose()


async def _create_staff(
    session_factory,
    *,
    email: str,
    role_code: RoleCode,
    is_active: bool = True,
) -> User:
    async with session_factory() as db:
        role = await db.scalar(select(Role).where(Role.code == role_code))
        assert role is not None
        user = User(
            email=email,
            password_hash=hash_password("StrongPassword!2026"),
            full_name=f"{role_code.value} {email.split('@')[0]}",
            is_active=is_active,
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


async def _seed_dispute(
    session_factory,
    *,
    cardholder_id: uuid.UUID,
    suffix: str,
    sla_due_offset_hours: int,
    assigned_analyst_id: uuid.UUID | None = None,
    status: DisputeStatus = DisputeStatus.SUBMITTED,
) -> DisputeCase:
    now = datetime.now(timezone.utc)
    async with session_factory() as db:
        card = Card(
            cardholder_id=cardholder_id,
            masked_pan=f"****-****-****-{suffix[:4]}",
            last_four=suffix[:4],
            card_type=CardType.CREDIT,
            expiry_month=11,
            expiry_year=2029,
            status=CardStatus.ACTIVE,
        )
        db.add(card)
        await db.flush()

        tx = Transaction(
            card_id=card.id,
            external_tx_ref=f"EXT-{suffix}",
            merchant_name=f"Merchant {suffix}",
            amount=Decimal("250.00"),
            currency="USD",
            transaction_date=now - timedelta(days=5),
            posting_date=now - timedelta(days=4),
            status=TransactionStatus.POSTED,
        )
        db.add(tx)
        await db.flush()

        reason = await db.scalar(select(ReasonCode).where(ReasonCode.code == ReasonCodeType.FRAUD))
        assert reason is not None

        dispute = DisputeCase(
            case_reference=f"DSP-2026-{suffix}",
            cardholder_id=cardholder_id,
            transaction_id=tx.id,
            reason_code_id=reason.id,
            assigned_analyst_id=assigned_analyst_id,
            dispute_amount=Decimal("250.00"),
            currency="USD",
            description="Test dispute case for analyst workspace",
            status=status,
            sla_started_at=now - timedelta(days=2),
            sla_due_at=now + timedelta(hours=sla_due_offset_hours),
        )
        db.add(dispute)
        await db.commit()
        return dispute


async def _create_cardholder(client: AsyncClient, email: str) -> tuple[str, uuid.UUID]:
    reg = await client.post(
        "/api/v1/auth/register",
        json={"email": email, "full_name": "Holder User", "password": "StrongPassword!2026"},
    )
    assert reg.status_code == 201
    ch_id = uuid.UUID(reg.json()["cardholder_id"])
    tok = await _login(client, email)
    return tok, ch_id


async def test_analyst_permissions_queue_sla_ordering_and_dashboard(analyst_env) -> None:
    client, session_factory = analyst_env
    ch_tok, ch_id = await _create_cardholder(client, "holder1@example.com")
    analyst = await _create_staff(session_factory, email="analyst1@example.com", role_code=RoleCode.DISPUTE_ANALYST)
    supervisor = await _create_staff(session_factory, email="sup1@example.com", role_code=RoleCode.DISPUTE_SUPERVISOR)

    # Cardholder blocked from analyst endpoints
    assert (await client.get("/api/v1/analyst/dashboard", headers={"Authorization": f"Bearer {ch_tok}"})).status_code == 403
    assert (await client.get("/api/v1/analyst/cases", headers={"Authorization": f"Bearer {ch_tok}"})).status_code == 403

    # Create 3 cases: breached (-5h), at_risk (+12h), on_track (+120h)
    d_on_track = await _seed_dispute(session_factory, cardholder_id=ch_id, suffix="1001", sla_due_offset_hours=120, assigned_analyst_id=analyst.id)
    d_breached = await _seed_dispute(session_factory, cardholder_id=ch_id, suffix="1002", sla_due_offset_hours=-5)
    d_at_risk = await _seed_dispute(session_factory, cardholder_id=ch_id, suffix="1003", sla_due_offset_hours=12, assigned_analyst_id=analyst.id)

    a_tok = await _login(client, "analyst1@example.com")
    s_tok = await _login(client, "sup1@example.com")

    # Default queue prioritizes least SLA time remaining: breached -> at_risk -> on_track
    queue_res = await client.get("/api/v1/analyst/cases", headers={"Authorization": f"Bearer {a_tok}"})
    assert queue_res.status_code == 200
    items = queue_res.json()["items"]
    assert [i["id"] for i in items] == [str(d_breached.id), str(d_at_risk.id), str(d_on_track.id)]
    assert items[0]["sla"]["sla_status"] == "BREACHED"
    assert items[0]["sla"]["is_overdue"] is True
    assert items[1]["sla"]["sla_status"] == "AT_RISK"
    assert items[2]["sla"]["sla_status"] == "ON_TRACK"

    # SLA status filter & search
    breached_only = await client.get("/api/v1/analyst/cases?sla_status=BREACHED", headers={"Authorization": f"Bearer {a_tok}"})
    assert breached_only.json()["total"] == 1

    search_res = await client.get("/api/v1/analyst/cases?search=DSP-2026-1003", headers={"Authorization": f"Bearer {a_tok}"})
    assert search_res.json()["total"] == 1

    # Dashboard metrics
    dash = await client.get("/api/v1/analyst/dashboard", headers={"Authorization": f"Bearer {s_tok}"})
    assert dash.status_code == 200
    assert dash.json()["total_open_cases"] == 3
    assert dash.json()["assigned_cases"] == 2
    assert dash.json()["unassigned_cases"] == 1
    assert dash.json()["nearing_sla_breach_cases"] == 1
    assert dash.json()["breached_cases"] == 1


async def test_case_assignment_reassignment_and_concurrency(analyst_env) -> None:
    client, session_factory = analyst_env
    _, ch_id = await _create_cardholder(client, "holder2@example.com")
    analyst1 = await _create_staff(session_factory, email="a1@example.com", role_code=RoleCode.DISPUTE_ANALYST)
    analyst2 = await _create_staff(session_factory, email="a2@example.com", role_code=RoleCode.DISPUTE_ANALYST)
    inactive = await _create_staff(session_factory, email="inactive@example.com", role_code=RoleCode.DISPUTE_ANALYST, is_active=False)
    await _create_staff(session_factory, email="sup2@example.com", role_code=RoleCode.DISPUTE_SUPERVISOR)

    dispute = await _seed_dispute(session_factory, cardholder_id=ch_id, suffix="2001", sla_due_offset_hours=72)

    a1_tok = await _login(client, "a1@example.com")
    a2_tok = await _login(client, "a2@example.com")
    s_tok = await _login(client, "sup2@example.com")

    # Reject inactive analyst assignment
    bad_inactive = await client.post(
        f"/api/v1/analyst/cases/{dispute.id}/assign",
        headers={"Authorization": f"Bearer {s_tok}"},
        json={"analyst_id": str(inactive.id)},
    )
    assert bad_inactive.status_code == 400

    # Concurrent assignment attempts -> exactly one 200 and one 409
    r1, r2 = await asyncio.gather(
        client.post(
            f"/api/v1/analyst/cases/{dispute.id}/assign",
            headers={"Authorization": f"Bearer {a1_tok}"},
            json={"analyst_id": str(analyst1.id)},
        ),
        client.post(
            f"/api/v1/analyst/cases/{dispute.id}/assign",
            headers={"Authorization": f"Bearer {a2_tok}"},
            json={"analyst_id": str(analyst2.id)},
        ),
    )
    assert sorted([r1.status_code, r2.status_code]) == [200, 409]

    # Analyst cannot reassign
    unauth_reassign = await client.post(
        f"/api/v1/analyst/cases/{dispute.id}/reassign",
        headers={"Authorization": f"Bearer {a1_tok}"},
        json={"analyst_id": str(analyst2.id), "reason": "Unauthorized"},
    )
    assert unauth_reassign.status_code == 403

    # Supervisor can reassign
    sup_reassign = await client.post(
        f"/api/v1/analyst/cases/{dispute.id}/reassign",
        headers={"Authorization": f"Bearer {s_tok}"},
        json={"analyst_id": str(analyst2.id), "reason": "Workload balance"},
    )
    assert sup_reassign.status_code == 200
    assert sup_reassign.json()["assigned_analyst_id"] == str(analyst2.id)


async def test_internal_notes_transitions_info_requests_and_audit(analyst_env) -> None:
    client, session_factory = analyst_env
    ch_tok, ch_id = await _create_cardholder(client, "holder3@example.com")
    analyst = await _create_staff(session_factory, email="a3@example.com", role_code=RoleCode.DISPUTE_ANALYST)
    dispute = await _seed_dispute(
        session_factory,
        cardholder_id=ch_id,
        suffix="3001",
        sla_due_offset_hours=96,
        assigned_analyst_id=analyst.id,
    )
    a_tok = await _login(client, "a3@example.com")

    # Add internal note -> visible to analyst, NEVER visible in cardholder dispute API
    note_res = await client.post(
        f"/api/v1/analyst/cases/{dispute.id}/notes",
        headers={"Authorization": f"Bearer {a_tok}"},
        json={"content": "Confidential internal fraud score check."},
    )
    assert note_res.status_code == 201

    ch_dispute = await client.get(f"/api/v1/disputes/{dispute.id}", headers={"Authorization": f"Bearer {ch_tok}"})
    assert ch_dispute.status_code == 200
    assert "Confidential internal fraud score check" not in ch_dispute.text
    assert "internal_notes" not in ch_dispute.json()

    # Invalid transition: cannot close a SUBMITTED case directly
    bad_close = await client.post(
        f"/api/v1/analyst/cases/{dispute.id}/transition",
        headers={"Authorization": f"Bearer {a_tok}"},
        json={"action": "CLOSE_CASE"},
    )
    assert bad_close.status_code == 400

    # Valid transition: SUBMITTED -> UNDER_REVIEW
    start_res = await client.post(
        f"/api/v1/analyst/cases/{dispute.id}/transition",
        headers={"Authorization": f"Bearer {a_tok}"},
        json={"action": "START_INVESTIGATION"},
    )
    assert start_res.status_code == 200
    assert start_res.json()["status"] == "UNDER_REVIEW"

    # Request additional information -> moves to INFO_REQUESTED
    req_info = await client.post(
        f"/api/v1/analyst/cases/{dispute.id}/request-information",
        headers={"Authorization": f"Bearer {a_tok}"},
        json={
            "requested_items": ["Signed delivery affidavit"],
            "request_message": "Please provide a signed delivery affidavit.",
        },
    )
    assert req_info.status_code == 201

    # Cardholder views info request and submits response -> moves back to UNDER_REVIEW
    ch_reqs = await client.get(
        f"/api/v1/cardholder/disputes/{dispute.id}/information-requests",
        headers={"Authorization": f"Bearer {ch_tok}"},
    )
    assert ch_reqs.status_code == 200
    assert len(ch_reqs.json()) == 1

    ch_resp = await client.post(
        f"/api/v1/cardholder/disputes/{dispute.id}/information-response",
        headers={"Authorization": f"Bearer {ch_tok}"},
        json={"response_message": "I have attached the signed affidavit details."},
    )
    assert ch_resp.status_code == 200
    assert ch_resp.json()["status"] == "RESPONDED"

    # Record outcome -> RESOLVED -> CLOSE_CASE -> CLOSED
    resolve_res = await client.post(
        f"/api/v1/analyst/cases/{dispute.id}/transition",
        headers={"Authorization": f"Bearer {a_tok}"},
        json={"action": "RECORD_OUTCOME", "resolution_outcome": "CARDHOLDER_WON"},
    )
    assert resolve_res.status_code == 200
    assert resolve_res.json()["status"] == "RESOLVED"

    close_res = await client.post(
        f"/api/v1/analyst/cases/{dispute.id}/transition",
        headers={"Authorization": f"Bearer {a_tok}"},
        json={"action": "CLOSE_CASE"},
    )
    assert close_res.status_code == 200
    assert close_res.json()["status"] == "CLOSED"

    # Closed disputes cannot be edited
    after_close = await client.post(
        f"/api/v1/analyst/cases/{dispute.id}/notes",
        headers={"Authorization": f"Bearer {a_tok}"},
        json={"content": "Should fail"},
    )
    assert after_close.status_code == 400

    # Verify atomic CaseAction & AuditLog records exist
    async with session_factory() as db:
        actions = (await db.scalars(select(CaseAction).where(CaseAction.dispute_id == dispute.id))).all()
        audits = (await db.scalars(select(AuditLog))).all()
        assert len(actions) >= 6
        assert len(audits) >= 5
