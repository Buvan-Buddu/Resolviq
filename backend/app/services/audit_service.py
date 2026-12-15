import uuid
from typing import Any

from fastapi import Request
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.audit import AuditLog


def extract_request_metadata(request: Request | None) -> dict[str, Any] | None:
    """Extract safe request metadata (IP and user-agent) without sensitive headers or tokens."""
    if request is None:
        return None
    return {
        "ip_address": request.client.host if request.client else None,
        "user_agent": request.headers.get("user-agent"),
        "method": request.method,
        "path": request.url.path,
    }


async def record_audit_log(
    session: AsyncSession,
    *,
    action: str,
    entity_type: str,
    entity_id: uuid.UUID,
    actor_id: uuid.UUID | None = None,
    before_data: dict[str, Any] | None = None,
    after_data: dict[str, Any] | None = None,
    request: Request | None = None,
) -> AuditLog:
    """Persist an immutable audit log entry within the active database transaction."""
    entry = AuditLog(
        actor_id=actor_id,
        action=action,
        entity_type=entity_type,
        entity_id=entity_id,
        before_data=before_data,
        after_data=after_data,
        request_metadata=extract_request_metadata(request),
    )
    session.add(entry)
    await session.flush()
    return entry
