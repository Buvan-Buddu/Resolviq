import uuid

from fastapi import APIRouter, Depends, Request
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.rbac import AuthenticatedPrincipal, Permission, require_permissions
from app.database.session import get_db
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
