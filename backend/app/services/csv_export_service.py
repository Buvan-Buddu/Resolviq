from __future__ import annotations

import csv
import io
import re
import uuid
from collections.abc import AsyncIterator
from datetime import datetime
from typing import Any

from fastapi import Request
from sqlalchemy.ext.asyncio import AsyncSession

from app.schemas.analytics_reports import ReportType
from app.services.audit_service import record_audit_log
from app.services.reporting_service import generate_report_rows

_FORMULA_PREFIXES = ("=", "+", "-", "@", "\t", "\r")
_PAN_PATTERN = re.compile(r"\b(?:\d[ -]?){13,19}\b")
_SECRET_KEYS = frozenset({"password", "password_hash", "token", "secret", "cvv", "pan"})


def sanitize_csv_cell(value: Any) -> str:
    """Escape formula injection prefixes and mask accidental PAN sequences."""
    if value is None:
        return ""
    text = str(value)
    # Mask any accidental 13-19 digit PAN-like sequence
    text = _PAN_PATTERN.sub("****MASKED****", text)
    if text.startswith(_FORMULA_PREFIXES):
        return f"'{text}"
    return text


def mask_sensitive_row(row: dict[str, Any]) -> dict[str, Any]:
    """Ensure no sensitive credential or raw PAN fields are exported."""
    masked: dict[str, Any] = {}
    for k, v in row.items():
        if k.lower() in _SECRET_KEYS:
            masked[k] = "****"
        else:
            masked[k] = sanitize_csv_cell(v)
    return masked


async def export_report_csv_stream(
    db: AsyncSession,
    *,
    actor_id: uuid.UUID,
    request: Request | None,
    report_type: ReportType,
    start_date: datetime | None = None,
    end_date: datetime | None = None,
    status_filter: str | None = None,
    reason_code_id: uuid.UUID | None = None,
    analyst_id: uuid.UUID | None = None,
    supervisor_id: uuid.UUID | None = None,
    financial_status: str | None = None,
    batch_size: int = 500,
) -> AsyncIterator[str]:
    """Audit the export and stream filtered CSV rows in bounded batches."""
    first_page = await generate_report_rows(
        db,
        report_type=report_type,
        start_date=start_date,
        end_date=end_date,
        status_filter=status_filter,
        reason_code_id=reason_code_id,
        analyst_id=analyst_id,
        supervisor_id=supervisor_id,
        financial_status=financial_status,
        page=1,
        page_size=batch_size,
        unbounded=False,
    )

    await record_audit_log(
        db,
        action="REPORT_EXPORTED",
        entity_type="report",
        entity_id=uuid.uuid4(),
        actor_id=actor_id,
        after_data={
            "report_type": report_type.value,
            "total_rows": first_page.total,
            "filters": {
                "start_date": start_date.isoformat() if start_date else None,
                "end_date": end_date.isoformat() if end_date else None,
                "status": status_filter,
                "financial_status": financial_status,
            },
        },
        request=request,
    )
    await db.commit()

    async def _stream() -> AsyncIterator[str]:
        buf = io.StringIO()
        writer = csv.DictWriter(buf, fieldnames=first_page.columns)
        writer.writeheader()
        yield buf.getvalue()
        buf.seek(0)
        buf.truncate(0)

        for r in first_page.rows:
            writer.writerow(mask_sensitive_row(r))
        if first_page.rows:
            yield buf.getvalue()
            buf.seek(0)
            buf.truncate(0)

        total_pages = (first_page.total + batch_size - 1) // batch_size
        for page_num in range(2, total_pages + 1):
            next_page = await generate_report_rows(
                db,
                report_type=report_type,
                start_date=start_date,
                end_date=end_date,
                status_filter=status_filter,
                reason_code_id=reason_code_id,
                analyst_id=analyst_id,
                supervisor_id=supervisor_id,
                financial_status=financial_status,
                page=page_num,
                page_size=batch_size,
                unbounded=False,
            )
            for r in next_page.rows:
                writer.writerow(mask_sensitive_row(r))
            if next_page.rows:
                yield buf.getvalue()
                buf.seek(0)
                buf.truncate(0)

    return _stream()
