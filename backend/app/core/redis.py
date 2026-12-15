import redis.asyncio as aioredis

from app.core.config import settings

redis_client: aioredis.Redis = aioredis.from_url(
    settings.REDIS_URL,
    encoding="utf-8",
    decode_responses=True,
)


async def check_redis_connection() -> bool:
    """Verify Redis connectivity with a PING command."""
    try:
        return bool(await redis_client.ping())
    except Exception:
        return False
