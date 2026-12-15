import uuid

from fastapi import HTTPException, Request, status
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.models.enums import RoleCode
from app.models.user import Role, User, UserRole
from app.schemas.auth import AuthenticatedUserResponse
from app.schemas.user import UserUpdate
from app.services.audit_service import record_audit_log
from app.services.auth_service import build_authenticated_user_response


async def update_own_profile(
    db: AsyncSession,
    user: User,
    payload: UserUpdate,
    request: Request | None = None,
) -> AuthenticatedUserResponse:
    """Allow an authenticated user to update their own profile name (never roles or status)."""
    before = {"full_name": user.full_name}
    if payload.full_name is not None:
        user.full_name = payload.full_name.strip()

    await record_audit_log(
        db,
        action="PROFILE_UPDATED",
        entity_type="User",
        entity_id=user.id,
        actor_id=user.id,
        before_data=before,
        after_data={"full_name": user.full_name},
        request=request,
    )
    await db.commit()
    reloaded = await db.scalar(
        select(User)
        .options(
            selectinload(User.user_roles).selectinload(UserRole.role),
            selectinload(User.cardholder_profile),
        )
        .where(User.id == user.id)
        .execution_options(populate_existing=True)
    )
    assert reloaded is not None
    return build_authenticated_user_response(reloaded)


async def list_all_users(db: AsyncSession) -> list[AuthenticatedUserResponse]:
    """List all users with their roles and permissions for administrators."""
    stmt = (
        select(User)
        .options(
            selectinload(User.user_roles).selectinload(UserRole.role),
            selectinload(User.cardholder_profile),
        )
        .order_by(User.created_at.desc())
    )
    users = (await db.scalars(stmt)).all()
    return [build_authenticated_user_response(u) for u in users]


async def get_user_by_id(db: AsyncSession, user_id: uuid.UUID) -> AuthenticatedUserResponse:
    """Retrieve a single user by ID for administrators."""
    stmt = (
        select(User)
        .options(
            selectinload(User.user_roles).selectinload(UserRole.role),
            selectinload(User.cardholder_profile),
        )
        .where(User.id == user_id)
    )
    user = await db.scalar(stmt)
    if user is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="User not found.")
    return build_authenticated_user_response(user)


async def update_user_status(
    db: AsyncSession,
    *,
    admin_user: User,
    target_user_id: uuid.UUID,
    is_active: bool,
    reason: str | None = None,
    request: Request | None = None,
) -> AuthenticatedUserResponse:
    """Activate or deactivate a user account; prevents administrator self-deactivation."""
    if admin_user.id == target_user_id and not is_active:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Administrators cannot deactivate their own account.",
        )

    stmt = (
        select(User)
        .options(
            selectinload(User.user_roles).selectinload(UserRole.role),
            selectinload(User.cardholder_profile),
        )
        .where(User.id == target_user_id)
    )
    target = await db.scalar(stmt)
    if target is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="User not found.")

    before = {"is_active": target.is_active}
    target.is_active = is_active

    await record_audit_log(
        db,
        action="USER_STATUS_CHANGED",
        entity_type="User",
        entity_id=target.id,
        actor_id=admin_user.id,
        before_data=before,
        after_data={"is_active": is_active, "reason": reason},
        request=request,
    )
    await db.commit()
    reloaded = await db.scalar(stmt.execution_options(populate_existing=True))
    assert reloaded is not None
    return build_authenticated_user_response(reloaded)


async def update_user_roles(
    db: AsyncSession,
    *,
    admin_user: User,
    target_user_id: uuid.UUID,
    role_codes: list[RoleCode],
    reason: str | None = None,
    request: Request | None = None,
) -> AuthenticatedUserResponse:
    """Assign roles to a user; blocks self-modification and last-administrator lockout."""
    if admin_user.id == target_user_id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Users cannot modify their own role assignments.",
        )

    stmt = (
        select(User)
        .options(
            selectinload(User.user_roles).selectinload(UserRole.role),
            selectinload(User.cardholder_profile),
        )
        .where(User.id == target_user_id)
    )
    target = await db.scalar(stmt)
    if target is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="User not found.")

    current_codes = [ur.role.code for ur in target.user_roles if ur.role is not None]
    desired_codes = list(dict.fromkeys(role_codes))

    # Prevent removing ADMINISTRATOR from the last active administrator
    if RoleCode.ADMINISTRATOR in current_codes and RoleCode.ADMINISTRATOR not in desired_codes:
        active_admin_count = await db.scalar(
            select(func.count(User.id))
            .join(UserRole, UserRole.user_id == User.id)
            .join(Role, Role.id == UserRole.role_id)
            .where(Role.code == RoleCode.ADMINISTRATOR, User.is_active.is_(True))
        )
        if active_admin_count is not None and active_admin_count <= 1:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Cannot remove ADMINISTRATOR role from the last active administrator.",
            )

    roles = (await db.scalars(select(Role).where(Role.code.in_(desired_codes)))).all()
    if len(roles) != len(desired_codes):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="One or more requested roles do not exist.",
        )

    # Replace role assignments
    for existing_ur in list(target.user_roles):
        await db.delete(existing_ur)
    await db.flush()

    for role in roles:
        db.add(UserRole(user_id=target.id, role_id=role.id, assigned_by_id=admin_user.id))

    await record_audit_log(
        db,
        action="USER_ROLES_UPDATED",
        entity_type="User",
        entity_id=target.id,
        actor_id=admin_user.id,
        before_data={"roles": [c.value for c in current_codes]},
        after_data={"roles": [c.value for c in desired_codes], "reason": reason},
        request=request,
    )
    await db.commit()
    db.expire_all()

    refreshed = await db.scalar(stmt)
    assert refreshed is not None
    return build_authenticated_user_response(refreshed)
