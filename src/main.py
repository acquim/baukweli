"""FastAPI application entry point."""

from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from src.api.v1.endpoints.scim import router as scim_router
from src.api.v1.router import router as api_router
from src.config import get_settings


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Application lifespan handler."""
    # Startup
    settings = get_settings()
    print(f"Starting HMI System API on {settings.api_host}:{settings.api_port}")

    # Pre-load spaCy model
    try:
        from src.services.nlp.pii_redactor import get_nlp_model

        get_nlp_model()
        print("spaCy model loaded successfully")
    except Exception as e:
        print(f"Warning: Could not load spaCy model: {e}")

    yield

    # Shutdown
    print("Shutting down HMI System API")


app = FastAPI(
    title="HMI System - Property Maintenance Interface",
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


@app.get("/")
async def root():
    """Root endpoint with API information."""
    return {
        "name": "HMI System - Property Maintenance Interface",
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
