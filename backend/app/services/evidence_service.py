import uuid
from datetime import datetime, timezone

from fastapi import HTTPException, Request, UploadFile, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.rbac import AuthenticatedPrincipal
from app.integrations.evidence_storage import evidence_storage, validate_evidence_file
from app.models.case_management import CaseAction
from app.models.enums import CaseActionType, DisputeStatus
from app.models.evidence import Evidence
from app.schemas.portal import EvidenceMetadataResponse
from app.services.audit_service import record_audit_log
from app.services.dispute_service import get_cardholder_dispute_owned


async def upload_dispute_evidence(
    db: AsyncSession,
    principal: AuthenticatedPrincipal,
    dispute_id: uuid.UUID,
    file: UploadFile,
    evidence_type: str | None = None,
    request: Request | None = None,
) -> EvidenceMetadataResponse:
    """Validate ownership, file rules, save to storage, and record Evidence metadata."""
    dispute = await get_cardholder_dispute_owned(db, principal, dispute_id)
    if dispute.status in {DisputeStatus.RESOLVED, DisputeStatus.CLOSED}:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Cannot upload evidence to a resolved or closed dispute.",
        )

    content = await file.read()
    safe_name, normalized_ct = validate_evidence_file(
        filename=file.filename,
        content_type=file.content_type,
        content=content,
    )

    storage_ref = await evidence_storage.save_file(
        dispute_id=dispute.id,
        filename=safe_name,
        content=content,
    )

    now = datetime.now(timezone.utc)
    evidence = Evidence(
        dispute_id=dispute.id,
        uploaded_by_id=principal.user.id,
        file_name=safe_name,
        storage_reference=storage_ref,
        file_type=normalized_ct,
        evidence_type=evidence_type.strip().upper() if evidence_type else None,
        file_size_bytes=len(content),
        uploaded_at=now,
    )
    db.add(evidence)
    await db.flush()

    db.add(
        CaseAction(
            dispute_id=dispute.id,
            actor_id=principal.user.id,
            action_type=CaseActionType.EVIDENCE_UPLOADED,
            previous_status=dispute.status,
            new_status=dispute.status,
            description=f"Evidence file '{safe_name}' uploaded.",
        )
    )

    await record_audit_log(
        db,
        action="EVIDENCE_UPLOADED",
        entity_type="Evidence",
        entity_id=evidence.id,
        actor_id=principal.user.id,
        after_data={"dispute_id": str(dispute.id), "file_name": safe_name, "size": len(content)},
        request=request,
    )
    await db.commit()
    await db.refresh(evidence)
    return EvidenceMetadataResponse.model_validate(evidence)


async def list_dispute_evidence(
    db: AsyncSession,
    principal: AuthenticatedPrincipal,
    dispute_id: uuid.UUID,
) -> list[EvidenceMetadataResponse]:
    dispute = await get_cardholder_dispute_owned(db, principal, dispute_id)
    sorted_ev = sorted(dispute.evidences, key=lambda e: e.uploaded_at)
    return [EvidenceMetadataResponse.model_validate(e) for e in sorted_ev]


async def download_dispute_evidence(
    db: AsyncSession,
    principal: AuthenticatedPrincipal,
    dispute_id: uuid.UUID,
    evidence_id: uuid.UUID,
) -> tuple[Evidence, bytes]:
    dispute = await get_cardholder_dispute_owned(db, principal, dispute_id)
    evidence = await db.scalar(
        select(Evidence).where(Evidence.id == evidence_id, Evidence.dispute_id == dispute.id)
    )
    if evidence is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Evidence not found.")

    content = await evidence_storage.read_file(evidence.storage_reference)
    return evidence, content


async def delete_dispute_evidence(
    db: AsyncSession,
    principal: AuthenticatedPrincipal,
    dispute_id: uuid.UUID,
    evidence_id: uuid.UUID,
    request: Request | None = None,
) -> None:
    dispute = await get_cardholder_dispute_owned(db, principal, dispute_id)
    if dispute.status in {DisputeStatus.RESOLVED, DisputeStatus.CLOSED}:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Cannot delete evidence from a resolved or closed dispute.",
        )

    evidence = await db.scalar(
        select(Evidence).where(Evidence.id == evidence_id, Evidence.dispute_id == dispute.id)
    )
    if evidence is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Evidence not found.")

    storage_ref = evidence.storage_reference
    ev_id = evidence.id
    file_name = evidence.file_name

    await db.delete(evidence)
    await record_audit_log(
        db,
        action="EVIDENCE_DELETED",
        entity_type="Evidence",
        entity_id=ev_id,
        actor_id=principal.user.id,
        before_data={"dispute_id": str(dispute.id), "file_name": file_name},
        request=request,
    )
    await db.commit()
    await evidence_storage.delete_file(storage_ref)
