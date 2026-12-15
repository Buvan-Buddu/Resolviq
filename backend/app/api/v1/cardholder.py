import uuid

from fastapi import APIRouter, Depends, Request
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.rbac import AuthenticatedPrincipal, Permission, require_permissions
from app.database.session import get_db
from app.schemas.analyst import CardholderInfoResponseCreate, InformationRequestResponse
from app.schemas.portal import CardholderDashboardResponse
from app.services.analyst_service import (
    list_cardholder_information_requests,
    submit_cardholder_information_response,
)
from app.services.cardholder_service import get_cardholder_dashboard

router = APIRouter(prefix="/cardholder", tags=["Cardholder Portal"])


@router.get(
    "/dashboard",
    response_model=CardholderDashboardResponse,
    summary="Get authenticated cardholder dashboard summary",
)
async def read_cardholder_dashboard(
    principal: AuthenticatedPrincipal = Depends(require_permissions(Permission.DISPUTES_READ_OWN)),
    db: AsyncSession = Depends(get_db),
) -> CardholderDashboardResponse:
    return await get_cardholder_dashboard(db, principal)


@router.get(
    "/disputes/{case_id}/information-requests",
    response_model=list[InformationRequestResponse],
    summary="List information requests for a cardholder's dispute",
)
async def read_cardholder_info_requests(
    case_id: uuid.UUID,
    principal: AuthenticatedPrincipal = Depends(require_permissions(Permission.DISPUTES_READ_OWN)),
    db: AsyncSession = Depends(get_db),
) -> list[InformationRequestResponse]:
    return await list_cardholder_information_requests(db, principal, case_id)


@router.post(
    "/disputes/{case_id}/information-response",
    response_model=InformationRequestResponse,
    summary="Submit requested additional information for a dispute",
)
async def post_cardholder_info_response(
    case_id: uuid.UUID,
    payload: CardholderInfoResponseCreate,
    request: Request,
    principal: AuthenticatedPrincipal = Depends(require_permissions(Permission.DISPUTES_CREATE_OWN)),
    db: AsyncSession = Depends(get_db),
) -> InformationRequestResponse:
    return await submit_cardholder_information_response(db, principal, case_id, payload, request=request)
