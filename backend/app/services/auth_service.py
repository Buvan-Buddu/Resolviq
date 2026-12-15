import uuid
from datetime import datetime, timedelta, timezone

import jwt
from fastapi import HTTPException, Request, status
from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.core.config import settings
from app.core.rate_limit import (
    check_login_rate_limit,
    clear_login_rate_limit,
    record_failed_login_attempt,
)
from app.core.rbac import resolve_permissions_for_roles
from app.core.security import (
    create_access_token,
    create_refresh_token,
    decode_token,
    generate_reset_token,
    hash_password,
    hash_token,
    verify_password,
)
from app.integrations.notification_delivery import reset_delivery_adapter
from app.models.auth import AuthSession, PasswordResetToken
from app.models.card import Cardholder
from app.models.enums import RoleCode
from app.models.user import Role, User, UserRole
from app.schemas.auth import (
    AuthenticatedUserResponse,
    RegisterRequest,
    TokenResponse,
)
from app.services.audit_service import record_audit_log


def build_authenticated_user_response(user: User) -> AuthenticatedUserResponse:
    """Serialize a User ORM instance with roles, permissions, and cardholder_id."""
    roles = [
        ur.role.code
        for ur in user.user_roles
        if ur.role is not None and ur.role.is_active
    ]
    permissions = sorted(p.value for p in resolve_permissions_for_roles(roles))
    return AuthenticatedUserResponse(
        id=user.id,
        email=user.email,
        full_name=user.full_name,
        is_active=user.is_active,
        roles=roles,
        permissions=permissions,
        cardholder_id=user.cardholder_profile.id if user.cardholder_profile else None,
        created_at=user.created_at,
        updated_at=user.updated_at,
    )


async def _load_user_with_relations(db: AsyncSession, user_id: uuid.UUID) -> User:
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
    return user


async def register_cardholder(
    db: AsyncSession,
    payload: RegisterRequest,
    request: Request | None = None,
) -> AuthenticatedUserResponse:
    """Public registration for CARDHOLDER accounts only."""
    normalized_email = payload.email.strip().lower()
    existing = await db.scalar(select(User).where(User.email == normalized_email))
    if existing is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="An account with this email already exists.",
        )

    cardholder_role = await db.scalar(select(Role).where(Role.code == RoleCode.CARDHOLDER))
    if cardholder_role is None:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="System role configuration is incomplete.",
        )

    user = User(
        email=normalized_email,
        password_hash=hash_password(payload.password),
        full_name=payload.full_name.strip(),
        is_active=True,
    )
    db.add(user)
    await db.flush()

    db.add(UserRole(user_id=user.id, role_id=cardholder_role.id))
    customer_ref = f"CH-{uuid.uuid4().hex[:10].upper()}"
    db.add(
        Cardholder(
            user_id=user.id,
            customer_ref=customer_ref,
            phone_number=payload.phone_number,
            status="ACTIVE",
        )
    )
    await db.flush()

    await record_audit_log(
        db,
        action="USER_REGISTERED",
        entity_type="User",
        entity_id=user.id,
        actor_id=user.id,
        after_data={"email": user.email, "role": RoleCode.CARDHOLDER.value},
        request=request,
    )
    await db.commit()

    loaded_user = await _load_user_with_relations(db, user.id)
    return build_authenticated_user_response(loaded_user)


async def authenticate_user(
    db: AsyncSession,
    email: str,
    password: str,
    request: Request | None = None,
) -> tuple[TokenResponse, str, datetime]:
    """Authenticate credentials, enforce rate limiting, and issue access + refresh tokens."""
    normalized_email = email.strip().lower()
    client_ip = request.client.host if request and request.client else "unknown"

    await check_login_rate_limit(client_ip, normalized_email)

    stmt = (
        select(User)
        .options(
            selectinload(User.user_roles).selectinload(UserRole.role),
            selectinload(User.cardholder_profile),
        )
        .where(User.email == normalized_email)
    )
    user = await db.scalar(stmt)

    if user is None or not verify_password(password, user.password_hash):
        await record_failed_login_attempt(client_ip, normalized_email)
        if user is not None:
            await record_audit_log(
                db,
                action="LOGIN_FAILED",
                entity_type="User",
                entity_id=user.id,
                actor_id=user.id,
                after_data={"reason": "invalid_credentials"},
                request=request,
            )
            await db.commit()
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid email or password.",
        )

    if not user.is_active:
        await record_failed_login_attempt(client_ip, normalized_email)
        await record_audit_log(
            db,
            action="LOGIN_REJECTED_INACTIVE",
            entity_type="User",
            entity_id=user.id,
            actor_id=user.id,
            after_data={"reason": "inactive_account"},
            request=request,
        )
        await db.commit()
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid email or password.",
        )

    await clear_login_rate_limit(client_ip, normalized_email)

    family_id = uuid.uuid4()
    refresh_token, jti_str, refresh_expires_at = create_refresh_token(
        subject=str(user.id),
        family_id=str(family_id),
    )

    session_row = AuthSession(
        user_id=user.id,
        family_id=family_id,
        token_id=uuid.UUID(jti_str),
        token_hash=hash_token(refresh_token),
        expires_at=refresh_expires_at,
        ip_address=client_ip,
        user_agent=request.headers.get("user-agent") if request else None,
    )
    db.add(session_row)

    user_response = build_authenticated_user_response(user)
    access_token = create_access_token(
        subject=str(user.id),
        extra_claims={"roles": [r.value for r in user_response.roles]},
    )

    await record_audit_log(
        db,
        action="LOGIN_SUCCESS",
        entity_type="User",
        entity_id=user.id,
        actor_id=user.id,
        after_data={"session_id": str(session_row.id), "family_id": str(family_id)},
        request=request,
    )
    await db.commit()

    return (
        TokenResponse(
            access_token=access_token,
            expires_in=settings.ACCESS_TOKEN_EXPIRE_MINUTES * 60,
            user=user_response,
        ),
        refresh_token,
        refresh_expires_at,
    )


async def rotate_refresh_session(
    db: AsyncSession,
    raw_refresh_token: str | None,
    request: Request | None = None,
) -> tuple[TokenResponse, str, datetime]:
    """Validate and rotate a refresh token; revoke entire family on reuse detection."""
    if not raw_refresh_token:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Refresh token missing.",
        )

    try:
        payload = decode_token(raw_refresh_token, expected_type="refresh")
        user_id = uuid.UUID(str(payload["sub"]))
        token_id = uuid.UUID(str(payload["jti"]))
    except (jwt.PyJWTError, KeyError, ValueError):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or expired refresh token.",
        )

    token_digest = hash_token(raw_refresh_token)
    session_row = await db.scalar(
        select(AuthSession).where(
            AuthSession.token_id == token_id,
            AuthSession.token_hash == token_digest,
        )
    )
    if session_row is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Session not recognized.",
        )

    now = datetime.now(timezone.utc)
    if session_row.is_revoked:
        # Refresh token reuse detected -> revoke entire token family immediately
        await db.execute(
            update(AuthSession)
            .where(
                AuthSession.family_id == session_row.family_id,
                AuthSession.is_revoked.is_(False),
            )
            .values(
                is_revoked=True,
                revoked_at=now,
                revoke_reason="TOKEN_REUSE_DETECTED",
            )
        )
        await record_audit_log(
            db,
            action="REFRESH_TOKEN_REUSE_DETECTED",
            entity_type="AuthSession",
            entity_id=session_row.id,
            actor_id=session_row.user_id,
            after_data={"family_id": str(session_row.family_id)},
            request=request,
        )
        await db.commit()
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Session compromised and revoked. Please sign in again.",
        )

    if session_row.expires_at <= now:
        session_row.is_revoked = True
        session_row.revoked_at = now
        session_row.revoke_reason = "EXPIRED"
        await db.commit()
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Refresh token expired.",
        )

    user = await _load_user_with_relations(db, user_id)
    if not user.is_active:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Account is inactive.",
        )

    new_refresh_token, new_jti_str, new_expires_at = create_refresh_token(
        subject=str(user.id),
        family_id=str(session_row.family_id),
    )
    new_jti = uuid.UUID(new_jti_str)

    session_row.is_revoked = True
    session_row.revoked_at = now
    session_row.revoke_reason = "ROTATED"
    session_row.replaced_by_token_id = new_jti

    client_ip = request.client.host if request and request.client else session_row.ip_address
    new_session = AuthSession(
        user_id=user.id,
        family_id=session_row.family_id,
        token_id=new_jti,
        token_hash=hash_token(new_refresh_token),
        expires_at=new_expires_at,
        ip_address=client_ip,
        user_agent=request.headers.get("user-agent") if request else session_row.user_agent,
    )
    db.add(new_session)
    await db.commit()

    user_response = build_authenticated_user_response(user)
    access_token = create_access_token(
        subject=str(user.id),
        extra_claims={"roles": [r.value for r in user_response.roles]},
    )

    return (
        TokenResponse(
            access_token=access_token,
            expires_in=settings.ACCESS_TOKEN_EXPIRE_MINUTES * 60,
            user=user_response,
        ),
        new_refresh_token,
        new_expires_at,
    )


async def logout_session(
    db: AsyncSession,
    raw_refresh_token: str | None,
    request: Request | None = None,
) -> None:
    """Revoke the active refresh session on logout."""
    if not raw_refresh_token:
        return

    token_digest = hash_token(raw_refresh_token)
    session_row = await db.scalar(select(AuthSession).where(AuthSession.token_hash == token_digest))
    if session_row is None or session_row.is_revoked:
        return

    now = datetime.now(timezone.utc)
    session_row.is_revoked = True
    session_row.revoked_at = now
    session_row.revoke_reason = "LOGOUT"

    await record_audit_log(
        db,
        action="LOGOUT",
        entity_type="AuthSession",
        entity_id=session_row.id,
        actor_id=session_row.user_id,
        after_data={"family_id": str(session_row.family_id), "reason": "LOGOUT"},
        request=request,
    )
    await db.commit()


async def request_password_reset(
    db: AsyncSession,
    email: str,
    request: Request | None = None,
) -> None:
    """Create a hashed single-use reset token and dispatch via delivery adapter without disclosing existence."""
    normalized_email = email.strip().lower()
    user = await db.scalar(select(User).where(User.email == normalized_email))
    if user is None or not user.is_active:
        return

    raw_token = generate_reset_token()
    expires_at = datetime.now(timezone.utc) + timedelta(
        minutes=settings.PASSWORD_RESET_TOKEN_EXPIRE_MINUTES
    )
    reset_record = PasswordResetToken(
        user_id=user.id,
        token_hash=hash_token(raw_token),
        expires_at=expires_at,
    )
    db.add(reset_record)
    await db.flush()

    await record_audit_log(
        db,
        action="PASSWORD_RESET_REQUESTED",
        entity_type="User",
        entity_id=user.id,
        actor_id=user.id,
        request=request,
    )
    await db.commit()

    await reset_delivery_adapter.send_password_reset(
        recipient_email=user.email,
        reset_token=raw_token,
        expires_at=expires_at,
    )


async def reset_password_with_token(
    db: AsyncSession,
    raw_token: str,
    new_password: str,
    request: Request | None = None,
) -> None:
    """Validate single-use reset token, update password hash, and revoke active sessions."""
    now = datetime.now(timezone.utc)
    token_digest = hash_token(raw_token)
    reset_record = await db.scalar(
        select(PasswordResetToken).where(PasswordResetToken.token_hash == token_digest)
    )

    if (
        reset_record is None
        or reset_record.used_at is not None
        or reset_record.expires_at <= now
    ):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid or expired password reset token.",
        )

    user = await _load_user_with_relations(db, reset_record.user_id)
    if not user.is_active:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid or expired password reset token.",
        )

    user.password_hash = hash_password(new_password)
    reset_record.used_at = now

    await db.execute(
        update(AuthSession)
        .where(AuthSession.user_id == user.id, AuthSession.is_revoked.is_(False))
        .values(is_revoked=True, revoked_at=now, revoke_reason="PASSWORD_RESET")
    )

    await record_audit_log(
        db,
        action="PASSWORD_RESET_COMPLETED",
        entity_type="User",
        entity_id=user.id,
        actor_id=user.id,
        request=request,
    )
    await db.commit()


async def change_user_password(
    db: AsyncSession,
    user: User,
    current_password: str,
    new_password: str,
    request: Request | None = None,
) -> None:
    """Verify current password, update to new Argon2id hash, and revoke active sessions."""
    if not verify_password(current_password, user.password_hash):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Current password is incorrect.",
        )

    now = datetime.now(timezone.utc)
    user.password_hash = hash_password(new_password)

    await db.execute(
        update(AuthSession)
        .where(AuthSession.user_id == user.id, AuthSession.is_revoked.is_(False))
        .values(is_revoked=True, revoked_at=now, revoke_reason="PASSWORD_CHANGED")
    )

    await record_audit_log(
        db,
        action="PASSWORD_CHANGED",
        entity_type="User",
        entity_id=user.id,
        actor_id=user.id,
        request=request,
    )
    await db.commit()
