"""Grounded translation, document chatbot, and user-owned analysis history routes."""

from fastapi import APIRouter, Depends, Header, HTTPException, Request, status

from app.api.routes_analyze import _select_provider, resolve_vision_provider
from app.core.config import Settings, get_settings
from app.core.security import AuthenticatedUser, get_current_user, limiter
from app.schemas.analysis import AnalysisResultResponse
from app.schemas.chat import (
    ChatRequest,
    ChatResponse,
    HistoryEntry,
    TranslateRequest,
    TranslateResponse,
)
from app.schemas.localization import UiTranslateRequest, UiTranslateResponse
from app.services.chat_service import answer_document_question
from app.services.storage_service import (
    delete_analysis_record,
    get_analysis_record,
    list_user_history,
)
from app.services.translation_service import translate_analysis
from app.services.ui_localization import (
    get_or_translate_ui_labels,
    is_rtl_language,
    resolve_language,
)
from app.services.vision_adapter import (
    BaseVisionProvider,
    ProviderExecutionError,
    ProviderNotConfiguredError,
)

router = APIRouter(prefix="/api", tags=["Insights & History"])


@router.post("/translate/ui", response_model=UiTranslateResponse)
@limiter.limit("60/minute")
async def translate_ui_bundle(
    request: Request,  # noqa: ARG001
    body: UiTranslateRequest,
    x_gemini_api_key: str | None = Header(default=None),
    _user: AuthenticatedUser = Depends(get_current_user),
    settings: Settings = Depends(get_settings),
    provider: BaseVisionProvider = Depends(resolve_vision_provider),
) -> UiTranslateResponse:
    """Return cached or dynamically translated report/chat/pipeline UI strings for any language."""
    active_provider = _select_provider(
        provider, settings, body.vision_provider, x_gemini_api_key
    )
    lang_code, lang_name = resolve_language(body.target_language)
    labels, cached, notice = await get_or_translate_ui_labels(
        lang_code,
        active_provider,
        cloud_api_key=settings.cloud_vision_api_key,
    )
    return UiTranslateResponse(
        target_language=lang_name,
        target_language_code=lang_code,
        is_rtl=is_rtl_language(lang_code),
        cached=cached,
        labels=labels,
        notice=notice,
    )


@router.post("/translate", response_model=TranslateResponse)
@limiter.limit("30/minute")
async def translate_document_explanations(
    request: Request,  # noqa: ARG001
    body: TranslateRequest,
    x_gemini_api_key: str | None = Header(default=None),
    _user: AuthenticatedUser = Depends(get_current_user),
    settings: Settings = Depends(get_settings),
    provider: BaseVisionProvider = Depends(resolve_vision_provider),
) -> TranslateResponse:
    """Translate validated explanations while preserving original medicine names/units."""
    active_provider = _select_provider(
        provider, settings, body.vision_provider, x_gemini_api_key
    )
    try:
        return await translate_analysis(
            analysis=body.analysis,
            target_language=body.target_language,
            provider=active_provider,
            cloud_api_key=settings.cloud_vision_api_key,
        )
    except ProviderNotConfiguredError as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=str(exc),
        ) from exc
    except ProviderExecutionError as exc:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail=str(exc),
        ) from exc


@router.post("/chat", response_model=ChatResponse)
@limiter.limit("30/minute")
async def chat_with_document(
    request: Request,  # noqa: ARG001
    body: ChatRequest,
    x_gemini_api_key: str | None = Header(default=None),
    _user: AuthenticatedUser = Depends(get_current_user),
    settings: Settings = Depends(get_settings),
    provider: BaseVisionProvider = Depends(resolve_vision_provider),
) -> ChatResponse:
    """Answer document questions grounded strictly in validated extracted JSON."""
    active_provider = _select_provider(
        provider, settings, body.vision_provider, x_gemini_api_key
    )
    try:
        return await answer_document_question(
            analysis=body.analysis_context,
            question=body.question,
            language=body.language,
            provider=active_provider,
            cloud_api_key=settings.cloud_vision_api_key,
        )
    except ProviderNotConfiguredError as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=str(exc),
        ) from exc
    except ProviderExecutionError as exc:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail=str(exc),
        ) from exc


@router.get("/history", response_model=list[HistoryEntry])
async def get_analysis_history(
    user: AuthenticatedUser = Depends(get_current_user),
) -> list[HistoryEntry]:
    """List saved analyses owned by the current authenticated user or guest."""
    return list_user_history(user_id=user.user_id)


@router.get("/results/{analysis_id}", response_model=AnalysisResultResponse)
async def get_single_result(
    analysis_id: str,
    user: AuthenticatedUser = Depends(get_current_user),
) -> AnalysisResultResponse:
    """Fetch a stored analysis strictly checking resource ownership."""
    record = get_analysis_record(analysis_id=analysis_id, user_id=user.user_id)
    if not record:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Analysis result not found for this user.",
        )
    return record


@router.delete("/documents/{analysis_id}")
async def delete_document_and_analysis(
    analysis_id: str,
    user: AuthenticatedUser = Depends(get_current_user),
) -> dict:
    """Delete an analysis owned by the current user."""
    deleted = delete_analysis_record(analysis_id=analysis_id, user_id=user.user_id)
    if not deleted:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Document/analysis not found for this user.",
        )
    return {"deleted": True, "analysis_id": analysis_id}
