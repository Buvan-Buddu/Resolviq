from fastapi import APIRouter, Depends, Request
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.rbac import AuthenticatedPrincipal, Permission, require_permissions
from app.database.session import get_db
from app.schemas.auth import AuthenticatedUserResponse
from app.schemas.user import UserUpdate
from app.services.auth_service import build_authenticated_user_response
from app.services.user_service import update_own_profile

router = APIRouter(prefix="/users", tags=["Users"])


@router.get("/me", response_model=AuthenticatedUserResponse, summary="Get current user profile")
async def read_own_profile(
    principal: AuthenticatedPrincipal = Depends(require_permissions(Permission.PROFILE_READ_OWN)),
) -> AuthenticatedUserResponse:
    return build_authenticated_user_response(principal.user)


@router.patch("/me", response_model=AuthenticatedUserResponse, summary="Update current user profile")
async def patch_own_profile(
    payload: UserUpdate,
    request: Request,
    principal: AuthenticatedPrincipal = Depends(require_permissions(Permission.PROFILE_UPDATE_OWN)),
    db: AsyncSession = Depends(get_db),
) -> AuthenticatedUserResponse:
    return await update_own_profile(db, principal.user, payload, request=request)
