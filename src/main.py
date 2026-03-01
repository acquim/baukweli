"""FastAPI application entry point."""

import asyncio
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles

from src.api.v1.endpoints.scim import router as scim_router
from src.api.v1.router import router as api_router
from src.config import get_settings


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Application lifespan handler."""
    # Startup
    settings = get_settings()
    print(f"Starting Baukweli API on {settings.api_host}:{settings.api_port}")

    # Pre-load spaCy model
    try:
        from src.services.nlp.pii_redactor import get_nlp_model

        get_nlp_model()
        print("spaCy model loaded successfully")
    except Exception as e:
        print(f"Warning: Could not load spaCy model: {e}")

    # Start background sentinel if configured
    sentinel_task = None
    if settings.sentinel_check_interval_hours > 0:
        from src.services.sentinel_scheduler import sentinel_loop

        sentinel_task = asyncio.create_task(sentinel_loop())
        print(f"Sentinel loop started (every {settings.sentinel_check_interval_hours}h)")

    # Start SLA check loop if configured
    sla_task = None
    if settings.sla_check_interval_hours > 0:
        from src.services.sentinel_scheduler import sla_check_loop

        sla_task = asyncio.create_task(sla_check_loop())
        print(f"SLA check loop started (every {settings.sla_check_interval_hours}h)")

    # Start digest loop if configured
    digest_task = None
    if settings.digest_check_interval_hours > 0:
        from src.services.digest import digest_loop

        digest_task = asyncio.create_task(digest_loop())
        print(f"Digest loop started (every {settings.digest_check_interval_hours}h)")

    # Start user sync loop if configured
    user_sync_task = None
    if settings.user_sync_interval_hours > 0:
        from src.sync.auth0_sync import user_sync_loop

        user_sync_task = asyncio.create_task(user_sync_loop())
        print(f"User sync loop started (every {settings.user_sync_interval_hours}h)")

    yield

    # Shutdown
    for task in [sentinel_task, sla_task, digest_task, user_sync_task]:
        if task:
            task.cancel()
            try:
                await task
            except asyncio.CancelledError:
                pass
    print("Shutting down Baukweli API")


app = FastAPI(
    title="Baukweli - Property Maintenance Platform",
    description="Core Engine for German ERP integration with NLP-based category normalization, PII redaction, and ghost ticket detection.",
    version="1.0.0",
    lifespan=lifespan,
    docs_url="/docs",
    redoc_url="/redoc",
)

# CORS middleware
settings = get_settings()
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Include API router
app.include_router(api_router)
# SCIM 2.0 endpoints (mounted at /scim/v2, not under /api/v1)
app.include_router(scim_router)

# Serve uploaded files (photos, etc.)
_upload_dir = Path(get_settings().upload_dir)
_upload_dir.mkdir(parents=True, exist_ok=True)
app.mount("/uploads", StaticFiles(directory=str(_upload_dir)), name="uploads")


@app.get("/")
async def root():
    """Root endpoint with API information."""
    return {
        "name": "Baukweli - Property Maintenance Platform",
        "version": "1.0.0",
        "docs": "/docs",
        "health": "/api/v1/health",
    }


if __name__ == "__main__":
    import uvicorn

    settings = get_settings()
    uvicorn.run(
        "src.main:app",
        host=settings.api_host,
        port=settings.api_port,
        reload=settings.debug,
    )
