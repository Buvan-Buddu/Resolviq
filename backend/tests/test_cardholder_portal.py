import asyncio
import base64
import os
import uuid
from collections.abc import AsyncIterator
from datetime import datetime, timedelta, timezone
from decimal import Decimal

import pytest
from httpx import ASGITransport, AsyncClient
from sqlalchemy import select, text
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from app.core.config import settings
from app.core.redis import redis_client
from app.database.seed import seed_initial_data
from app.database.session import get_db
from app.integrations.evidence_storage import LocalEvidenceStorageAdapter
from app.main import app
from app.models.audit import AuditLog
from app.models.card import Card, Cardholder
from app.models.enums import CardStatus, CardType, ReasonCodeType, TransactionStatus
from app.models.transaction import Transaction
from app.services import dispute_service, evidence_service

TEST_DATABASE_URL = os.getenv(
    "TEST_DATABASE_URL",
    "postgresql+asyncpg://resolviq:changeme_local_dev_only@localhost:5432/resolviq_test_db",
)


@pytest.fixture
async def portal_env(tmp_path):
    engine = create_async_engine(TEST_DATABASE_URL, echo=False)
    async with engine.begin() as conn:
        await conn.execute(
            text(
                "TRUNCATE TABLE audit_logs, sla_events, case_actions, case_notes, evidences, "
                "dispute_cases, transactions, cards, cardholders, password_reset_tokens, "
                "auth_sessions, user_roles, users RESTART IDENTITY CASCADE"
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

    # Redirect evidence storage to isolated temp directory for tests
    test_storage = LocalEvidenceStorageAdapter(base_dir=tmp_path / "evidence")
    orig_dispute_storage = dispute_service.evidence_storage
    orig_evidence_storage = evidence_service.evidence_storage
    dispute_service.evidence_storage = test_storage
    evidence_service.evidence_storage = test_storage

    keys = await redis_client.keys("rate:*")
    if keys:
        await redis_client.delete(*keys)

    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as ac:
        yield ac, session_factory

    dispute_service.evidence_storage = orig_dispute_storage
    evidence_service.evidence_storage = orig_evidence_storage
    await redis_client.aclose()
    app.dependency_overrides.clear()
    await engine.dispose()


async def _register_and_login(client: AsyncClient, email: str, name: str) -> tuple[str, uuid.UUID]:
    reg = await client.post(
        "/api/v1/auth/register",
        json={"email": email, "full_name": name, "password": "StrongPassword!2026"},
    )
    assert reg.status_code == 201
    cardholder_id = uuid.UUID(reg.json()["cardholder_id"])

    login = await client.post(
        "/api/v1/auth/login",
        json={"email": email, "password": "StrongPassword!2026"},
    )
    assert login.status_code == 200
    return login.json()["access_token"], cardholder_id


async def _seed_card_and_transactions(
    session_factory,
    cardholder_id: uuid.UUID,
    suffix: str,
) -> tuple[Card, Transaction, Transaction, Transaction]:
    now = datetime.now(timezone.utc)
    async with session_factory() as db:
        card = Card(
            cardholder_id=cardholder_id,
            masked_pan=f"****-****-****-{suffix[:4]}",
            last_four=suffix[:4],
            card_type=CardType.CREDIT,
            expiry_month=10,
            expiry_year=2029,
            status=CardStatus.ACTIVE,
        )
        db.add(card)
        await db.flush()

        tx_eligible = Transaction(
            card_id=card.id,
            external_tx_ref=f"EXT-ELIG-{suffix}",
            merchant_name="Nordic Electronics",
            merchant_category_code="5732",
            merchant_country="USA",
            amount=Decimal("299.50"),
            currency="USD",
            transaction_date=now - timedelta(days=10),
            posting_date=now - timedelta(days=9),
            status=TransactionStatus.POSTED,
        )
        tx_too_old = Transaction(
            card_id=card.id,
            external_tx_ref=f"EXT-OLD-{suffix}",
            merchant_name="Old Merchant",
            amount=Decimal("85.00"),
            currency="USD",
            transaction_date=now - timedelta(days=135),
            posting_date=now - timedelta(days=130),
            status=TransactionStatus.POSTED,
        )
        tx_pending = Transaction(
            card_id=card.id,
            external_tx_ref=f"EXT-PEND-{suffix}",
            merchant_name="Pending Cafe",
            amount=Decimal("18.25"),
            currency="USD",
            transaction_date=now - timedelta(days=1),
            posting_date=now - timedelta(days=1),
            status=TransactionStatus.PENDING,
        )
        db.add_all([tx_eligible, tx_too_old, tx_pending])
        await db.commit()
        return card, tx_eligible, tx_too_old, tx_pending


def _sample_pdf_b64() -> str:
    return base64.b64encode(b"%PDF-1.4 sample evidence content").decode("ascii")


async def test_cards_transactions_and_ownership_isolation(portal_env) -> None:
    client, session_factory = portal_env
    tok1, ch1_id = await _register_and_login(client, "ch1@example.com", "Cardholder One")
    tok2, ch2_id = await _register_and_login(client, "ch2@example.com", "Cardholder Two")

    card1, tx_elig, tx_old, tx_pend = await _seed_card_and_transactions(session_factory, ch1_id, "1111")
    card2, tx2_elig, _, _ = await _seed_card_and_transactions(session_factory, ch2_id, "2222")

    # Cardholder 1 sees own card, blocked from Cardholder 2's card
    cards_res = await client.get("/api/v1/cards", headers={"Authorization": f"Bearer {tok1}"})
    assert cards_res.status_code == 200
    assert len(cards_res.json()) == 1
    assert cards_res.json()[0]["last_four"] == "1111"

    other_card = await client.get(f"/api/v1/cards/{card2.id}", headers={"Authorization": f"Bearer {tok1}"})
    assert other_card.status_code == 403

    # Cardholder 1 sees own transactions, blocked from Cardholder 2's transaction
    txs_res = await client.get("/api/v1/transactions", headers={"Authorization": f"Bearer {tok1}"})
    assert txs_res.status_code == 200
    assert txs_res.json()["total"] == 3

    other_tx = await client.get(f"/api/v1/transactions/{tx2_elig.id}", headers={"Authorization": f"Bearer {tok1}"})
    assert other_tx.status_code == 403

    # Eligibility checks: within 120 days POSTED -> True; >120 days -> False; PENDING -> False
    e1 = await client.get(
        f"/api/v1/transactions/{tx_elig.id}/dispute-eligibility",
        headers={"Authorization": f"Bearer {tok1}"},
    )
    assert e1.status_code == 200 and e1.json()["eligible"] is True

    e_old = await client.get(
        f"/api/v1/transactions/{tx_old.id}/dispute-eligibility",
        headers={"Authorization": f"Bearer {tok1}"},
    )
    assert e_old.status_code == 200 and e_old.json()["eligible"] is False
    assert "120-day" in e_old.json()["reason"]

    e_pend = await client.get(
        f"/api/v1/transactions/{tx_pend.id}/dispute-eligibility",
        headers={"Authorization": f"Bearer {tok1}"},
    )
    assert e_pend.status_code == 200 and e_pend.json()["eligible"] is False
    assert "POSTED" in e_pend.json()["reason"]

    # Dashboard uses real counts
    dash = await client.get("/api/v1/cardholder/dashboard", headers={"Authorization": f"Bearer {tok1}"})
    assert dash.status_code == 200
    assert dash.json()["total_cards"] == 1
    assert dash.json()["total_recent_transactions"] == 3
    assert dash.json()["eligible_transactions"] == 1


async def test_reason_codes_gnr_validation_and_dispute_submission(portal_env) -> None:
    client, session_factory = portal_env
    tok1, ch1_id = await _register_and_login(client, "submitter@example.com", "Submitter")
    tok2, _ = await _register_and_login(client, "other@example.com", "Other User")
    _, tx_elig, _, _ = await _seed_card_and_transactions(session_factory, ch1_id, "3333")

    # All 6 reason codes load from PostgreSQL
    rc_res = await client.get("/api/v1/reason-codes", headers={"Authorization": f"Bearer {tok1}"})
    assert rc_res.status_code == 200
    codes = {r["code"]: r for r in rc_res.json()}
    assert len(codes) == 6
    gnr = codes[ReasonCodeType.GOODS_NOT_RECEIVED.value]

    # Missing expected_delivery_date -> 422
    bad_gnr = await client.post(
        "/api/v1/disputes",
        headers={"Authorization": f"Bearer {tok1}"},
        json={
            "transaction_id": str(tx_elig.id),
            "reason_code_id": gnr["id"],
            "dispute_amount": "299.50",
            "description": "Package never arrived at my address.",
            "reason_details": {},
            "initial_evidence": [],
        },
    )
    assert bad_gnr.status_code == 422

    # Has reason_details but missing required evidence -> 422
    missing_ev = await client.post(
        "/api/v1/disputes",
        headers={"Authorization": f"Bearer {tok1}"},
        json={
            "transaction_id": str(tx_elig.id),
            "reason_code_id": gnr["id"],
            "dispute_amount": "299.50",
            "description": "Package never arrived at my address.",
            "reason_details": {
                "expected_delivery_date": "2026-12-01",
                "merchant_contact_date": "2026-12-05",
            },
            "initial_evidence": [
                {
                    "evidence_type": "ORDER_CONFIRMATION",
                    "file_name": "order.pdf",
                    "content_type": "application/pdf",
                    "content_base64": _sample_pdf_b64(),
                }
            ],
        },
    )
    assert missing_ev.status_code == 422
    assert "Missing required evidence" in missing_ev.json()["detail"]

    # Complete valid submission succeeds
    ok_res = await client.post(
        "/api/v1/disputes",
        headers={"Authorization": f"Bearer {tok1}"},
        json={
            "transaction_id": str(tx_elig.id),
            "reason_code_id": gnr["id"],
            "dispute_amount": "299.50",
            "description": "Package never arrived at my address despite follow-ups.",
            "reason_details": {
                "expected_delivery_date": "2026-12-01",
                "merchant_contact_date": "2026-12-05",
            },
            "initial_evidence": [
                {
                    "evidence_type": "ORDER_CONFIRMATION",
                    "file_name": "order.pdf",
                    "content_type": "application/pdf",
                    "content_base64": _sample_pdf_b64(),
                },
                {
                    "evidence_type": "MERCHANT_CORRESPONDENCE",
                    "file_name": "email.pdf",
                    "content_type": "application/pdf",
                    "content_base64": _sample_pdf_b64(),
                },
            ],
        },
    )
    assert ok_res.status_code == 201, ok_res.text
    dispute = ok_res.json()
    assert dispute["case_reference"].startswith("DSP-")
    assert dispute["status"] == "SUBMITTED"
    assert dispute["sla_started_at"] is not None
    assert dispute["sla_due_at"] is not None
    assert len(dispute["evidences"]) == 2
    assert len(dispute["timeline"]) == 1

    # Duplicate open dispute rejected with 409 and existing_case_reference
    dup_res = await client.post(
        "/api/v1/disputes",
        headers={"Authorization": f"Bearer {tok1}"},
        json={
            "transaction_id": str(tx_elig.id),
            "reason_code_id": gnr["id"],
            "dispute_amount": "299.50",
            "description": "Duplicate submission attempt.",
            "reason_details": {
                "expected_delivery_date": "2026-12-01",
                "merchant_contact_date": "2026-12-05",
            },
            "initial_evidence": [
                {
                    "evidence_type": "ORDER_CONFIRMATION",
                    "file_name": "order.pdf",
                    "content_type": "application/pdf",
                    "content_base64": _sample_pdf_b64(),
                },
                {
                    "evidence_type": "MERCHANT_CORRESPONDENCE",
                    "file_name": "email.pdf",
                    "content_type": "application/pdf",
                    "content_base64": _sample_pdf_b64(),
                },
            ],
        },
    )
    assert dup_res.status_code == 409
    assert dup_res.json()["detail"]["existing_case_reference"] == dispute["case_reference"]

    # Another cardholder cannot access the dispute or its evidence
    assert (
        await client.get(
            f"/api/v1/disputes/{dispute['id']}",
            headers={"Authorization": f"Bearer {tok2}"},
        )
    ).status_code == 403

    ev_id = dispute["evidences"][0]["id"]
    assert (
        await client.get(
            f"/api/v1/disputes/{dispute['id']}/evidence/{ev_id}/download",
            headers={"Authorization": f"Bearer {tok2}"},
        )
    ).status_code == 403

    # Audit log recorded DISPUTE_SUBMITTED
    async with session_factory() as db:
        audit = await db.scalar(select(AuditLog).where(AuditLog.action == "DISPUTE_SUBMITTED"))
        assert audit is not None


async def test_evidence_upload_validation_and_concurrent_disputes(portal_env) -> None:
    client, session_factory = portal_env
    tok1, ch1_id = await _register_and_login(client, "ev@example.com", "Evidence User")
    tok2, _ = await _register_and_login(client, "ev2@example.com", "Other User")
    _, tx_elig, _, _ = await _seed_card_and_transactions(session_factory, ch1_id, "4444")

    rc_res = await client.get("/api/v1/reason-codes", headers={"Authorization": f"Bearer {tok1}"})
    fraud = next(r for r in rc_res.json() if r["code"] == ReasonCodeType.FRAUD.value)

    payload = {
        "transaction_id": str(tx_elig.id),
        "reason_code_id": fraud["id"],
        "dispute_amount": "299.50",
        "description": "Unauthorized card charge detected on statement.",
        "reason_details": {},
        "initial_evidence": [
            {
                "evidence_type": "CARDHOLDER_DECLARATION",
                "file_name": "declaration.pdf",
                "content_type": "application/pdf",
                "content_base64": _sample_pdf_b64(),
            }
        ],
    }

    # Concurrent duplicate submissions -> exactly one 201 and one 409
    r1, r2 = await asyncio.gather(
        client.post("/api/v1/disputes", headers={"Authorization": f"Bearer {tok1}"}, json=payload),
        client.post("/api/v1/disputes", headers={"Authorization": f"Bearer {tok1}"}, json=payload),
    )
    statuses = sorted([r1.status_code, r2.status_code])
    assert statuses == [201, 409]
    dispute_id = r1.json()["id"] if r1.status_code == 201 else r2.json()["id"]

    # Invalid file extension rejected
    bad_ext = await client.post(
        f"/api/v1/disputes/{dispute_id}/evidence",
        headers={"Authorization": f"Bearer {tok1}"},
        files={"file": ("malware.exe", b"MZ...", "application/octet-stream")},
    )
    assert bad_ext.status_code == 400

    # Oversized file rejected
    oversized = b"A" * (settings.MAX_EVIDENCE_FILE_SIZE_BYTES + 1)
    too_big = await client.post(
        f"/api/v1/disputes/{dispute_id}/evidence",
        headers={"Authorization": f"Bearer {tok1}"},
        files={"file": ("huge.pdf", oversized, "application/pdf")},
    )
    assert too_big.status_code == 413

    # Unauthorized upload rejected
    unauth_up = await client.post(
        f"/api/v1/disputes/{dispute_id}/evidence",
        headers={"Authorization": f"Bearer {tok2}"},
        files={"file": ("note.txt", b"hello", "text/plain")},
    )
    assert unauth_up.status_code == 403

    # Valid upload + download + delete
    ok_up = await client.post(
        f"/api/v1/disputes/{dispute_id}/evidence",
        headers={"Authorization": f"Bearer {tok1}"},
        files={"file": ("receipt.png", b"\x89PNG\r\n\x1a\n", "image/png")},
        data={"evidence_type": "OTHER"},
    )
    assert ok_up.status_code == 201
    ev_id = ok_up.json()["id"]

    dl = await client.get(
        f"/api/v1/disputes/{dispute_id}/evidence/{ev_id}/download",
        headers={"Authorization": f"Bearer {tok1}"},
    )
    assert dl.status_code == 200
    assert dl.content == b"\x89PNG\r\n\x1a\n"

    del_res = await client.delete(
        f"/api/v1/disputes/{dispute_id}/evidence/{ev_id}",
        headers={"Authorization": f"Bearer {tok1}"},
    )
    assert del_res.status_code == 200
