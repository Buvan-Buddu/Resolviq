import uuid

from fastapi import APIRouter, Depends, Query, Request, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.rbac import AuthenticatedPrincipal, Permission, require_permissions
from app.database.session import get_db
from app.schemas.network import (
    ChargebackSubmitRequest,
    MerchantResponseItem,
    MerchantResponseReviewRequest,
    NetworkSubmissionResponse,
    PreArbitrationSubmitRequest,
    SimulateMerchantResponseRequest,
)
from app.services.network_service import (
    get_merchant_response,
    get_network_submission,
    list_merchant_responses,
    list_network_submissions,
    list_pre_arbitration_submissions,
    record_simulated_merchant_response,
    review_merchant_response,
    submit_chargeback,
    submit_pre_arbitration,
)

router = APIRouter(prefix="/network", tags=["Simulated Card Network"])


@router.post(
    "/chargebacks/{dispute_id}/submit",
    response_model=NetworkSubmissionResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Submit chargeback to simulated card network",
)
async def post_submit_chargeback(
    dispute_id: uuid.UUID,
    request: Request,
    payload: ChargebackSubmitRequest | None = None,
    principal: AuthenticatedPrincipal = Depends(require_permissions(Permission.NETWORK_OPERATE)),
    db: AsyncSession = Depends(get_db),
) -> NetworkSubmissionResponse:
    return await submit_chargeback(
        db,
        principal,
        dispute_id,
        idempotency_key=payload.idempotency_key if payload else None,
        request=request,
    )


@router.get(
    "/submissions",
    response_model=list[NetworkSubmissionResponse],
    summary="List simulated network submissions",
)
async def read_network_submissions(
    dispute_id: uuid.UUID | None = Query(default=None),
    _principal: AuthenticatedPrincipal = Depends(require_permissions(Permission.NETWORK_OPERATE)),
    db: AsyncSession = Depends(get_db),
) -> list[NetworkSubmissionResponse]:
    return await list_network_submissions(db, dispute_id=dispute_id)


@router.get(
    "/submissions/{submission_id}",
    response_model=NetworkSubmissionResponse,
    summary="Get network submission details",
)
async def read_network_submission(
    submission_id: uuid.UUID,
    _principal: AuthenticatedPrincipal = Depends(require_permissions(Permission.NETWORK_OPERATE)),
    db: AsyncSession = Depends(get_db),
) -> NetworkSubmissionResponse:
    return await get_network_submission(db, submission_id)


@router.post(
    "/chargebacks/{dispute_id}/simulate-merchant-response",
    response_model=MerchantResponseItem,
    status_code=status.HTTP_201_CREATED,
    summary="Simulate receiving a merchant response from the mock card network",
)
async def post_simulate_merchant_response(
    dispute_id: uuid.UUID,
    request: Request,
    payload: SimulateMerchantResponseRequest | None = None,
    principal: AuthenticatedPrincipal = Depends(require_permissions(Permission.NETWORK_OPERATE)),
    db: AsyncSession = Depends(get_db),
) -> MerchantResponseItem:
    return await record_simulated_merchant_response(
        db,
        actor_id=principal.user.id,
        dispute_id=dispute_id,
        scenario=payload.scenario if payload else None,
        request=request,
    )


@router.get(
    "/merchant-responses",
    response_model=list[MerchantResponseItem],
    summary="List merchant responses",
)
async def read_merchant_responses(
    dispute_id: uuid.UUID | None = Query(default=None),
    _principal: AuthenticatedPrincipal = Depends(require_permissions(Permission.NETWORK_OPERATE)),
    db: AsyncSession = Depends(get_db),
) -> list[MerchantResponseItem]:
    return await list_merchant_responses(db, dispute_id=dispute_id)


@router.get(
    "/merchant-responses/{response_id}",
    response_model=MerchantResponseItem,
    summary="Get merchant response details",
)
async def read_merchant_response(
    response_id: uuid.UUID,
    _principal: AuthenticatedPrincipal = Depends(require_permissions(Permission.NETWORK_OPERATE)),
    db: AsyncSession = Depends(get_db),
) -> MerchantResponseItem:
    return await get_merchant_response(db, response_id)


@router.post(
    "/merchant-responses/{response_id}/review",
    response_model=MerchantResponseItem,
    summary="Record analyst review decision for a merchant response",
)
async def post_review_merchant_response(
    response_id: uuid.UUID,
    payload: MerchantResponseReviewRequest,
    request: Request,
    principal: AuthenticatedPrincipal = Depends(require_permissions(Permission.NETWORK_OPERATE)),
    db: AsyncSession = Depends(get_db),
) -> MerchantResponseItem:
    return await review_merchant_response(db, principal, response_id, payload, request=request)


@router.post(
    "/disputes/{dispute_id}/pre-arbitration",
    response_model=NetworkSubmissionResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Submit pre-arbitration to simulated card network",
)
async def post_pre_arbitration(
    dispute_id: uuid.UUID,
    payload: PreArbitrationSubmitRequest,
    request: Request,
    principal: AuthenticatedPrincipal = Depends(require_permissions(Permission.NETWORK_OPERATE)),
    db: AsyncSession = Depends(get_db),
) -> NetworkSubmissionResponse:
    return await submit_pre_arbitration(
        db,
        principal,
        dispute_id,
        justification=payload.justification,
        idempotency_key=payload.idempotency_key,
        request=request,
    )


@router.get(
    "/disputes/{dispute_id}/pre-arbitration",
    response_model=list[NetworkSubmissionResponse],
    summary="List pre-arbitration submissions for a dispute",
)
async def read_pre_arbitration(
    dispute_id: uuid.UUID,
    _principal: AuthenticatedPrincipal = Depends(require_permissions(Permission.NETWORK_OPERATE)),
    db: AsyncSession = Depends(get_db),
) -> list[NetworkSubmissionResponse]:
    return await list_pre_arbitration_submissions(db, dispute_id)
