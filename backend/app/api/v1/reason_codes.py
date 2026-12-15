import uuid

from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.rbac import AuthenticatedPrincipal, require_authenticated_user
from app.database.session import get_db
from app.schemas.portal import ReasonCodeDetailResponse
from app.services.cardholder_service import get_reason_code_detail, list_active_reason_codes

router = APIRouter(prefix="/reason-codes", tags=["Reason Codes"])


@router.get("", response_model=list[ReasonCodeDetailResponse], summary="List active dispute reason codes")
async def list_reason_codes(
    _principal: AuthenticatedPrincipal = Depends(require_authenticated_user),
    db: AsyncSession = Depends(get_db),
) -> list[ReasonCodeDetailResponse]:
    return await list_active_reason_codes(db)


@router.get("/{reason_code_id}", response_model=ReasonCodeDetailResponse, summary="Get reason code details")
async def get_reason_code(
    reason_code_id: uuid.UUID,
    _principal: AuthenticatedPrincipal = Depends(require_authenticated_user),
    db: AsyncSession = Depends(get_db),
) -> ReasonCodeDetailResponse:
    return await get_reason_code_detail(db, reason_code_id)
