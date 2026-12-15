import uuid

from fastapi import APIRouter, Depends, File, Form, Request, Response, UploadFile, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.rate_limit import enforce_submission_rate_limit
from app.core.rbac import AuthenticatedPrincipal, Permission, require_permissions
from app.database.session import get_db
from app.schemas.auth import MessageResponse
from app.schemas.portal import (
    DisputeActionTimelineItem,
    DisputeDetailResponse,
    DisputeListItemResponse,
    DisputeSubmitRequest,
    EvidenceMetadataResponse,
)
from app.services.dispute_service import (
    create_dispute_case,
    get_cardholder_dispute_detail,
    get_dispute_timeline,
    list_cardholder_disputes,
)
from app.services.evidence_service import (
    delete_dispute_evidence,
    download_dispute_evidence,
    list_dispute_evidence,
    upload_dispute_evidence,
)

router = APIRouter(prefix="/disputes", tags=["Disputes"])


@router.post(
    "",
    response_model=DisputeDetailResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Submit a new dispute case",
)
async def submit_dispute(
    payload: DisputeSubmitRequest,
    request: Request,
    principal: AuthenticatedPrincipal = Depends(require_permissions(Permission.DISPUTES_CREATE_OWN)),
    db: AsyncSession = Depends(get_db),
) -> DisputeDetailResponse:
    await enforce_submission_rate_limit(str(principal.user.id), "dispute_submit")
    return await create_dispute_case(db, principal, payload, request=request)


@router.get("", response_model=list[DisputeListItemResponse], summary="List cardholder disputes")
async def list_disputes(
    principal: AuthenticatedPrincipal = Depends(require_permissions(Permission.DISPUTES_READ_OWN)),
    db: AsyncSession = Depends(get_db),
) -> list[DisputeListItemResponse]:
    return await list_cardholder_disputes(db, principal)


@router.get("/{dispute_id}", response_model=DisputeDetailResponse, summary="Get dispute details")
async def get_dispute(
    dispute_id: uuid.UUID,
    principal: AuthenticatedPrincipal = Depends(require_permissions(Permission.DISPUTES_READ_OWN)),
    db: AsyncSession = Depends(get_db),
) -> DisputeDetailResponse:
    return await get_cardholder_dispute_detail(db, principal, dispute_id)


@router.get(
    "/{dispute_id}/timeline",
    response_model=list[DisputeActionTimelineItem],
    summary="Get dispute timeline actions",
)
async def read_dispute_timeline(
    dispute_id: uuid.UUID,
    principal: AuthenticatedPrincipal = Depends(require_permissions(Permission.DISPUTES_READ_OWN)),
    db: AsyncSession = Depends(get_db),
) -> list[DisputeActionTimelineItem]:
    return await get_dispute_timeline(db, principal, dispute_id)


@router.post(
    "/{dispute_id}/evidence",
    response_model=EvidenceMetadataResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Upload evidence file to a dispute",
)
async def post_dispute_evidence(
    dispute_id: uuid.UUID,
    request: Request,
    file: UploadFile = File(...),
    evidence_type: str | None = Form(default=None),
    principal: AuthenticatedPrincipal = Depends(require_permissions(Permission.DISPUTES_CREATE_OWN)),
    db: AsyncSession = Depends(get_db),
) -> EvidenceMetadataResponse:
    await enforce_submission_rate_limit(str(principal.user.id), "evidence_upload", max_requests=30)
    return await upload_dispute_evidence(
        db,
        principal,
        dispute_id,
        file,
        evidence_type=evidence_type,
        request=request,
    )


@router.get(
    "/{dispute_id}/evidence",
    response_model=list[EvidenceMetadataResponse],
    summary="List evidence metadata for a dispute",
)
async def get_dispute_evidence_list(
    dispute_id: uuid.UUID,
    principal: AuthenticatedPrincipal = Depends(require_permissions(Permission.DISPUTES_READ_OWN)),
    db: AsyncSession = Depends(get_db),
) -> list[EvidenceMetadataResponse]:
    return await list_dispute_evidence(db, principal, dispute_id)


@router.get(
    "/{dispute_id}/evidence/{evidence_id}/download",
    summary="Download an evidence file",
)
async def get_dispute_evidence_download(
    dispute_id: uuid.UUID,
    evidence_id: uuid.UUID,
    principal: AuthenticatedPrincipal = Depends(require_permissions(Permission.DISPUTES_READ_OWN)),
    db: AsyncSession = Depends(get_db),
) -> Response:
    evidence, content = await download_dispute_evidence(db, principal, dispute_id, evidence_id)
    return Response(
        content=content,
        media_type=evidence.file_type,
        headers={
            "Content-Disposition": f'attachment; filename="{evidence.file_name}"',
            "X-Content-Type-Options": "nosniff",
        },
    )


@router.delete(
    "/{dispute_id}/evidence/{evidence_id}",
    response_model=MessageResponse,
    summary="Delete an evidence file from an open dispute",
)
async def remove_dispute_evidence(
    dispute_id: uuid.UUID,
    evidence_id: uuid.UUID,
    request: Request,
    principal: AuthenticatedPrincipal = Depends(require_permissions(Permission.DISPUTES_CREATE_OWN)),
    db: AsyncSession = Depends(get_db),
) -> MessageResponse:
    await delete_dispute_evidence(db, principal, dispute_id, evidence_id, request=request)
    return MessageResponse(message="Evidence removed.")
