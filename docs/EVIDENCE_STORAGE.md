# ResolvIQ Evidence Storage

## Storage Architecture (`app/integrations/evidence_storage.py`)
- **Abstraction**: `EvidenceStorageAdapter` protocol (`save_file`, `read_file`, `delete_file`) allows replacing local storage with S3/GCS object storage without changing service logic.
- **Local Development Adapter**: `LocalEvidenceStorageAdapter` writes files to `EVIDENCE_STORAGE_DIR` (`storage/evidence`) using server-generated UUID filenames (`{dispute_id}/{uuid}{ext}`).
- **PostgreSQL Metadata**: `evidences` stores `file_name`, `storage_reference`, `file_type`, `evidence_type`, `file_size_bytes`, `uploaded_by_id`, and `uploaded_at`. Raw file binaries are never stored in PostgreSQL.

## Security & Validation
- **Allowed Extensions**: `.pdf`, `.png`, `.jpg`, `.jpeg`, `.txt`
- **Allowed Content Types**: `application/pdf`, `image/png`, `image/jpeg`, `text/plain`
- **Max File Size**: `10 MB` (`MAX_EVIDENCE_FILE_SIZE_BYTES`, returns `HTTP 413` if exceeded)
- **Path Traversal Prevention**: Strips directory components via `os.path.basename` and verifies resolved paths remain strictly inside `base_dir`.
- **Authorization**: Upload, list, download (`X-Content-Type-Options: nosniff`), and delete endpoints verify dispute ownership on the backend.
