import uuid

from fastapi import APIRouter, Depends

from app.core.rbac import (
    AuthenticatedPrincipal,
    Permission,
    ensure_cardholder_ownership,
    require_permissions,
)

router = APIRouter(prefix="/workspaces", tags=["Workspaces"])


@router.get("/cardholder/{cardholder_id}")
async def cardholder_workspace_entry(
    cardholder_id: uuid.UUID,
    principal: AuthenticatedPrincipal = Depends(require_permissions(Permission.DISPUTES_READ_OWN)),
) -> dict[str, str]:
    """Cardholder workspace entry enforcing strict ownership isolation."""
    ensure_cardholder_ownership(principal, cardholder_id)
    return {"workspace": "cardholder", "cardholder_id": str(cardholder_id)}


@router.get("/analyst")
async def analyst_workspace_entry(
    _principal: AuthenticatedPrincipal = Depends(require_permissions(Permission.CASES_READ_ASSIGNED)),
) -> dict[str, str]:
    return {"workspace": "analyst"}


@router.get("/supervisor")
async def supervisor_workspace_entry(
    _principal: AuthenticatedPrincipal = Depends(require_permissions(Permission.QUEUES_READ)),
) -> dict[str, str]:
    return {"workspace": "supervisor"}


@router.get("/operations")
async def operations_workspace_entry(
    _principal: AuthenticatedPrincipal = Depends(require_permissions(Permission.REPORTS_READ_OPERATIONAL)),
) -> dict[str, str]:
    return {"workspace": "operations"}
