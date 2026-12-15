from fastapi import APIRouter

from app.api.v1.admin import router as admin_router
from app.api.v1.analyst import router as analyst_router
from app.api.v1.analytics import router as analytics_router
from app.api.v1.approvals import router as approvals_router
from app.api.v1.audit import router as audit_router
from app.api.v1.auth import router as auth_router
from app.api.v1.cardholder import router as cardholder_router
from app.api.v1.cards import router as cards_router
from app.api.v1.credits import router as credits_router
from app.api.v1.disputes import router as disputes_router
from app.api.v1.health import router as health_router
from app.api.v1.network import router as network_router
from app.api.v1.notifications import router as notifications_router
from app.api.v1.operations import router as operations_router
from app.api.v1.reason_codes import router as reason_codes_router
from app.api.v1.reports import router as reports_router
from app.api.v1.supervisor import router as supervisor_router
from app.api.v1.transactions import router as transactions_router
from app.api.v1.users import router as users_router
from app.api.v1.workspaces import router as workspaces_router

api_v1_router = APIRouter()
api_v1_router.include_router(health_router)
api_v1_router.include_router(auth_router)
api_v1_router.include_router(users_router)
api_v1_router.include_router(admin_router)
api_v1_router.include_router(analyst_router)
api_v1_router.include_router(workspaces_router)
api_v1_router.include_router(cardholder_router)
api_v1_router.include_router(cards_router)
api_v1_router.include_router(transactions_router)
api_v1_router.include_router(reason_codes_router)
api_v1_router.include_router(disputes_router)
api_v1_router.include_router(credits_router)
api_v1_router.include_router(network_router)
api_v1_router.include_router(notifications_router)
api_v1_router.include_router(approvals_router)
api_v1_router.include_router(supervisor_router)
api_v1_router.include_router(operations_router)
api_v1_router.include_router(analytics_router)
api_v1_router.include_router(reports_router)
api_v1_router.include_router(audit_router)
