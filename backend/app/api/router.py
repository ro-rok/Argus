from fastapi import APIRouter

from app.api.routes import alerts, events, incidents

api_router = APIRouter()
api_router.include_router(alerts.router)
api_router.include_router(incidents.router)
api_router.include_router(events.router)
