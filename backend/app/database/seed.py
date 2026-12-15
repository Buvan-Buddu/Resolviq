import asyncio
from typing import Any

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.logging import get_logger
from app.database.session import AsyncSessionLocal
from app.models.dispute import ReasonCode
from app.models.enums import ReasonCodeType, RoleCode
from app.models.sla import SLAConfig
from app.models.user import Role

logger = get_logger(__name__)

SYSTEM_ROLES: list[dict[str, str]] = [
    {
        "code": RoleCode.CARDHOLDER,
        "name": "Cardholder",
        "description": "Banking customer who can submit and track their own disputes.",
    },
    {
        "code": RoleCode.DISPUTE_ANALYST,
        "name": "Dispute Analyst",
        "description": "Frontline investigator reviewing evidence, notes, and case lifecycle.",
    },
    {
        "code": RoleCode.DISPUTE_SUPERVISOR,
        "name": "Dispute Supervisor",
        "description": "Team lead overseeing SLA compliance, escalations, and approvals.",
    },
    {
        "code": RoleCode.OPERATIONS_MANAGER,
        "name": "Operations Manager",
        "description": "Senior operations owner for high-value approvals and write-offs.",
    },
    {
        "code": RoleCode.ADMINISTRATOR,
        "name": "Administrator",
        "description": "Platform administrator managing reason codes, SLAs, and RBAC.",
    },
]

REASON_CODE_SEEDS: list[dict[str, Any]] = [
    {
        "code": ReasonCodeType.FRAUD,
        "display_name": "Unauthorized / Fraudulent Transaction",
        "description": "Transaction was not authorized by the cardholder.",
        "default_sla_days": 10,
        "sla_duration_hours": 240,
        "warning_threshold_hours": 180,
        "provisional_credit_eligible": True,
        "evidence_requirements": [
            {"type": "CARDHOLDER_DECLARATION", "required": True, "label": "Signed Fraud Declaration"},
            {"type": "POLICE_REPORT", "required": False, "label": "Police Report (high value)"},
        ],
        "provisional_credit_rules": {
            "auto_eligible": True,
            "max_auto_amount": "5000.00",
            "requires_supervisor_approval_above": "5000.00",
        },
    },
    {
        "code": ReasonCodeType.DUPLICATE,
        "display_name": "Duplicate Processing",
        "description": "Single purchase was billed more than once to the card account.",
        "default_sla_days": 15,
        "sla_duration_hours": 360,
        "warning_threshold_hours": 288,
        "provisional_credit_eligible": True,
        "evidence_requirements": [
            {"type": "STATEMENT_PROOF", "required": True, "label": "Statement Showing Duplicate Charges"},
            {"type": "MERCHANT_RECEIPT", "required": False, "label": "Original Purchase Receipt"},
        ],
        "provisional_credit_rules": {
            "auto_eligible": True,
            "max_auto_amount": "2500.00",
            "requires_supervisor_approval_above": "2500.00",
        },
    },
    {
        "code": ReasonCodeType.GOODS_NOT_RECEIVED,
        "display_name": "Goods or Services Not Received",
        "description": "Paid goods or services were never delivered by the expected date.",
        "default_sla_days": 20,
        "sla_duration_hours": 480,
        "warning_threshold_hours": 384,
        "provisional_credit_eligible": True,
        "evidence_requirements": [
            {"type": "ORDER_CONFIRMATION", "required": True, "label": "Order Confirmation / Invoice"},
            {"type": "MERCHANT_CORRESPONDENCE", "required": True, "label": "Attempted Contact with Merchant"},
        ],
        "provisional_credit_rules": {
            "auto_eligible": False,
            "requires_analyst_review": True,
            "requires_supervisor_approval_above": "1000.00",
        },
    },
    {
        "code": ReasonCodeType.DEFECTIVE_GOODS,
        "display_name": "Defective or Not as Described",
        "description": "Delivered merchandise or services were damaged, defective, or misrepresented.",
        "default_sla_days": 20,
        "sla_duration_hours": 480,
        "warning_threshold_hours": 384,
        "provisional_credit_eligible": False,
        "evidence_requirements": [
            {"type": "DEFECT_PHOTOS", "required": True, "label": "Photographic Evidence of Defect"},
            {"type": "RETURN_PROOF", "required": False, "label": "Proof of Return Shipment"},
        ],
        "provisional_credit_rules": {
            "auto_eligible": False,
            "requires_supervisor_approval": True,
        },
    },
    {
        "code": ReasonCodeType.INCORRECT_AMOUNT,
        "display_name": "Incorrect Transaction Amount",
        "description": "Charged amount differs from the authorized receipt or agreed price.",
        "default_sla_days": 15,
        "sla_duration_hours": 360,
        "warning_threshold_hours": 288,
        "provisional_credit_eligible": True,
        "evidence_requirements": [
            {"type": "AUTHORIZED_RECEIPT", "required": True, "label": "Receipt Showing Agreed Amount"},
        ],
        "provisional_credit_rules": {
            "auto_eligible": True,
            "max_auto_amount": "1500.00",
            "requires_supervisor_approval_above": "1500.00",
        },
    },
    {
        "code": ReasonCodeType.CANCELLED_RECURRING,
        "display_name": "Cancelled Recurring Transaction",
        "description": "Merchant continued billing after subscription or recurring service was cancelled.",
        "default_sla_days": 15,
        "sla_duration_hours": 360,
        "warning_threshold_hours": 288,
        "provisional_credit_eligible": True,
        "evidence_requirements": [
            {"type": "CANCELLATION_PROOF", "required": True, "label": "Cancellation Confirmation"},
        ],
        "provisional_credit_rules": {
            "auto_eligible": True,
            "max_auto_amount": "1000.00",
            "requires_supervisor_approval_above": "1000.00",
        },
    },
]


async def seed_initial_data(session: AsyncSession) -> dict[str, int]:
    """Idempotently seed system roles, dispute reason codes, and SLA configurations."""
    created_roles = 0
    created_reason_codes = 0
    created_sla_configs = 0

    for role_data in SYSTEM_ROLES:
        existing_role = await session.scalar(select(Role).where(Role.code == role_data["code"]))
        if existing_role is None:
            session.add(
                Role(
                    code=role_data["code"],
                    name=role_data["name"],
                    description=role_data["description"],
                    is_active=True,
                )
            )
            created_roles += 1

    for rc_data in REASON_CODE_SEEDS:
        reason_code = await session.scalar(
            select(ReasonCode).where(ReasonCode.code == rc_data["code"])
        )
        if reason_code is None:
            reason_code = ReasonCode(
                code=rc_data["code"],
                display_name=rc_data["display_name"],
                description=rc_data["description"],
                is_active=True,
                default_sla_days=rc_data["default_sla_days"],
                evidence_requirements=rc_data["evidence_requirements"],
                provisional_credit_eligible=rc_data["provisional_credit_eligible"],
                provisional_credit_rules=rc_data["provisional_credit_rules"],
            )
            session.add(reason_code)
            await session.flush()
            created_reason_codes += 1

        existing_sla = await session.scalar(
            select(SLAConfig).where(SLAConfig.reason_code_id == reason_code.id)
        )
        if existing_sla is None:
            session.add(
                SLAConfig(
                    reason_code_id=reason_code.id,
                    sla_duration_hours=rc_data["sla_duration_hours"],
                    warning_threshold_hours=rc_data["warning_threshold_hours"],
                    is_active=True,
                )
            )
            created_sla_configs += 1

    await session.commit()
    return {
        "roles_created": created_roles,
        "reason_codes_created": created_reason_codes,
        "sla_configs_created": created_sla_configs,
    }


async def main() -> None:
    async with AsyncSessionLocal() as session:
        summary = await seed_initial_data(session)
        logger.info("Seed completed: %s", summary)
        print(f"Seed completed: {summary}")


if __name__ == "__main__":
    asyncio.run(main())
