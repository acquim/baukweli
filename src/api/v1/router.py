"""API v1 router aggregating all endpoints."""

from fastapi import APIRouter

from src.api.v1.endpoints import auth, auth0_webhook, briefing, buildings, dashboard, dispatch, field_mapping, health, ingest, inspections, master_data, notification_center, notifications, organization, platform_admin, role_mappings, scim_admin, tickets, ws

router = APIRouter(prefix="/api/v1")

# Include all endpoint routers
router.include_router(health.router)
router.include_router(auth.router)
router.include_router(ingest.router)
router.include_router(tickets.router)
router.include_router(buildings.router)
router.include_router(inspections.router)
router.include_router(briefing.router)
router.include_router(dashboard.router)
router.include_router(dispatch.router)
router.include_router(organization.router)
router.include_router(role_mappings.router)
router.include_router(notifications.router)
router.include_router(notification_center.router)
router.include_router(scim_admin.router)
router.include_router(field_mapping.router)
router.include_router(master_data.router)
router.include_router(platform_admin.router)
router.include_router(auth0_webhook.router)
router.include_router(ws.router)
