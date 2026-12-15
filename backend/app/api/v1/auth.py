from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException, Request, Response, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.core.rbac import AuthenticatedPrincipal, require_authenticated_user
from app.database.session import get_db
from app.schemas.auth import (
    AuthenticatedUserResponse,
    ChangePasswordRequest,
    ForgotPasswordRequest,
    LoginRequest,
    MessageResponse,
    RegisterRequest,
    ResetPasswordRequest,
    TokenResponse,
)
from app.services.auth_service import (
    authenticate_user,
    build_authenticated_user_response,
    change_user_password,
    logout_session,
    register_cardholder,
    request_password_reset,
    reset_password_with_token,
    rotate_refresh_session,
)

router = APIRouter(prefix="/auth", tags=["Authentication"])


def _verify_cookie_origin(request: Request) -> None:
    """Defense-in-depth CSRF origin check for cookie-authenticated endpoints."""
    origin = request.headers.get("origin")
    if origin and origin not in settings.CORS_ORIGINS:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Origin not permitted.",
        )


def _set_refresh_cookie(response: Response, refresh_token: str, expires_at: datetime) -> None:
    max_age = max(int((expires_at - datetime.now(timezone.utc)).total_seconds()), 0)
    response.set_cookie(
        key=settings.REFRESH_COOKIE_NAME,
        value=refresh_token,
        httponly=True,
        secure=settings.REFRESH_COOKIE_SECURE or settings.APP_ENV == "production",
        samesite=settings.REFRESH_COOKIE_SAMESITE,  # type: ignore[arg-type]
        max_age=max_age,
        path=f"{settings.API_V1_PREFIX}/auth",
    )


def _clear_refresh_cookie(response: Response) -> None:
    response.delete_cookie(
        key=settings.REFRESH_COOKIE_NAME,
        httponly=True,
        secure=settings.REFRESH_COOKIE_SECURE or settings.APP_ENV == "production",
        samesite=settings.REFRESH_COOKIE_SAMESITE,  # type: ignore[arg-type]
        path=f"{settings.API_V1_PREFIX}/auth",
    )


@router.post(
    "/register",
    response_model=AuthenticatedUserResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Register a new cardholder account",
)
async def register(
    payload: RegisterRequest,
    request: Request,
    db: AsyncSession = Depends(get_db),
) -> AuthenticatedUserResponse:
    return await register_cardholder(db, payload, request=request)


@router.post("/login", response_model=TokenResponse, summary="Authenticate and issue tokens")
async def login(
    payload: LoginRequest,
    request: Request,
    response: Response,
    db: AsyncSession = Depends(get_db),
) -> TokenResponse:
    token_response, refresh_token, refresh_expires_at = await authenticate_user(
        db,
        email=payload.email,
        password=payload.password,
        request=request,
    )
    _set_refresh_cookie(response, refresh_token, refresh_expires_at)
    return token_response


@router.post("/refresh", response_model=TokenResponse, summary="Rotate refresh token and issue new access JWT")
async def refresh(
    request: Request,
    response: Response,
    db: AsyncSession = Depends(get_db),
) -> TokenResponse:
    _verify_cookie_origin(request)
    raw_refresh = request.cookies.get(settings.REFRESH_COOKIE_NAME)
    try:
        token_response, new_refresh_token, new_expires_at = await rotate_refresh_session(
            db,
            raw_refresh,
            request=request,
        )
    except HTTPException:
        _clear_refresh_cookie(response)
        raise

    _set_refresh_cookie(response, new_refresh_token, new_expires_at)
    return token_response


@router.post("/logout", response_model=MessageResponse, summary="Revoke current session and clear refresh cookie")
async def logout(
    request: Request,
    response: Response,
    db: AsyncSession = Depends(get_db),
) -> MessageResponse:
    _verify_cookie_origin(request)
    raw_refresh = request.cookies.get(settings.REFRESH_COOKIE_NAME)
    await logout_session(db, raw_refresh, request=request)
    _clear_refresh_cookie(response)
    return MessageResponse(message="Logged out successfully.")


@router.post(
    "/forgot-password",
    response_model=MessageResponse,
    summary="Request a password reset token",
)
async def forgot_password(
    payload: ForgotPasswordRequest,
    request: Request,
    db: AsyncSession = Depends(get_db),
) -> MessageResponse:
    await request_password_reset(db, payload.email, request=request)
    return MessageResponse(
        message="If an active account exists for that email, reset instructions have been issued."
    )


@router.post(
    "/reset-password",
    response_model=MessageResponse,
    summary="Reset password using a single-use reset token",
)
async def reset_password(
    payload: ResetPasswordRequest,
    request: Request,
    db: AsyncSession = Depends(get_db),
) -> MessageResponse:
    await reset_password_with_token(db, payload.token, payload.new_password, request=request)
    return MessageResponse(message="Password has been reset successfully.")


@router.get("/me", response_model=AuthenticatedUserResponse, summary="Get authenticated user profile")
async def get_me(
    principal: AuthenticatedPrincipal = Depends(require_authenticated_user),
) -> AuthenticatedUserResponse:
    return build_authenticated_user_response(principal.user)


@router.patch(
    "/change-password",
    response_model=MessageResponse,
    summary="Change password for the authenticated user",
)
async def change_password(
    payload: ChangePasswordRequest,
    request: Request,
    response: Response,
    principal: AuthenticatedPrincipal = Depends(require_authenticated_user),
    db: AsyncSession = Depends(get_db),
) -> MessageResponse:
    await change_user_password(
        db,
        user=principal.user,
        current_password=payload.current_password,
        new_password=payload.new_password,
        request=request,
    )
    _clear_refresh_cookie(response)
    return MessageResponse(message="Password changed successfully. Please sign in again.")
