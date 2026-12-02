"""Health and readiness check endpoints."""

from fastapi import APIRouter, Depends

from app.core.config import Settings, get_settings
from app.schemas.common import HealthResponse
from app.services.vision_adapter import get_vision_provider

router = APIRouter(tags=["Health"])


@router.api_route("/", methods=["GET", "HEAD"], summary="Root welcome payload")
def root(settings: Settings = Depends(get_settings)) -> dict:
    """Confirm the backend server is reachable."""
    return {
        "message": settings.app_name,
        "docs": "/docs",
        "health": "/health",
    }


@router.api_route(
    "/health",
    methods=["GET", "HEAD"],
    response_model=HealthResponse,
    summary="Health & AI readiness",
)
def health_check(settings: Settings = Depends(get_settings)) -> HealthResponse:
    """Return service health and honest provider configuration status."""
    provider = get_vision_provider(settings)
    gemini_ok = bool(settings.gemini_api_key.strip())
    cloud_vision_ok = bool(settings.cloud_vision_api_key.strip())
    ollama_ok = bool(settings.ollama_base_url.strip())
    available = {
        "auto": gemini_ok or cloud_vision_ok,
        "gemini": gemini_ok,
        "cloud_vision": cloud_vision_ok,
        "ollama": ollama_ok,
    }
    is_ready = available.get(settings.vision_provider, provider.is_configured())
    return HealthResponse(
        status="healthy",
        app_name=settings.app_name,
        version=settings.app_version,
        vision_provider=provider.provider_name,
        vision_model=provider.model_name,
        provider_configured=is_ready,
        available_providers=available,
        synthetic_demo_mode=settings.synthetic_demo_mode,
        traditional_ocr_used=False,
    )
