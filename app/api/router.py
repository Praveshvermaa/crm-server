from fastapi import APIRouter

from app.api.routes.auth import auth_router
from app.api.routes.leads import lead_router
from app.api.routes.agent import agent_router
from app.api.routes.integrations import router as integrations_router


api_router = APIRouter()

api_router.include_router(auth_router)
api_router.include_router(lead_router)
api_router.include_router(agent_router)
api_router.include_router(integrations_router)

