import os
import time
import uuid
from collections.abc import AsyncIterator
from datetime import datetime, timedelta, timezone
from decimal import Decimal

import pytest
from httpx import ASGITransport, AsyncClient
from sqlalchemy import insert, select, text
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from app.core.redis import redis_client
from app.core.security import hash_password
from app.database.seed import seed_initial_data
from app.database.session import get_db
from app.main import app
from app.models.card import Card, Cardholder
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
async def phase8_env():
    engine = create_async_engine(TEST_DATABASE_URL, echo=False)
    async with engine.begin() as conn:
        await conn.execute(
            text(
                "TRUNCATE TABLE notification_preferences, approval_requests, notifications, "
                "merchant_responses, network_submissions, credit_ledgers, provisional_credits, "
                "information_requests, audit_logs, sla_events, case_actions, case_notes, "
                "evidences, dispute_cases, transactions, cards, cardholders, "
                "password_reset_tokens, auth_sessions, user_roles, users "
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

    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        yield client, factory

    app.dependency_overrides.clear()
    await redis_client.connection_pool.disconnect()
    await engine.dispose()


async def _create_staff(factory, *, email: str, full_name: str, role_code: RoleCode) -> User:
    async with factory() as s:
        user = User(
            email=email,
            password_hash=hash_password("StrongPass123!"),
            full_name=full_name,
            is_active=True,
        )
        s.add(user)
        await s.flush()
        role = (await s.execute(select(Role).where(Role.code == role_code))).scalar_one()
        s.add(UserRole(user_id=user.id, role_id=role.id))
        await s.commit()
        return user


async def _login(client: AsyncClient, email: str, password: str = "StrongPass123!") -> str:
    resp = await client.post(
        "/api/v1/auth/login", json={"email": email, "password": password}
    )
    assert resp.status_code == 200, resp.text
    return resp.json()["access_token"]


@pytest.mark.asyncio
async def test_security_headers_and_injection_guards(phase8_env) -> None:
    client, factory = phase8_env
    analyst = await _create_staff(
        factory, email="sec_an@resolviq.com", full_name="Sec Analyst", role_code=RoleCode.DISPUTE_ANALYST
    )
    tok = await _login(client, "sec_an@resolviq.com")

    health = await client.get("/api/v1/health")
    assert health.status_code == 200
    assert health.headers.get("x-content-type-options") == "nosniff"
    assert health.headers.get("x-frame-options") == "DENY"
    assert health.headers.get("referrer-policy") == "strict-origin-when-cross-origin"
    assert "no-store" in health.headers.get("cache-control", "")

    # SQL injection payload in search query must be safely parameterized
    sqli = await client.get(
        "/api/v1/analyst/cases?search=' OR '1'='1'; DROP TABLE dispute_cases;--",
        headers={"Authorization": f"Bearer {tok}"},
    )
    assert sqli.status_code == 200
    assert sqli.json()["total"] == 0

    # Vertical privilege escalation guard: analyst cannot access admin users
    esc = await client.get(
        "/api/v1/admin/users", headers={"Authorization": f"Bearer {tok}"}
    )
    assert esc.status_code == 403
    assert analyst.id is not None


@pytest.mark.asyncio
async def test_performance_10k_open_disputes_queue_and_analytics(phase8_env) -> None:
    client, factory = phase8_env
    analyst = await _create_staff(
        factory, email="perf_an@resolviq.com", full_name="Perf Analyst", role_code=RoleCode.DISPUTE_ANALYST
    )
    ops = await _create_staff(
        factory, email="perf_ops@resolviq.com", full_name="Perf Ops", role_code=RoleCode.OPERATIONS_MANAGER
    )
    ch_user = await _create_staff(
        factory, email="perf_ch@resolviq.com", full_name="Perf CH", role_code=RoleCode.CARDHOLDER
    )

    # Create 1 cardholder + 1 card, then bulk-insert 10,000 transactions & 10,000 open disputes
    async with factory() as s:
        ch = Cardholder(user_id=ch_user.id, customer_ref="CUST-PERF0001")
        s.add(ch)
        await s.flush()
        card = Card(
            cardholder_id=ch.id,
            masked_pan="411111******9999",
            last_four="9999",
            card_type=CardType.CREDIT,
            expiry_month=12,
            expiry_year=2029,
            status=CardStatus.ACTIVE,
        )
        s.add(card)
        await s.flush()
        rc = (
            await s.execute(select(ReasonCode).where(ReasonCode.code == ReasonCodeType.FRAUD))
        ).scalar_one()

        now = datetime.now(timezone.utc)
        batch_size = 2000
        for b in range(5):
            txn_rows = []
            dsp_rows = []
            for i in range(batch_size):
                idx = b * batch_size + i
                tid = uuid.uuid4()
                txn_rows.append(
                    {
                        "id": tid,
                        "card_id": card.id,
                        "external_tx_ref": f"PERF-TX-{idx:06d}",
                        "merchant_name": f"Perf Merchant {idx % 50}",
                        "amount": Decimal("49.99"),
                        "currency": "USD",
                        "transaction_date": now - timedelta(days=5),
                        "posting_date": now - timedelta(days=4),
                        "status": TransactionStatus.POSTED,
                    }
                )
                dsp_rows.append(
                    {
                        "id": uuid.uuid4(),
                        "case_reference": f"DSP-P{idx:06d}",
                        "cardholder_id": ch.id,
                        "transaction_id": tid,
                        "reason_code_id": rc.id,
                        "assigned_analyst_id": analyst.id if idx % 2 == 0 else None,
                        "assigned_at": now if idx % 2 == 0 else None,
                        "dispute_amount": Decimal("49.99"),
                        "currency": "USD",
                        "description": "Performance benchmark dispute",
                        "status": DisputeStatus.SUBMITTED,
                        "sla_started_at": now - timedelta(hours=10),
                        "sla_due_at": now + timedelta(hours=24 + (idx % 120)),
                    }
                )
            await s.execute(insert(Transaction), txn_rows)
            await s.execute(insert(DisputeCase), dsp_rows)
        await s.commit()

    an_tok = await _login(client, "perf_an@resolviq.com")
    ops_tok = await _login(client, "perf_ops@resolviq.com")

    # 1. Analyst queue with 10,000 open cases (target < 2000 ms)
    t0 = time.perf_counter()
    q_res = await client.get(
        "/api/v1/analyst/cases?page=1&page_size=25",
        headers={"Authorization": f"Bearer {an_tok}"},
    )
    q_ms = (time.perf_counter() - t0) * 1000.0
    assert q_res.status_code == 200
    assert q_res.json()["total"] == 10000
    assert q_ms < 2000.0, f"Analyst queue took {q_ms:.1f}ms (exceeds 2000ms target)"

    # 2. Analyst dashboard with 10,000 open cases
    t1 = time.perf_counter()
    d_res = await client.get(
        "/api/v1/analyst/dashboard", headers={"Authorization": f"Bearer {an_tok}"}
    )
    d_ms = (time.perf_counter() - t1) * 1000.0
    assert d_res.status_code == 200
    assert d_res.json()["total_open_cases"] == 10000

    # 3. Analytics overview with 10,000 open cases
    t2 = time.perf_counter()
    a_res = await client.get(
        "/api/v1/analytics/overview", headers={"Authorization": f"Bearer {ops_tok}"}
    )
    a_ms = (time.perf_counter() - t2) * 1000.0
    assert a_res.status_code == 200
    assert a_res.json()["disputes"]["total_disputes"] == 10000

    # 4. Streaming CSV export of 10,000 rows
    t3 = time.perf_counter()
    c_res = await client.get(
        "/api/v1/reports/DISPUTE_SUMMARY/export",
        headers={"Authorization": f"Bearer {ops_tok}"},
    )
    c_ms = (time.perf_counter() - t3) * 1000.0
    assert c_res.status_code == 200
    line_count = len(c_res.text.strip().splitlines())
    assert line_count == 10001  # header + 10,000 rows

    print(
        f"\n[PERF 10K] queue={q_ms:.1f}ms | dashboard={d_ms:.1f}ms | "
        f"analytics={a_ms:.1f}ms | csv_export_10k={c_ms:.1f}ms"
    )
