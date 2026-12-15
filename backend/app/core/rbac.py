import uuid
from dataclasses import dataclass
from enum import StrEnum
from typing import Callable

import jwt
from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.core.security import decode_token
from app.database.session import get_db
from app.models.enums import RoleCode
from app.models.user import User, UserRole


class Permission(StrEnum):
    PROFILE_READ_OWN = "profile:read_own"
    PROFILE_UPDATE_OWN = "profile:update_own"
    CARDS_READ_OWN = "cards:read_own"
    TRANSACTIONS_READ_OWN = "transactions:read_own"
    DISPUTES_READ_OWN = "disputes:read_own"
    DISPUTES_CREATE_OWN = "disputes:create_own"

    CASES_READ_ASSIGNED = "cases:read_assigned"
    CASES_NOTE_ADD = "cases:note_add"
    CASES_OPERATE = "cases:operate"
    CREDITS_READ_OWN = "credits:read_own"
    CREDITS_OPERATE = "credits:operate"
    NETWORK_OPERATE = "network:operate"
    RECONCILIATION_READ = "reconciliation:read"

    QUEUES_READ = "queues:read"
    CASES_READ_TEAM = "cases:read_team"
    CASES_REASSIGN = "cases:reassign"
    APPROVALS_REVIEW = "approvals:review"

    REPORTS_READ_OPERATIONAL = "reports:read_operational"
    METRICS_READ_ORG = "metrics:read_org"
    MANAGEMENT_OPERATE = "management:operate"

    USERS_MANAGE = "users:manage"
    ROLES_MANAGE = "roles:manage"
    CONFIG_MANAGE = "config:manage"
    ADMIN_OPERATE = "admin:operate"


ROLE_PERMISSIONS: dict[RoleCode, frozenset[Permission]] = {
    RoleCode.CARDHOLDER: frozenset(
        {
            Permission.PROFILE_READ_OWN,
            Permission.PROFILE_UPDATE_OWN,
            Permission.CARDS_READ_OWN,
            Permission.TRANSACTIONS_READ_OWN,
            Permission.DISPUTES_READ_OWN,
            Permission.DISPUTES_CREATE_OWN,
            Permission.CREDITS_READ_OWN,
        }
    ),
    RoleCode.DISPUTE_ANALYST: frozenset(
        {
            Permission.PROFILE_READ_OWN,
            Permission.PROFILE_UPDATE_OWN,
            Permission.CASES_READ_ASSIGNED,
            Permission.CASES_NOTE_ADD,
            Permission.CASES_OPERATE,
            Permission.CREDITS_OPERATE,
            Permission.NETWORK_OPERATE,
        }
    ),
    RoleCode.DISPUTE_SUPERVISOR: frozenset(
        {
            Permission.PROFILE_READ_OWN,
            Permission.PROFILE_UPDATE_OWN,
            Permission.QUEUES_READ,
            Permission.CASES_READ_ASSIGNED,
            Permission.CASES_READ_TEAM,
            Permission.CASES_NOTE_ADD,
            Permission.CASES_OPERATE,
            Permission.CASES_REASSIGN,
            Permission.APPROVALS_REVIEW,
            Permission.CREDITS_OPERATE,
            Permission.NETWORK_OPERATE,
        }
    ),
    RoleCode.OPERATIONS_MANAGER: frozenset(
        {
            Permission.PROFILE_READ_OWN,
            Permission.PROFILE_UPDATE_OWN,
            Permission.REPORTS_READ_OPERATIONAL,
            Permission.METRICS_READ_ORG,
            Permission.MANAGEMENT_OPERATE,
            Permission.RECONCILIATION_READ,
        }
    ),
    RoleCode.ADMINISTRATOR: frozenset(
        {
            Permission.PROFILE_READ_OWN,
            Permission.PROFILE_UPDATE_OWN,
            Permission.USERS_MANAGE,
            Permission.ROLES_MANAGE,
            Permission.CONFIG_MANAGE,
            Permission.ADMIN_OPERATE,
            Permission.CREDITS_OPERATE,
            Permission.NETWORK_OPERATE,
            Permission.RECONCILIATION_READ,
        }
    ),
}


def resolve_permissions_for_roles(roles: list[RoleCode]) -> set[Permission]:
    """Compute the union of permissions granted by the given roles."""
    perms: set[Permission] = set()
    for role in roles:
        perms.update(ROLE_PERMISSIONS.get(role, frozenset()))
    return perms


@dataclass(frozen=True)
class AuthenticatedPrincipal:
    user: User
    roles: tuple[RoleCode, ...]
    permissions: frozenset[Permission]


bearer_scheme = HTTPBearer(auto_error=False)


async def get_current_user(
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer_scheme),
    db: AsyncSession = Depends(get_db),
) -> AuthenticatedPrincipal:
    """Validate Bearer access JWT and return the active authenticated principal."""
    if credentials is None or credentials.scheme.lower() != "bearer":
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authentication credentials were not provided.",
            headers={"WWW-Authenticate": "Bearer"},
        )

    try:
        payload = decode_token(credentials.credentials, expected_type="access")
        user_id = uuid.UUID(str(payload["sub"]))
    except (jwt.PyJWTError, KeyError, ValueError):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or expired access token.",
            headers={"WWW-Authenticate": "Bearer"},
        )

    stmt = (
        select(User)
        .options(
            selectinload(User.user_roles).selectinload(UserRole.role),
            selectinload(User.cardholder_profile),
        )
        .where(User.id == user_id)
    )
    user = await db.scalar(stmt)
    if user is None or not user.is_active:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="User account is inactive or unavailable.",
            headers={"WWW-Authenticate": "Bearer"},
        )

    roles = tuple(
        ur.role.code
        for ur in user.user_roles
        if ur.role is not None and ur.role.is_active
    )
    permissions = frozenset(resolve_permissions_for_roles(list(roles)))
    return AuthenticatedPrincipal(user=user, roles=roles, permissions=permissions)


async def require_authenticated_user(
    principal: AuthenticatedPrincipal = Depends(get_current_user),
) -> AuthenticatedPrincipal:
    """Ensure the request has a valid, active authenticated user."""
    return principal


def require_roles(*required_roles: RoleCode) -> Callable[..., AuthenticatedPrincipal]:
    """Dependency factory requiring at least one of the specified roles."""
    allowed = set(required_roles)

    async def _dependency(
        principal: AuthenticatedPrincipal = Depends(get_current_user),
    ) -> AuthenticatedPrincipal:
        if not allowed.intersection(principal.roles):
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Insufficient role privileges.",
            )
        return principal

    return _dependency


def require_permissions(*required_permissions: Permission) -> Callable[..., AuthenticatedPrincipal]:
    """Dependency factory requiring all specified permissions."""
    needed = set(required_permissions)

    async def _dependency(
        principal: AuthenticatedPrincipal = Depends(get_current_user),
    ) -> AuthenticatedPrincipal:
        if not needed.issubset(principal.permissions):
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Insufficient permissions for this operation.",
            )
        return principal

    return _dependency


def ensure_cardholder_ownership(
    principal: AuthenticatedPrincipal,
    target_cardholder_id: uuid.UUID,
) -> None:
    """Enforce that a cardholder can only access their own cardholder record."""
    if principal.user.cardholder_profile is None:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Cardholder profile required.",
        )
    if principal.user.cardholder_profile.id != target_cardholder_id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Access denied: cannot access another cardholder's records.",
        )
