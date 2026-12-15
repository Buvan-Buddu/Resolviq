import os
import uuid
from pathlib import Path
from typing import Protocol

from fastapi import HTTPException, status

from app.core.config import settings

ALLOWED_EXTENSIONS: frozenset[str] = frozenset({".pdf", ".png", ".jpg", ".jpeg", ".txt"})
ALLOWED_CONTENT_TYPES: frozenset[str] = frozenset(
    {
        "application/pdf",
        "image/png",
        "image/jpeg",
        "text/plain",
    }
)


class EvidenceStorageAdapter(Protocol):
    """Storage abstraction so local storage can be swapped for cloud object storage."""

    async def save_file(self, *, dispute_id: uuid.UUID, filename: str, content: bytes) -> str: ...

    async def read_file(self, storage_reference: str) -> bytes: ...

    async def delete_file(self, storage_reference: str) -> None: ...


class LocalEvidenceStorageAdapter:
    """Safe local filesystem storage adapter with path-traversal protection."""

    def __init__(self, base_dir: str | Path | None = None) -> None:
        self.base_dir = Path(base_dir or settings.EVIDENCE_STORAGE_DIR).resolve()
        self.base_dir.mkdir(parents=True, exist_ok=True)

    def _resolve_safe_path(self, relative_ref: str) -> Path:
        # Reject any absolute path or traversal attempt
        if os.path.isabs(relative_ref) or ".." in Path(relative_ref).parts:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Invalid storage reference.",
            )
        target = (self.base_dir / relative_ref).resolve()
        if not str(target).startswith(str(self.base_dir) + os.sep):
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Invalid storage path.",
            )
        return target

    async def save_file(self, *, dispute_id: uuid.UUID, filename: str, content: bytes) -> str:
        ext = Path(os.path.basename(filename)).suffix.lower()
        safe_name = f"{uuid.uuid4().hex}{ext}"
        relative_ref = f"{dispute_id}/{safe_name}"
        target_path = self._resolve_safe_path(relative_ref)
        target_path.parent.mkdir(parents=True, exist_ok=True)
        target_path.write_bytes(content)
        return relative_ref

    async def read_file(self, storage_reference: str) -> bytes:
        target_path = self._resolve_safe_path(storage_reference)
        if not target_path.is_file():
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Evidence file not found in storage.",
            )
        return target_path.read_bytes()

    async def delete_file(self, storage_reference: str) -> None:
        target_path = self._resolve_safe_path(storage_reference)
        if target_path.is_file():
            target_path.unlink()


def validate_evidence_file(
    *,
    filename: str | None,
    content_type: str | None,
    content: bytes,
) -> tuple[str, str]:
    """Validate extension, content type, and file size; return sanitized filename and content type."""
    if not filename or not filename.strip():
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Evidence file name is required.",
        )

    # Strip any directory components to prevent path traversal
    safe_filename = os.path.basename(filename.strip())
    if not safe_filename or safe_filename in {".", ".."} or "/" in filename or "\\" in filename:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid evidence file name.",
        )

    ext = Path(safe_filename).suffix.lower()
    if ext not in ALLOWED_EXTENSIONS:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"File extension '{ext or 'none'}' is not allowed. Allowed: {', '.join(sorted(ALLOWED_EXTENSIONS))}.",
        )

    normalized_ct = (content_type or "").split(";")[0].strip().lower()
    if normalized_ct not in ALLOWED_CONTENT_TYPES:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Content type '{normalized_ct or 'unknown'}' is not allowed.",
        )

    if len(content) == 0:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Evidence file cannot be empty.",
        )

    if len(content) > settings.MAX_EVIDENCE_FILE_SIZE_BYTES:
        max_mb = settings.MAX_EVIDENCE_FILE_SIZE_BYTES // (1024 * 1024)
        raise HTTPException(
            status_code=status.HTTP_413_CONTENT_TOO_LARGE,
            detail=f"Evidence file exceeds maximum allowed size of {max_mb} MB.",
        )

    return safe_filename, normalized_ct


evidence_storage: EvidenceStorageAdapter = LocalEvidenceStorageAdapter()
