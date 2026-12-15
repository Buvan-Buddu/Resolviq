import uuid

from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.rbac import AuthenticatedPrincipal, Permission, require_permissions
from app.database.session import get_db
from app.schemas.portal import CardSummaryResponse
from app.services.cardholder_service import get_cardholder_card, list_cardholder_cards

router = APIRouter(prefix="/cards", tags=["Cards"])


@router.get("", response_model=list[CardSummaryResponse], summary="List cardholder's cards")
async def list_cards(
    principal: AuthenticatedPrincipal = Depends(require_permissions(Permission.CARDS_READ_OWN)),
    db: AsyncSession = Depends(get_db),
) -> list[CardSummaryResponse]:
    return await list_cardholder_cards(db, principal)


@router.get("/{card_id}", response_model=CardSummaryResponse, summary="Get card details")
async def get_card(
    card_id: uuid.UUID,
    principal: AuthenticatedPrincipal = Depends(require_permissions(Permission.CARDS_READ_OWN)),
    db: AsyncSession = Depends(get_db),
) -> CardSummaryResponse:
    return await get_cardholder_card(db, principal, card_id)
