"""Grounded explanation translation preserving exact medicine names, values, and units."""

import json

from pydantic import BaseModel, Field

from app.prompts.medical_prompts import GROUNDED_TRANSLATION_PROMPT
from app.schemas.analysis import AnalysisResultResponse
from app.schemas.chat import TranslateResponse
from app.services.safety_service import enforce_safe_output_text
from app.services.vision_adapter import (
    BaseVisionProvider,
    ProviderExecutionError,
    ProviderNotConfiguredError,
)

LANGUAGE_LABELS = {
    "en": "English",
    "hi": "Hindi",
    "bn": "Bengali",
}


class _TranslatedPayload(BaseModel):
    translated_summary: str
    test_explanations: list[str] = Field(default_factory=list)
    medicine_explanations: list[str] = Field(default_factory=list)
    diagram_descriptions: list[str] = Field(default_factory=list)


async def translate_analysis(
    analysis: AnalysisResultResponse,
    target_language: str,
    provider: BaseVisionProvider,
) -> TranslateResponse:
    """Translate validated explanations while keeping numbers, units, and medicine names intact."""
    lang_code = target_language.strip().lower()
    lang_name = LANGUAGE_LABELS.get(lang_code, target_language.strip())

    if lang_code in ("en", "english"):
        return TranslateResponse(
            target_language="English",
            translated_summary=analysis.summary,
            test_explanations=[t.explanation for t in analysis.tests],
            medicine_explanations=[m.explanation for m in analysis.medicines],
            diagram_descriptions=[d.educational_description for d in analysis.diagrams],
        )

    if not provider.is_configured():
        raise ProviderNotConfiguredError(
            "No Vision/LLM provider is configured for multilingual translation."
        )

    active_provider = getattr(provider, "last_used_provider", provider.provider_name)
    if provider.provider_name == "cloud_vision" or active_provider == "cloud_vision":
        return TranslateResponse(
            target_language=f"{lang_name} (OCR Preserved)",
            translated_summary=analysis.summary,
            test_explanations=[t.explanation for t in analysis.tests],
            medicine_explanations=[m.explanation for m in analysis.medicines],
            diagram_descriptions=[d.educational_description for d in analysis.diagrams],
            preserved_notice=(
                "Cloud Vision OCR extracts original text & values without AI translation. "
                "Switch Vision Engine to Google Gemini or Ollama in Settings for translated output."
            ),
        )

    payload = {
        "summary": analysis.summary,
        "test_explanations": [t.explanation for t in analysis.tests],
        "medicine_explanations": [m.explanation for m in analysis.medicines],
        "diagram_descriptions": [d.educational_description for d in analysis.diagrams],
    }

    prompt = (
        GROUNDED_TRANSLATION_PROMPT.format(target_language=lang_name)
        + "\n\nValidated JSON to translate:\n"
        + json.dumps(payload, ensure_ascii=False)
    )

    try:
        result = await provider.generate_structured_text(prompt, _TranslatedPayload)
    except ProviderExecutionError:
        if provider.provider_name == "auto":
            return TranslateResponse(
                target_language=f"{lang_name} (OCR Preserved)",
                translated_summary=analysis.summary,
                test_explanations=[t.explanation for t in analysis.tests],
                medicine_explanations=[m.explanation for m in analysis.medicines],
                diagram_descriptions=[d.educational_description for d in analysis.diagrams],
                preserved_notice=(
                    "Gemini translation was unavailable; original validated English fields preserved."
                ),
            )
        raise

    return TranslateResponse(
        target_language=lang_name,
        translated_summary=enforce_safe_output_text(result.translated_summary),
        test_explanations=[enforce_safe_output_text(x) for x in result.test_explanations],
        medicine_explanations=[
            enforce_safe_output_text(x) for x in result.medicine_explanations
        ],
        diagram_descriptions=[
            enforce_safe_output_text(x) for x in result.diagram_descriptions
        ],
    )
