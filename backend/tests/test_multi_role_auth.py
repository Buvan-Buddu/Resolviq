import os
import uuid
from collections.abc import AsyncIterator

import pytest
from httpx import ASGITransport, AsyncClient
from sqlalchemy import select, text
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from app.core.redis import redis_client
from app.core.security import hash_password
from app.database.seed import seed_initial_data
from app.database.session import get_db
from app.main import app
from app.models.card import Cardholder
from app.models.enums import RoleCode
from app.models.user import Role, User, UserRole

TEST_DATABASE_URL = os.getenv(
    "TEST_DATABASE_URL",
    "postgresql+asyncpg://resolviq:changeme_local_dev_only@localhost:5432/resolviq_test_db",
)


@pytest.fixture
async def multi_role_env():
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


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("role_code", "allowed_endpoint", "denied_endpoint"),
    [
        (RoleCode.CARDHOLDER, "/api/v1/cardholder/dashboard", "/api/v1/analyst/dashboard"),
        (RoleCode.DISPUTE_ANALYST, "/api/v1/analyst/dashboard", "/api/v1/supervisor/overview"),
        (RoleCode.DISPUTE_SUPERVISOR, "/api/v1/supervisor/overview", "/api/v1/operations/dashboard"),
        (RoleCode.OPERATIONS_MANAGER, "/api/v1/operations/dashboard", "/api/v1/admin/users"),
        (RoleCode.ADMINISTRATOR, "/api/v1/admin/users", "/api/v1/cardholder/dashboard"),
    ],
)
async def test_all_five_roles_common_login_me_refresh_and_rbac(
    multi_role_env,
    role_code: RoleCode,
    allowed_endpoint: str,
    denied_endpoint: str,
) -> None:
    client, factory = multi_role_env
    email = f"{role_code.value.lower()}@resolviq.com"
    async with factory() as s:
        user = User(
            email=email,
            password_hash=hash_password("StrongPass123!"),
            full_name=f"{role_code.value} User",
            is_active=True,
        )
        s.add(user)
        await s.flush()
        role = (await s.execute(select(Role).where(Role.code == role_code))).scalar_one()
        s.add(UserRole(user_id=user.id, role_id=role.id))
        if role_code == RoleCode.CARDHOLDER:
            s.add(Cardholder(user_id=user.id, customer_ref=f"CUST-{uuid.uuid4().hex[:6].upper()}"))
        await s.commit()

    # Common login endpoint works for all 5 roles
    login_res = await client.post(
        "/api/v1/auth/login",
        json={"email": email, "password": "StrongPass123!"},
    )
    assert login_res.status_code == 200, login_res.text
    token = login_res.json()["access_token"]
    assert role_code.value in login_res.json()["user"]["roles"]

    # Backend /auth/me returns authoritative roles
    me_res = await client.get(
        "/api/v1/auth/me", headers={"Authorization": f"Bearer {token}"}
    )
    assert me_res.status_code == 200
    assert role_code.value in me_res.json()["roles"]

    # Refresh token rotation succeeds using cookie set at login
    refresh_res = await client.post("/api/v1/auth/refresh")
    assert refresh_res.status_code == 200
    rotated_token = refresh_res.json()["access_token"]
    assert rotated_token != token

    # Allowed role endpoint succeeds; unauthorized endpoint returns 403
    ok_res = await client.get(
        allowed_endpoint, headers={"Authorization": f"Bearer {rotated_token}"}
    )
    assert ok_res.status_code == 200, ok_res.text

    denied_res = await client.get(
        denied_endpoint, headers={"Authorization": f"Bearer {rotated_token}"}
    )
    assert denied_res.status_code == 403


@pytest.mark.asyncio
async def test_invalid_role_assignment_and_public_registration_restrictions(
    multi_role_env,
) -> None:
    client, factory = multi_role_env
    # Public registration always assigns CARDHOLDER only, even if extra role fields are sent
    reg = await client.post(
        "/api/v1/auth/register",
        json={
            "email": "pub_only@resolviq.com",
            "full_name": "Public User",
            "password": "StrongPass123!",
            "roles": ["ADMINISTRATOR"],
        },
    )
    assert reg.status_code in (201, 422)
    if reg.status_code == 201:
        assert reg.json()["roles"] == ["CARDHOLDER"]

    # Create admin and target user
    async with factory() as s:
        admin = User(
            email="adm_guard@resolviq.com",
            password_hash=hash_password("StrongPass123!"),
            full_name="Admin Guard",
            is_active=True,
        )
        target = User(
            email="target_guard@resolviq.com",
            password_hash=hash_password("StrongPass123!"),
            full_name="Target User",
            is_active=True,
        )
        s.add_all([admin, target])
        await s.flush()
        adm_role = (await s.execute(select(Role).where(Role.code == RoleCode.ADMINISTRATOR))).scalar_one()
        an_role = (await s.execute(select(Role).where(Role.code == RoleCode.DISPUTE_ANALYST))).scalar_one()
        s.add(UserRole(user_id=admin.id, role_id=adm_role.id))
        s.add(UserRole(user_id=target.id, role_id=an_role.id))
        await s.commit()

    adm_login = await client.post(
        "/api/v1/auth/login",
        json={"email": "adm_guard@resolviq.com", "password": "StrongPass123!"},
    )
    adm_tok = adm_login.json()["access_token"]

    # Invalid role code rejected with 422
    bad_role = await client.put(
        f"/api/v1/admin/users/{target.id}/roles",
        headers={"Authorization": f"Bearer {adm_tok}"},
        json={"roles": ["SUPER_ROOT_HACKER"]},
    )
    assert bad_role.status_code == 422

    # Empty role assignment rejected with 422
    empty_role = await client.put(
        f"/api/v1/admin/users/{target.id}/roles",
        headers={"Authorization": f"Bearer {adm_tok}"},
        json={"roles": []},
    )
    assert empty_role.status_code == 422

    # Non-admin cannot assign roles (403)
    tar_login = await client.post(
        "/api/v1/auth/login",
        json={"email": "target_guard@resolviq.com", "password": "StrongPass123!"},
    )
    tar_tok = tar_login.json()["access_token"]
    esc = await client.put(
        f"/api/v1/admin/users/{target.id}/roles",
        headers={"Authorization": f"Bearer {tar_tok}"},
        json={"roles": ["ADMINISTRATOR"]},
    )
    assert esc.status_code == 403
