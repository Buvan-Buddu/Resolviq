import os
import uuid
from collections.abc import AsyncIterator

import pytest
from httpx import ASGITransport, AsyncClient
from sqlalchemy import select, text
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from app.core.config import settings
from app.core.redis import redis_client
from app.core.security import hash_password
from app.database.seed import seed_initial_data
from app.database.session import get_db
from app.integrations.notification_delivery import reset_delivery_adapter
from app.main import app
from app.models.audit import AuditLog
from app.models.auth import AuthSession
from app.models.enums import RoleCode
from app.models.user import Role, User, UserRole

TEST_DATABASE_URL = os.getenv(
    "TEST_DATABASE_URL",
    "postgresql+asyncpg://resolviq:changeme_local_dev_only@localhost:5432/resolviq_test_db",
)


@pytest.fixture
async def test_db_engine():
    engine = create_async_engine(TEST_DATABASE_URL, echo=False)
    async with engine.begin() as conn:
        await conn.execute(
            text(
                "TRUNCATE TABLE audit_logs, password_reset_tokens, auth_sessions, "
                "user_roles, cardholders, users RESTART IDENTITY CASCADE"
            )
        )
    yield engine
    await engine.dispose()


@pytest.fixture
async def db_session(test_db_engine) -> AsyncIterator[AsyncSession]:
    session_factory = async_sessionmaker(
        bind=test_db_engine,
        class_=AsyncSession,
        expire_on_commit=False,
    )
    async with session_factory() as session:
        await seed_initial_data(session)
        yield session


@pytest.fixture
async def client(test_db_engine) -> AsyncIterator[AsyncClient]:
    session_factory = async_sessionmaker(
        bind=test_db_engine,
        class_=AsyncSession,
        expire_on_commit=False,
    )
    async with session_factory() as seed_session:
        await seed_initial_data(seed_session)

    async def _override_get_db() -> AsyncIterator[AsyncSession]:
        async with session_factory() as session:
            yield session

    app.dependency_overrides[get_db] = _override_get_db
    reset_delivery_adapter.sent_messages.clear()

    # Clear Redis rate-limit keys before each test
    keys = await redis_client.keys("auth:login_attempts:*")
    if keys:
        await redis_client.delete(*keys)

    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as ac:
        yield ac

    await redis_client.aclose()
    app.dependency_overrides.clear()


async def _create_user_with_role(
    db: AsyncSession,
    *,
    email: str,
    password: str,
    role_code: RoleCode,
    is_active: bool = True,
) -> User:
    role = await db.scalar(select(Role).where(Role.code == role_code))
    assert role is not None
    user = User(
        email=email,
        password_hash=hash_password(password),
        full_name=f"{role_code.value} User",
        is_active=is_active,
    )
    db.add(user)
    await db.flush()
    db.add(UserRole(user_id=user.id, role_id=role.id))
    await db.commit()
    return user


async def _login(client: AsyncClient, email: str, password: str) -> dict:
    resp = await client.post("/api/v1/auth/login", json={"email": email, "password": password})
    assert resp.status_code == 200, resp.text
    return resp.json()


async def test_register_cardholder_success_and_duplicate_rejected(client: AsyncClient) -> None:
    payload = {
        "email": "alice@example.com",
        "full_name": "Alice Cardholder",
        "password": "StrongPassword!2026",
        "phone_number": "+15550199",
    }
    res1 = await client.post("/api/v1/auth/register", json=payload)
    assert res1.status_code == 201
    data = res1.json()
    assert data["email"] == "alice@example.com"
    assert data["roles"] == ["CARDHOLDER"]
    assert data["cardholder_id"] is not None
    assert "password_hash" not in data

    # Duplicate registration rejected
    res2 = await client.post("/api/v1/auth/register", json=payload)
    assert res2.status_code == 409


async def test_public_registration_cannot_assign_staff_roles(client: AsyncClient) -> None:
    payload = {
        "email": "escalate@example.com",
        "full_name": "Escalation Attempt",
        "password": "StrongPassword!2026",
        "roles": ["ADMINISTRATOR", "DISPUTE_SUPERVISOR"],
    }
    res = await client.post("/api/v1/auth/register", json=payload)
    assert res.status_code == 201
    assert res.json()["roles"] == ["CARDHOLDER"]


async def test_login_incorrect_password_rate_limit_and_inactive_rejection(
    client: AsyncClient,
    db_session: AsyncSession,
) -> None:
    await client.post(
        "/api/v1/auth/register",
        json={
            "email": "bob@example.com",
            "full_name": "Bob Holder",
            "password": "StrongPassword!2026",
        },
    )

    # Wrong password -> generic 401
    for _ in range(settings.LOGIN_RATE_LIMIT_MAX_ATTEMPTS):
        bad = await client.post(
            "/api/v1/auth/login",
            json={"email": "bob@example.com", "password": "WrongPassword!2026"},
        )
        assert bad.status_code == 401
        assert bad.json()["detail"] == "Invalid email or password."

    # Next attempt hits Redis rate limiter -> 429
    limited = await client.post(
        "/api/v1/auth/login",
        json={"email": "bob@example.com", "password": "StrongPassword!2026"},
    )
    assert limited.status_code == 429

    # Inactive account rejected
    await _create_user_with_role(
        db_session,
        email="inactive@example.com",
        password="StrongPassword!2026",
        role_code=RoleCode.DISPUTE_ANALYST,
        is_active=False,
    )
    inactive_res = await client.post(
        "/api/v1/auth/login",
        json={"email": "inactive@example.com", "password": "StrongPassword!2026"},
    )
    assert inactive_res.status_code == 401


async def test_refresh_rotation_reuse_detection_and_logout(
    client: AsyncClient,
    db_session: AsyncSession,
) -> None:
    await client.post(
        "/api/v1/auth/register",
        json={
            "email": "rotate@example.com",
            "full_name": "Rotate User",
            "password": "StrongPassword!2026",
        },
    )
    login_resp = await client.post(
        "/api/v1/auth/login",
        json={"email": "rotate@example.com", "password": "StrongPassword!2026"},
    )
    assert login_resp.status_code == 200
    cookie1 = login_resp.cookies.get(settings.REFRESH_COOKIE_NAME)
    assert cookie1 is not None

    # First refresh rotates token
    refresh1 = await client.post("/api/v1/auth/refresh", cookies={settings.REFRESH_COOKIE_NAME: cookie1})
    assert refresh1.status_code == 200
    cookie2 = refresh1.cookies.get(settings.REFRESH_COOKIE_NAME)
    assert cookie2 is not None and cookie2 != cookie1

    # Reusing already-rotated cookie1 triggers family revocation -> 401
    reuse = await client.post("/api/v1/auth/refresh", cookies={settings.REFRESH_COOKIE_NAME: cookie1})
    assert reuse.status_code == 401

    # Now cookie2 from the same family is also revoked
    revoked_family = await client.post(
        "/api/v1/auth/refresh",
        cookies={settings.REFRESH_COOKIE_NAME: cookie2},
    )
    assert revoked_family.status_code == 401

    # Verify audit log recorded reuse detection
    reuse_audit = await db_session.scalar(
        select(AuditLog).where(AuditLog.action == "REFRESH_TOKEN_REUSE_DETECTED")
    )
    assert reuse_audit is not None

    # Login again & test logout revocation
    login2 = await client.post(
        "/api/v1/auth/login",
        json={"email": "rotate@example.com", "password": "StrongPassword!2026"},
    )
    cookie3 = login2.cookies.get(settings.REFRESH_COOKIE_NAME)
    assert cookie3 is not None
    logout_res = await client.post("/api/v1/auth/logout", cookies={settings.REFRESH_COOKIE_NAME: cookie3})
    assert logout_res.status_code == 200

    after_logout = await client.post(
        "/api/v1/auth/refresh",
        cookies={settings.REFRESH_COOKIE_NAME: cookie3},
    )
    assert after_logout.status_code == 401

    sessions = (await db_session.scalars(select(AuthSession))).all()
    assert all(s.is_revoked for s in sessions)


async def test_forgot_reset_and_change_password(client: AsyncClient) -> None:
    await client.post(
        "/api/v1/auth/register",
        json={
            "email": "pwreset@example.com",
            "full_name": "Reset User",
            "password": "StrongPassword!2026",
        },
    )

    # Generic response even for unknown email
    unknown = await client.post("/api/v1/auth/forgot-password", json={"email": "nobody@example.com"})
    assert unknown.status_code == 200
    assert len(reset_delivery_adapter.sent_messages) == 0

    known = await client.post("/api/v1/auth/forgot-password", json={"email": "pwreset@example.com"})
    assert known.status_code == 200
    assert len(reset_delivery_adapter.sent_messages) == 1
    raw_token = reset_delivery_adapter.sent_messages[0].reset_token

    reset_ok = await client.post(
        "/api/v1/auth/reset-password",
        json={"token": raw_token, "new_password": "NewStrongPassword!2026"},
    )
    assert reset_ok.status_code == 200

    # Single-use check: reusing reset token fails
    reset_again = await client.post(
        "/api/v1/auth/reset-password",
        json={"token": raw_token, "new_password": "AnotherPassword!2026"},
    )
    assert reset_again.status_code == 400

    # Login with new password & change password
    login_data = await _login(client, "pwreset@example.com", "NewStrongPassword!2026")
    change_res = await client.patch(
        "/api/v1/auth/change-password",
        headers={"Authorization": f"Bearer {login_data['access_token']}"},
        json={
            "current_password": "NewStrongPassword!2026",
            "new_password": "FinalStrongPassword!2026",
        },
    )
    assert change_res.status_code == 200

    final_login = await _login(client, "pwreset@example.com", "FinalStrongPassword!2026")
    assert final_login["user"]["email"] == "pwreset@example.com"


async def test_rbac_all_five_roles_and_ownership_isolation(
    client: AsyncClient,
    db_session: AsyncSession,
) -> None:
    # Unauthenticated rejected
    assert (await client.get("/api/v1/auth/me")).status_code == 401

    # Register two cardholders
    ch1 = (
        await client.post(
            "/api/v1/auth/register",
            json={"email": "ch1@example.com", "full_name": "CH 1", "password": "StrongPassword!2026"},
        )
    ).json()
    ch2 = (
        await client.post(
            "/api/v1/auth/register",
            json={"email": "ch2@example.com", "full_name": "CH 2", "password": "StrongPassword!2026"},
        )
    ).json()

    await _create_user_with_role(
        db_session, email="analyst@example.com", password="StrongPassword!2026", role_code=RoleCode.DISPUTE_ANALYST
    )
    await _create_user_with_role(
        db_session, email="supervisor@example.com", password="StrongPassword!2026", role_code=RoleCode.DISPUTE_SUPERVISOR
    )
    await _create_user_with_role(
        db_session, email="ops@example.com", password="StrongPassword!2026", role_code=RoleCode.OPERATIONS_MANAGER
    )
    await _create_user_with_role(
        db_session, email="admin@example.com", password="StrongPassword!2026", role_code=RoleCode.ADMINISTRATOR
    )

    ch1_tok = (await _login(client, "ch1@example.com", "StrongPassword!2026"))["access_token"]
    analyst_tok = (await _login(client, "analyst@example.com", "StrongPassword!2026"))["access_token"]
    sup_tok = (await _login(client, "supervisor@example.com", "StrongPassword!2026"))["access_token"]
    ops_tok = (await _login(client, "ops@example.com", "StrongPassword!2026"))["access_token"]
    admin_tok = (await _login(client, "admin@example.com", "StrongPassword!2026"))["access_token"]

    # Cardholder ownership isolation
    assert (
        await client.get(
            f"/api/v1/workspaces/cardholder/{ch1['cardholder_id']}",
            headers={"Authorization": f"Bearer {ch1_tok}"},
        )
    ).status_code == 200
    assert (
        await client.get(
            f"/api/v1/workspaces/cardholder/{ch2['cardholder_id']}",
            headers={"Authorization": f"Bearer {ch1_tok}"},
        )
    ).status_code == 403

    # Role workspace isolation
    assert (await client.get("/api/v1/workspaces/analyst", headers={"Authorization": f"Bearer {analyst_tok}"})).status_code == 200
    assert (await client.get("/api/v1/workspaces/analyst", headers={"Authorization": f"Bearer {ch1_tok}"})).status_code == 403

    assert (await client.get("/api/v1/workspaces/supervisor", headers={"Authorization": f"Bearer {sup_tok}"})).status_code == 200
    assert (await client.get("/api/v1/workspaces/supervisor", headers={"Authorization": f"Bearer {analyst_tok}"})).status_code == 403

    assert (await client.get("/api/v1/workspaces/operations", headers={"Authorization": f"Bearer {ops_tok}"})).status_code == 200
    assert (await client.get("/api/v1/workspaces/operations", headers={"Authorization": f"Bearer {sup_tok}"})).status_code == 403

    # Analyst cannot access admin endpoints
    assert (await client.get("/api/v1/admin/users", headers={"Authorization": f"Bearer {analyst_tok}"})).status_code == 403
    assert (await client.get("/api/v1/admin/users", headers={"Authorization": f"Bearer {admin_tok}"})).status_code == 200


async def test_admin_role_management_and_privilege_escalation_guards(
    client: AsyncClient,
    db_session: AsyncSession,
) -> None:
    admin = await _create_user_with_role(
        db_session, email="sysadmin@example.com", password="StrongPassword!2026", role_code=RoleCode.ADMINISTRATOR
    )
    target = await _create_user_with_role(
        db_session, email="staff@example.com", password="StrongPassword!2026", role_code=RoleCode.DISPUTE_ANALYST
    )

    admin_tok = (await _login(client, "sysadmin@example.com", "StrongPassword!2026"))["access_token"]
    staff_tok = (await _login(client, "staff@example.com", "StrongPassword!2026"))["access_token"]

    # Non-admin cannot assign roles
    esc = await client.put(
        f"/api/v1/admin/users/{target.id}/roles",
        headers={"Authorization": f"Bearer {staff_tok}"},
        json={"roles": ["ADMINISTRATOR"]},
    )
    assert esc.status_code == 403

    # Admin cannot modify own roles
    self_mod = await client.put(
        f"/api/v1/admin/users/{admin.id}/roles",
        headers={"Authorization": f"Bearer {admin_tok}"},
        json={"roles": ["DISPUTE_ANALYST"]},
    )
    assert self_mod.status_code == 403

    # Admin cannot deactivate self
    self_deact = await client.patch(
        f"/api/v1/admin/users/{admin.id}/status",
        headers={"Authorization": f"Bearer {admin_tok}"},
        json={"is_active": False},
    )
    assert self_deact.status_code == 400

    # Admin can promote another user & deactivate/reactivate them
    promote = await client.put(
        f"/api/v1/admin/users/{target.id}/roles",
        headers={"Authorization": f"Bearer {admin_tok}"},
        json={"roles": ["DISPUTE_SUPERVISOR"], "reason": "Promotion"},
    )
    assert promote.status_code == 200
    assert promote.json()["roles"] == ["DISPUTE_SUPERVISOR"]

    deact = await client.patch(
        f"/api/v1/admin/users/{target.id}/status",
        headers={"Authorization": f"Bearer {admin_tok}"},
        json={"is_active": False, "reason": "Leave"},
    )
    assert deact.status_code == 200
    assert deact.json()["is_active"] is False
