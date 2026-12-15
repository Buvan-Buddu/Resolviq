import asyncio
import csv
import io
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
from app.integrations.notification_channels import MockEmailDeliveryAdapter
from app.main import app
from app.models.audit import AuditLog
from app.models.card import Card, Cardholder
from app.models.dispute import DisputeCase, ReasonCode
from app.models.enums import (
    CardStatus,
    CardType,
    DisputeStatus,
    NotificationCategory,
    NotificationChannel,
    NotificationDeliveryStatus,
    NotificationType,
    ReasonCodeType,
    RoleCode,
    TransactionStatus,
)
from app.models.notification import Notification
from app.models.transaction import Transaction
from app.models.user import Role, User, UserRole
from app.schemas.analytics_reports import ReportType
from app.services.csv_export_service import sanitize_csv_cell
from app.services.notification_service import create_in_app_notification
from app.tasks.notification_tasks import deliver_notification_task

TEST_DATABASE_URL = os.getenv(
    "TEST_DATABASE_URL",
    "postgresql+asyncpg://resolviq:changeme_local_dev_only@localhost:5432/resolviq_test_db",
)


@pytest.fixture
async def phase7_env():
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
    MockEmailDeliveryAdapter.configure(fail_mode=None)
    await engine.dispose()


async def _create_user_with_role(
    factory, *, email: str, full_name: str, role_code: RoleCode
) -> User:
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
        if role_code == RoleCode.CARDHOLDER:
            s.add(
                Cardholder(
                    user_id=user.id,
                    customer_ref=f"CUST-{uuid.uuid4().hex[:8].upper()}",
                )
            )
        await s.commit()
        return user


async def _login(client: AsyncClient, email: str) -> str:
    resp = await client.post(
        "/api/v1/auth/login",
        json={"email": email, "password": "StrongPass123!"},
    )
    assert resp.status_code == 200, resp.text
    return resp.json()["access_token"]


async def _seed_dispute(
    factory,
    *,
    cardholder_user_id: uuid.UUID,
    analyst_id: uuid.UUID | None = None,
    merchant_name: str = "Acme Store",
    amount: Decimal = Decimal("125.00"),
    status_val: DisputeStatus = DisputeStatus.UNDER_REVIEW,
    case_ref: str | None = None,
) -> DisputeCase:
    async with factory() as s:
        ch = (
            await s.execute(
                select(Cardholder).where(Cardholder.user_id == cardholder_user_id)
            )
        ).scalar_one()
        card = Card(
            cardholder_id=ch.id,
            masked_pan="411111******1111",
            last_four="1111",
            card_type=CardType.CREDIT,
            expiry_month=12,
            expiry_year=2029,
            status=CardStatus.ACTIVE,
        )
        s.add(card)
        await s.flush()
        txn = Transaction(
            card_id=card.id,
            external_tx_ref=f"TX-{uuid.uuid4().hex[:10].upper()}",
            merchant_name=merchant_name,
            amount=amount,
            currency="USD",
            transaction_date=datetime.now(timezone.utc) - timedelta(days=3),
            posting_date=datetime.now(timezone.utc) - timedelta(days=2),
            status=TransactionStatus.POSTED,
        )
        s.add(txn)
        await s.flush()
        rc = (
            await s.execute(select(ReasonCode).where(ReasonCode.code == ReasonCodeType.FRAUD))
        ).scalar_one()
        dispute = DisputeCase(
            case_reference=case_ref or f"DSP-{uuid.uuid4().hex[:8].upper()}",
            cardholder_id=ch.id,
            transaction_id=txn.id,
            reason_code_id=rc.id,
            assigned_analyst_id=analyst_id,
            assigned_at=datetime.now(timezone.utc) if analyst_id else None,
            dispute_amount=amount,
            currency="USD",
            description="Unauthorized transaction",
            status=status_val,
            sla_started_at=datetime.now(timezone.utc) - timedelta(hours=24),
            sla_due_at=datetime.now(timezone.utc) + timedelta(hours=72),
        )
        s.add(dispute)
        await s.commit()
        return dispute


@pytest.mark.asyncio
async def test_notifications_lifecycle_idempotency_and_ownership(phase7_env) -> None:
    client, factory = phase7_env
    ch1 = await _create_user_with_role(
        factory, email="ch1@resolviq.com", full_name="CH One", role_code=RoleCode.CARDHOLDER
    )
    ch2 = await _create_user_with_role(
        factory, email="ch2@resolviq.com", full_name="CH Two", role_code=RoleCode.CARDHOLDER
    )

    async with factory() as s:
        n1 = await create_in_app_notification(
            s,
            recipient_id=ch1.id,
            dispute_id=None,
            notification_type=NotificationType.DISPUTE_SUBMITTED,
            message="Dispute created",
            idempotency_key="notif-dedup-1",
        )
        n1_dup = await create_in_app_notification(
            s,
            recipient_id=ch1.id,
            dispute_id=None,
            notification_type=NotificationType.DISPUTE_SUBMITTED,
            message="Dispute created duplicate",
            idempotency_key="notif-dedup-1",
        )
        n2 = await create_in_app_notification(
            s,
            recipient_id=ch1.id,
            dispute_id=None,
            notification_type=NotificationType.PROVISIONAL_CREDIT_POSTED,
            message="Credit posted",
        )
        await s.commit()
        assert n1 is not None and n1_dup is not None
        assert n1.id == n1_dup.id
        assert n2 is not None

    tok1 = await _login(client, "ch1@resolviq.com")
    tok2 = await _login(client, "ch2@resolviq.com")

    res = await client.get(
        "/api/v1/notifications", headers={"Authorization": f"Bearer {tok1}"}
    )
    assert res.status_code == 200
    body = res.json()
    assert body["total"] == 2
    assert body["unread_count"] == 2

    # Category filter
    fin_res = await client.get(
        "/api/v1/notifications?category=FINANCIAL",
        headers={"Authorization": f"Bearer {tok1}"},
    )
    assert fin_res.status_code == 200
    assert fin_res.json()["total"] == 1

    # Ownership isolation: ch2 cannot mark ch1's notification read
    forbidden = await client.patch(
        f"/api/v1/notifications/{n1.id}/read",
        headers={"Authorization": f"Bearer {tok2}"},
    )
    assert forbidden.status_code == 403

    # Mark one read
    read_one = await client.patch(
        f"/api/v1/notifications/{n1.id}/read",
        headers={"Authorization": f"Bearer {tok1}"},
    )
    assert read_one.status_code == 200
    assert read_one.json()["delivery_status"] == "READ"
    assert read_one.json()["read_at"] is not None

    # Mark all remaining read
    mark_all = await client.post(
        "/api/v1/notifications/mark-all-read",
        headers={"Authorization": f"Bearer {tok1}"},
    )
    assert mark_all.status_code == 200
    assert mark_all.json()["marked_count"] == 1


@pytest.mark.asyncio
async def test_notification_preferences_protect_security_and_financial(phase7_env) -> None:
    client, factory = phase7_env
    ch = await _create_user_with_role(
        factory, email="prefs@resolviq.com", full_name="Prefs User", role_code=RoleCode.CARDHOLDER
    )
    tok = await _login(client, "prefs@resolviq.com")

    # Attempt to disable DISPUTE (allowed) and FINANCIAL / SECURITY (must remain True)
    patch_res = await client.patch(
        "/api/v1/notifications/preferences",
        headers={"Authorization": f"Bearer {tok}"},
        json={
            "email_enabled": True,
            "category_preferences": {
                "DISPUTE": False,
                "FINANCIAL": False,
                "SECURITY": False,
            },
        },
    )
    assert patch_res.status_code == 200
    prefs = patch_res.json()
    assert prefs["email_enabled"] is True
    assert prefs["category_preferences"]["DISPUTE"] is False
    assert prefs["category_preferences"]["FINANCIAL"] is True
    assert prefs["category_preferences"]["SECURITY"] is True

    async with factory() as s:
        skipped = await create_in_app_notification(
            s,
            recipient_id=ch.id,
            dispute_id=None,
            notification_type=NotificationType.DISPUTE_SUBMITTED,
            message="Should be skipped",
            respect_preferences=True,
        )
        kept = await create_in_app_notification(
            s,
            recipient_id=ch.id,
            dispute_id=None,
            notification_type=NotificationType.PROVISIONAL_CREDIT_POSTED,
            message="Critical financial alert",
            respect_preferences=True,
        )
        await s.commit()
        assert skipped is None
        assert kept is not None


@pytest.mark.asyncio
async def test_celery_notification_delivery_and_retry(phase7_env, monkeypatch) -> None:
    _, factory = phase7_env
    user = await _create_user_with_role(
        factory, email="celery@resolviq.com", full_name="Celery User", role_code=RoleCode.CARDHOLDER
    )

    async with factory() as s:
        notif_ok = await create_in_app_notification(
            s,
            recipient_id=user.id,
            dispute_id=None,
            notification_type=NotificationType.DISPUTE_SUBMITTED,
            message="Email delivery",
            channel=NotificationChannel.EMAIL,
            idempotency_key="celery-email-ok",
        )
        notif_fail = await create_in_app_notification(
            s,
            recipient_id=user.id,
            dispute_id=None,
            notification_type=NotificationType.DISPUTE_SUBMITTED,
            message="Email permanent fail",
            channel=NotificationChannel.EMAIL,
            idempotency_key="celery-email-fail",
        )
        await s.commit()

    orig_url = settings.DATABASE_URL
    monkeypatch.setattr(settings, "DATABASE_URL", TEST_DATABASE_URL)
    celery_app.conf.task_always_eager = True
    try:
        MockEmailDeliveryAdapter.configure(fail_mode=None)
        res_ok = await asyncio.to_thread(
            lambda: deliver_notification_task.apply(args=[str(notif_ok.id)]).get()
        )
        assert res_ok["delivery_status"] == NotificationDeliveryStatus.SENT.value

        MockEmailDeliveryAdapter.configure(fail_mode="permanent")
        res_fail = await asyncio.to_thread(
            lambda: deliver_notification_task.apply(args=[str(notif_fail.id)]).get()
        )
        assert res_fail["delivery_status"] == NotificationDeliveryStatus.FAILED.value
    finally:
        celery_app.conf.task_always_eager = False
        monkeypatch.setattr(settings, "DATABASE_URL", orig_url)
        MockEmailDeliveryAdapter.configure(fail_mode=None)


@pytest.mark.asyncio
async def test_analytics_reports_csv_injection_and_audit_rbac(phase7_env) -> None:
    client, factory = phase7_env
    ch = await _create_user_with_role(
        factory, email="ch_rep@resolviq.com", full_name="CH Rep", role_code=RoleCode.CARDHOLDER
    )
    analyst = await _create_user_with_role(
        factory, email="an_rep@resolviq.com", full_name="Analyst Rep", role_code=RoleCode.DISPUTE_ANALYST
    )
    ops = await _create_user_with_role(
        factory, email="ops_rep@resolviq.com", full_name="Ops Manager", role_code=RoleCode.OPERATIONS_MANAGER
    )

    # Seed dispute with formula-injection merchant name & PAN-like digits
    await _seed_dispute(
        factory,
        cardholder_user_id=ch.id,
        analyst_id=analyst.id,
        merchant_name="=CMD('calc') 4111222233334444",
        amount=Decimal("250.50"),
    )

    ch_tok = await _login(client, "ch_rep@resolviq.com")
    an_tok = await _login(client, "an_rep@resolviq.com")
    ops_tok = await _login(client, "ops_rep@resolviq.com")

    # RBAC checks: cardholder & analyst denied on analytics/reports/audit
    for tok in (ch_tok, an_tok):
        assert (
            await client.get(
                "/api/v1/analytics/overview", headers={"Authorization": f"Bearer {tok}"}
            )
        ).status_code == 403
        assert (
            await client.get(
                "/api/v1/reports/DISPUTE_SUMMARY/export",
                headers={"Authorization": f"Bearer {tok}"},
            )
        ).status_code == 403
        assert (
            await client.get(
                "/api/v1/audit-logs", headers={"Authorization": f"Bearer {tok}"}
            )
        ).status_code == 403

    # Operations Manager analytics overview
    ov = await client.get(
        "/api/v1/analytics/overview", headers={"Authorization": f"Bearer {ops_tok}"}
    )
    assert ov.status_code == 200
    ov_data = ov.json()
    assert ov_data["disputes"]["total_disputes"] == 1
    assert ov_data["disputes"]["open_disputes"] == 1
    assert ov_data["sla"]["total_sla_cases"] == 1
    assert len(ov_data["workforce"]["analyst_workloads"]) == 1

    # Verify all 10 report types preview cleanly
    for rt in ReportType:
        prev = await client.get(
            f"/api/v1/reports/{rt.value}/preview",
            headers={"Authorization": f"Bearer {ops_tok}"},
        )
        assert prev.status_code == 200, f"Failed preview for {rt.value}: {prev.text}"
        assert prev.json()["report_type"] == rt.value

    # Verify CSV export formula injection protection, PAN masking, and AuditLog entry
    csv_res = await client.get(
        "/api/v1/reports/DISPUTE_SUMMARY/export",
        headers={"Authorization": f"Bearer {ops_tok}"},
    )
    assert csv_res.status_code == 200
    assert "text/csv" in csv_res.headers["content-type"]

    reader = csv.DictReader(io.StringIO(csv_res.text))
    rows = list(reader)
    assert len(rows) == 1
    merchant_cell = rows[0]["merchant_name"]
    assert merchant_cell.startswith("'=")
    assert "4111222233334444" not in merchant_cell
    assert "****MASKED****" in merchant_cell

    # Formula helper unit checks
    assert sanitize_csv_cell("+1+1") == "'+1+1"
    assert sanitize_csv_cell("-2+2") == "'-2+2"
    assert sanitize_csv_cell("@SUM(A1)") == "'@SUM(A1)"

    # Audit log endpoint records REPORT_EXPORTED
    audit_res = await client.get(
        "/api/v1/audit-logs?action=REPORT_EXPORTED",
        headers={"Authorization": f"Bearer {ops_tok}"},
    )
    assert audit_res.status_code == 200
    assert audit_res.json()["total"] == 1
    assert audit_res.json()["items"][0]["action"] == "REPORT_EXPORTED"
