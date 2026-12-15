from unittest.mock import AsyncMock, patch

from httpx import AsyncClient

from app.core.security import create_access_token, decode_token, hash_password, verify_password


async def test_health_endpoint_returns_ok_when_dependencies_connected(
    async_client: AsyncClient,
) -> None:
    with (
        patch("app.api.v1.health.check_database_connection", new=AsyncMock(return_value=True)),
        patch("app.api.v1.health.check_redis_connection", new=AsyncMock(return_value=True)),
    ):
        response = await async_client.get("/api/v1/health")

    assert response.status_code == 200
    payload = response.json()
    assert payload["status"] == "ok"
    assert payload["service"] == "ResolvIQ"
    assert payload["dependencies"]["database"] == "connected"
    assert payload["dependencies"]["redis"] == "connected"


async def test_health_endpoint_returns_degraded_when_dependency_unavailable(
    async_client: AsyncClient,
) -> None:
    with (
        patch("app.api.v1.health.check_database_connection", new=AsyncMock(return_value=False)),
        patch("app.api.v1.health.check_redis_connection", new=AsyncMock(return_value=True)),
    ):
        response = await async_client.get("/api/v1/health")

    assert response.status_code == 200
    payload = response.json()
    assert payload["status"] == "degraded"
    assert payload["dependencies"]["database"] == "unavailable"
    assert payload["dependencies"]["redis"] == "connected"


def test_security_foundation_password_hashing_and_jwt() -> None:
    hashed = hash_password("StrongPass!2026")
    assert hashed != "StrongPass!2026"
    assert verify_password("StrongPass!2026", hashed) is True
    assert verify_password("WrongPass", hashed) is False

    token = create_access_token(subject="user-123")
    decoded = decode_token(token)
    assert decoded["sub"] == "user-123"
    assert decoded["type"] == "access"
