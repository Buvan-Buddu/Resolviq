from datetime import datetime, timezone

from fastapi import APIRouter

from app.core.config import settings
from app.core.redis import check_redis_connection
from app.database.session import check_database_connection
from app.schemas.health import DependencyStatus, HealthResponse

router = APIRouter(tags=["Health"])


@router.get("/health", response_model=HealthResponse, summary="Service health check")
async def health_check() -> HealthResponse:
    """Return service status and dependency connectivity."""
    db_ok = await check_database_connection()
    redis_ok = await check_redis_connection()

    status = "ok" if (db_ok and redis_ok) else "degraded"
    return HealthResponse(
        status=status,
        service=settings.APP_NAME,
        version=settings.APP_VERSION,
        environment=settings.APP_ENV,
        timestamp=datetime.now(timezone.utc),
        dependencies=DependencyStatus(
            database="connected" if db_ok else "unavailable",
            redis="connected" if redis_ok else "unavailable",
        ),
    )
