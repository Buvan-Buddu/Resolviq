# ResolvIQ — CSV Export Engine

## Security & Integrity Controls
Implemented in `backend/app/services/csv_export_service.py`:
- **Formula Injection Protection**: Cells beginning with `=`, `+`, `-`, `@`, `\t`, or `\r` are prefixed with `'` (`sanitize_csv_cell`).
- **Sensitive Data Masking**: Secret keys (`password`, `password_hash`, `token`, `secret`, `cvv`, `pan`) are redacted to `****`, and 13–19 digit PAN-like sequences are masked as `****MASKED****`.
- **UTC & Monetary Formatting**: Timestamps are formatted as ISO-8601 UTC (`YYYY-MM-DDTHH:MM:SSZ`) and monetary amounts use `Decimal` (`0.00`).
- **Streaming Batches**: Rows are fetched and streamed in bounded batches (`batch_size=500`) via FastAPI `StreamingResponse`.
- **Audit Trail**: Every export writes an immutable `REPORT_EXPORTED` record to `audit_logs` with the actor and applied filters.
