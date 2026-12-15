import hashlib

from fastapi import HTTPException, status

from app.core.config import settings
from app.core.redis import redis_client


def _rate_limit_key(ip_address: str, email: str) -> str:
    email_digest = hashlib.sha256(email.strip().lower().encode("utf-8")).hexdigest()[:16]
    return f"auth:login_attempts:{ip_address}:{email_digest}"


async def check_login_rate_limit(ip_address: str, email: str) -> None:
    """Reject login attempts that exceed the configured Redis sliding window."""
    key = _rate_limit_key(ip_address, email)
    attempts = await redis_client.get(key)
    if attempts is not None and int(attempts) >= settings.LOGIN_RATE_LIMIT_MAX_ATTEMPTS:
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail="Too many failed login attempts. Please try again later.",
        )


async def record_failed_login_attempt(ip_address: str, email: str) -> int:
    """Increment failed login counter in Redis and set expiry window."""
    key = _rate_limit_key(ip_address, email)
    count = await redis_client.incr(key)
    if count == 1:
        await redis_client.expire(key, settings.LOGIN_RATE_LIMIT_WINDOW_SECONDS)
    return int(count)


async def clear_login_rate_limit(ip_address: str, email: str) -> None:
    """Clear failed login counter after successful authentication."""
    key = _rate_limit_key(ip_address, email)
    await redis_client.delete(key)


async def enforce_submission_rate_limit(
    user_id: str,
    action: str,
    *,
    max_requests: int = 20,
    window_seconds: int = 300,
) -> None:
    """Enforce Redis sliding-window rate limit on sensitive submission endpoints."""
    key = f"rate:{action}:{user_id}"
    count = await redis_client.incr(key)
    if count == 1:
        await redis_client.expire(key, window_seconds)
    if int(count) > max_requests:
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail="Too many requests. Please wait before submitting again.",
        )
