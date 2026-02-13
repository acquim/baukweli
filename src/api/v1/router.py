"""API v1 router aggregating all endpoints."""

from fastapi import APIRouter

from src.api.v1.endpoints import health, ingest, tickets

router = APIRouter(prefix="/api/v1")

# Include all endpoint routers
router.include_router(health.router)
router.include_router(ingest.router)
router.include_router(tickets.router)
