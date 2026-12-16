import uuid

from fastapi import APIRouter, Depends, Request
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.core.rbac import AuthenticatedPrincipal, Permission, require_permissions
from app.database.session import get_db
from app.models.dispute import ReasonCode
from app.models.sla import SLAConfig
from app.schemas.auth import (
    AdminUserRolesUpdate,
    AdminUserStatusUpdate,
    AuthenticatedUserResponse,
)
from app.services.user_service import (
    get_user_by_id,
    list_all_users,
    update_user_roles,
    update_user_status,
)

router = APIRouter(prefix="/admin", tags=["Administration"])


@router.get(
    "/users",
    response_model=list[AuthenticatedUserResponse],
    summary="List all users (Administrator only)",
)
async def admin_list_users(
    _principal: AuthenticatedPrincipal = Depends(require_permissions(Permission.USERS_MANAGE)),
    db: AsyncSession = Depends(get_db),
) -> list[AuthenticatedUserResponse]:
    return await list_all_users(db)


@router.get(
    "/users/{user_id}",
    response_model=AuthenticatedUserResponse,
    summary="Get user details by ID (Administrator only)",
)
async def admin_get_user(
    user_id: uuid.UUID,
    _principal: AuthenticatedPrincipal = Depends(require_permissions(Permission.USERS_MANAGE)),
    db: AsyncSession = Depends(get_db),
) -> AuthenticatedUserResponse:
    return await get_user_by_id(db, user_id)


@router.patch(
    "/users/{user_id}/status",
    response_model=AuthenticatedUserResponse,
    summary="Activate or deactivate a user account (Administrator only)",
)
async def admin_update_user_status(
    user_id: uuid.UUID,
    payload: AdminUserStatusUpdate,
    request: Request,
    principal: AuthenticatedPrincipal = Depends(require_permissions(Permission.USERS_MANAGE)),
    db: AsyncSession = Depends(get_db),
) -> AuthenticatedUserResponse:
    return await update_user_status(
        db,
        admin_user=principal.user,
        target_user_id=user_id,
        is_active=payload.is_active,
        reason=payload.reason,
        request=request,
    )


@router.put(
    "/users/{user_id}/roles",
    response_model=AuthenticatedUserResponse,
    summary="Assign roles to a user (Administrator only)",
)
async def admin_update_user_roles(
    user_id: uuid.UUID,
    payload: AdminUserRolesUpdate,
    request: Request,
    principal: AuthenticatedPrincipal = Depends(require_permissions(Permission.ROLES_MANAGE)),
    db: AsyncSession = Depends(get_db),
) -> AuthenticatedUserResponse:
    return await update_user_roles(
        db,
        admin_user=principal.user,
        target_user_id=user_id,
        role_codes=payload.roles,
        reason=payload.reason,
        request=request,
    )


@router.get(
    "/reason-codes",
    summary="List all dispute reason codes for administration",
)
async def admin_list_reason_codes(
    _principal: AuthenticatedPrincipal = Depends(require_permissions(Permission.CONFIG_MANAGE)),
    db: AsyncSession = Depends(get_db),
) -> list[dict]:
    rows = (
        await db.execute(select(ReasonCode).order_by(ReasonCode.code.asc()))
    ).scalars().all()
    return [
        {
            "id": str(rc.id),
            "code": rc.code.value,
            "display_name": rc.display_name,
            "description": rc.description,
            "is_active": rc.is_active,
            "default_sla_days": rc.default_sla_days,
            "provisional_credit_eligible": rc.provisional_credit_eligible,
        }
        for rc in rows
    ]


@router.get(
    "/sla-configs",
    summary="List SLA configurations for administration",
)
async def admin_list_sla_configs(
    _principal: AuthenticatedPrincipal = Depends(require_permissions(Permission.CONFIG_MANAGE)),
    db: AsyncSession = Depends(get_db),
) -> list[dict]:
    rows = (
        await db.execute(
            select(SLAConfig, ReasonCode)
            .join(ReasonCode, SLAConfig.reason_code_id == ReasonCode.id)
            .order_by(ReasonCode.code.asc())
        )
    ).all()
    return [
        {
            "id": str(cfg.id),
            "reason_code": rc.code.value,
            "reason_display_name": rc.display_name,
            "sla_duration_hours": cfg.sla_duration_hours,
            "warning_threshold_hours": cfg.warning_threshold_hours,
            "is_active": cfg.is_active,
        }
        for cfg, rc in rows
    ]


@router.get(
    "/system-info",
    summary="Get non-secret system configuration summary (Administrator only)",
)
async def admin_system_info(
    _principal: AuthenticatedPrincipal = Depends(require_permissions(Permission.CONFIG_MANAGE)),
) -> dict:
    return {
        "app_name": settings.APP_NAME,
        "app_env": settings.APP_ENV,
        "write_off_approval_threshold": str(settings.WRITE_OFF_APPROVAL_THRESHOLD),
        "access_token_expire_minutes": settings.ACCESS_TOKEN_EXPIRE_MINUTES,
        "refresh_token_expire_days": settings.REFRESH_TOKEN_EXPIRE_DAYS,
        "login_rate_limit_max_attempts": settings.LOGIN_RATE_LIMIT_MAX_ATTEMPTS,
        "integrations": {
            "card_management": "simulated",
            "card_network": "simulated",
            "email_delivery": "simulated",
            "sms_delivery": "simulated",
        },
    }
