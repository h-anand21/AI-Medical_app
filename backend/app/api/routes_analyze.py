"""Multimodal document analysis routes sharing one unified validation/pipeline helper."""

from fastapi import APIRouter, Depends, File, Form, Header, HTTPException, Request, UploadFile, status

from app.core.config import Settings, get_settings
from app.core.security import AuthenticatedUser, get_current_user, limiter
from app.schemas.analysis import AnalysisResultResponse
from app.services.analysis_pipeline import run_document_analysis
from app.services.upload_validator import validate_upload_bytes
from app.services.vision_adapter import (
    BaseVisionProvider,
    ProviderExecutionError,
    ProviderNotConfiguredError,
    get_vision_provider,
)

router = APIRouter(tags=["Analyze"])


def resolve_vision_provider(settings: Settings = Depends(get_settings)) -> BaseVisionProvider:
    """FastAPI dependency allowing clean test overrides of the AI provider."""
    return get_vision_provider(settings)


def _select_provider(
    default_provider: BaseVisionProvider,
    settings: Settings,
    requested_provider: str | None,
    custom_gemini_key: str | None = None,
) -> BaseVisionProvider:
    """Respect test mock overrides while allowing UI provider switching & ephemeral backup keys."""
    if default_provider.provider_name == "mock":
        return default_provider
    active_settings = settings
    clean_custom = (custom_gemini_key or "").strip()
    if clean_custom:
        combined_pool = ",".join(
            p for p in [settings.gemini_api_key, settings.gemini_api_keys] if p and p.strip()
        )
        active_settings = settings.model_copy(
            update={"gemini_api_key": clean_custom, "gemini_api_keys": combined_pool}
        )
    if requested_provider or clean_custom:
        return get_vision_provider(active_settings, override=requested_provider)
    return default_provider


async def _execute_analysis(
    file: UploadFile,
    document_type: str,
    language: str,
    user: AuthenticatedUser,
    settings: Settings,
    provider: BaseVisionProvider,
    vision_provider: str | None = None,
    custom_gemini_key: str | None = None,
) -> AnalysisResultResponse:
    active_provider = _select_provider(provider, settings, vision_provider, custom_gemini_key)
    raw_bytes = await file.read()
    validated = validate_upload_bytes(
        data=raw_bytes,
        filename=file.filename,
        declared_mime=file.content_type,
        settings=settings,
    )

    try:
        return await run_document_analysis(
            upload=validated,
            requested_document_type=document_type,
            target_language=language,
            user_id=user.user_id,
            settings=settings,
            provider=active_provider,
        )
    except ProviderNotConfiguredError as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail={
                "error": "vision_provider_not_configured",
                "message": str(exc),
                "validated_document": {
                    "document_id": validated.document_id,
                    "filename": validated.filename,
                    "detected_mime": validated.detected_mime,
                    "page_count": validated.page_count,
                },
            },
        ) from exc
    except ProviderExecutionError as exc:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail={
                "error": "vision_provider_error",
                "message": str(exc),
            },
        ) from exc


@router.post("/api/analyze/auto", response_model=AnalysisResultResponse)
@router.post("/analyze", response_model=AnalysisResultResponse, include_in_schema=False)
@limiter.limit("30/minute")
async def analyze_auto(
    request: Request,  # noqa: ARG001 - required by SlowAPI limiter
    file: UploadFile = File(...),
    document_type: str = Form("Medical Report"),
    language: str = Form("en"),
    vision_provider: str | None = Form(None),
    x_gemini_api_key: str | None = Header(default=None),
    user: AuthenticatedUser = Depends(get_current_user),
    settings: Settings = Depends(get_settings),
    provider: BaseVisionProvider = Depends(resolve_vision_provider),
) -> AnalysisResultResponse:
    """Auto-classify and analyze a medical report, prescription, or diagram."""
    return await _execute_analysis(
        file, document_type, language, user, settings, provider, vision_provider, x_gemini_api_key
    )


@router.post("/api/analyze/report", response_model=AnalysisResultResponse)
@limiter.limit("30/minute")
async def analyze_report(
    request: Request,  # noqa: ARG001
    file: UploadFile = File(...),
    language: str = Form("en"),
    vision_provider: str | None = Form(None),
    x_gemini_api_key: str | None = Header(default=None),
    user: AuthenticatedUser = Depends(get_current_user),
    settings: Settings = Depends(get_settings),
    provider: BaseVisionProvider = Depends(resolve_vision_provider),
) -> AnalysisResultResponse:
    """Analyze a printed medical/lab report."""
    return await _execute_analysis(
        file, "Medical Report", language, user, settings, provider, vision_provider, x_gemini_api_key
    )


@router.post("/api/analyze/prescription", response_model=AnalysisResultResponse)
@limiter.limit("30/minute")
async def analyze_prescription(
    request: Request,  # noqa: ARG001
    file: UploadFile = File(...),
    language: str = Form("en"),
    vision_provider: str | None = Form(None),
    x_gemini_api_key: str | None = Header(default=None),
    user: AuthenticatedUser = Depends(get_current_user),
    settings: Settings = Depends(get_settings),
    provider: BaseVisionProvider = Depends(resolve_vision_provider),
) -> AnalysisResultResponse:
    """Analyze a handwritten prescription with two-pass verification."""
    return await _execute_analysis(
        file, "Prescription", language, user, settings, provider, vision_provider, x_gemini_api_key
    )


@router.post("/api/analyze/diagram", response_model=AnalysisResultResponse)
@limiter.limit("30/minute")
async def analyze_diagram(
    request: Request,  # noqa: ARG001
    file: UploadFile = File(...),
    language: str = Form("en"),
    vision_provider: str | None = Form(None),
    x_gemini_api_key: str | None = Header(default=None),
    user: AuthenticatedUser = Depends(get_current_user),
    settings: Settings = Depends(get_settings),
    provider: BaseVisionProvider = Depends(resolve_vision_provider),
) -> AnalysisResultResponse:
    """Analyze medical diagrams, labels, arrows, and annotations."""
    return await _execute_analysis(
        file, "Diagram", language, user, settings, provider, vision_provider, x_gemini_api_key
    )
