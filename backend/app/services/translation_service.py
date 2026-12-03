"""Grounded explanation translation preserving exact medicine names, values, and units."""

import asyncio
import json

from pydantic import BaseModel, Field

from app.core.logging import get_logger
from app.prompts.medical_prompts import GROUNDED_TRANSLATION_PROMPT
from app.schemas.analysis import AnalysisResultResponse
from app.schemas.chat import TranslateResponse
from app.schemas.localization import TranslatedUiLabels
from app.services.safety_service import enforce_safe_output_text
from app.services.ui_localization import (
    CANONICAL_EN_UI,
    LANGUAGE_LABELS,
    VERIFIED_DISCLAIMERS,
    get_cached_ui_labels,
    get_or_translate_ui_labels,
    is_rtl_language,
    resolve_language,
    translate_texts_via_cloud_api,
)
from app.services.vision_adapter import (
    BaseVisionProvider,
    ProviderExecutionError,
    ProviderNotConfiguredError,
)

logger = get_logger("ai_medical.translation")


class _TranslatedPayload(BaseModel):
    translated_summary: str
    test_explanations: list[str] = Field(default_factory=list)
    medicine_explanations: list[str] = Field(default_factory=list)
    diagram_descriptions: list[str] = Field(default_factory=list)
    translated_complaints: list[str] = Field(default_factory=list)
    translated_advised_tests: list[str] = Field(default_factory=list)
    translated_abbreviation_notes: list[list[str]] = Field(default_factory=list)
    translated_medicine_categories: list[str | None] = Field(default_factory=list)
    translated_medicine_instructions: list[str | None] = Field(default_factory=list)
    translated_disclaimer: str = ""
    preserved_notice: str = ""


def _preserved_response(
    analysis: AnalysisResultResponse,
    target_language: str,
    target_language_code: str,
    ui_labels: TranslatedUiLabels | None = None,
    preserved_notice: str | None = None,
) -> TranslateResponse:
    kwargs: dict = {}
    if preserved_notice:
        kwargs["preserved_notice"] = preserved_notice
    return TranslateResponse(
        target_language=target_language,
        target_language_code=target_language_code,
        is_rtl=is_rtl_language(target_language_code),
        translated_summary=analysis.summary,
        test_explanations=[t.explanation for t in analysis.tests],
        medicine_explanations=[m.explanation for m in analysis.medicines],
        diagram_descriptions=[d.educational_description for d in analysis.diagrams],
        translated_complaints=list(analysis.metadata.chief_complaints),
        translated_advised_tests=list(analysis.metadata.advised_tests),
        translated_abbreviation_notes=[list(m.abbreviation_notes) for m in analysis.medicines],
        translated_medicine_categories=[m.category for m in analysis.medicines],
        translated_medicine_instructions=[m.instructions for m in analysis.medicines],
        translated_disclaimer=VERIFIED_DISCLAIMERS.get(
            target_language_code, analysis.disclaimer
        ),
        ui_labels=ui_labels,
        **kwargs,
    )


async def _cloud_translate_analysis(
    analysis: AnalysisResultResponse,
    lang_code: str,
    lang_name: str,
    cloud_api_key: str | None,
    ui_labels: TranslatedUiLabels,
) -> TranslateResponse | None:
    """Batch-translate clinical fields cleanly via Cloud Translation v2 when LLM is unavailable."""
    if not cloud_api_key:
        return None

    # Pack all non-empty strings in order for a single HTTP request
    segments: list[str] = []

    def add_seg(text: str | None) -> int | None:
        if not text:
            return None
        idx = len(segments)
        segments.append(text)
        return idx

    sum_idx = add_seg(analysis.summary)
    test_idxs = [add_seg(t.explanation) for t in analysis.tests]
    med_idxs = [add_seg(m.explanation) for m in analysis.medicines]
    diag_idxs = [add_seg(d.educational_description) for d in analysis.diagrams]
    comp_idxs = [add_seg(c) for c in analysis.metadata.chief_complaints]
    adv_idxs = [add_seg(a) for a in analysis.metadata.advised_tests]
    cat_idxs = [add_seg(m.category) for m in analysis.medicines]
    instr_idxs = [add_seg(m.instructions) for m in analysis.medicines]

    note_idxs: list[list[tuple[str, int | None]]] = []
    for med in analysis.medicines:
        med_pairs: list[tuple[str, int | None]] = []
        for note in med.abbreviation_notes:
            if ":" in note:
                prefix, rest = note.split(":", 1)
                med_pairs.append((f"{prefix.strip()}: ", add_seg(rest.strip())))
            else:
                med_pairs.append(("", add_seg(note)))
        note_idxs.append(med_pairs)

    disc_idx = None if lang_code in VERIFIED_DISCLAIMERS else add_seg(analysis.disclaimer)
    notice_idx = add_seg(
        "Original medicine names, numeric values, and clinical units are preserved verbatim."
    )

    if not segments:
        return None

    translated = await translate_texts_via_cloud_api(segments, lang_code, cloud_api_key)
    if not translated:
        return None

    def pick(idx: int | None, fallback: str = "") -> str:
        if idx is None or idx >= len(translated):
            return fallback
        return enforce_safe_output_text(translated[idx])

    return TranslateResponse(
        target_language=lang_name,
        target_language_code=lang_code,
        is_rtl=is_rtl_language(lang_code),
        translated_summary=pick(sum_idx, analysis.summary),
        test_explanations=[pick(i, t.explanation) for i, t in zip(test_idxs, analysis.tests, strict=True)],
        medicine_explanations=[
            pick(i, m.explanation) for i, m in zip(med_idxs, analysis.medicines, strict=True)
        ],
        diagram_descriptions=[
            pick(i, d.educational_description)
            for i, d in zip(diag_idxs, analysis.diagrams, strict=True)
        ],
        translated_complaints=[
            pick(i, c) for i, c in zip(comp_idxs, analysis.metadata.chief_complaints, strict=True) if c
        ],
        translated_advised_tests=[
            pick(i, a) for i, a in zip(adv_idxs, analysis.metadata.advised_tests, strict=True) if a
        ],
        translated_abbreviation_notes=[
            [f"{prefix}{pick(idx)}".strip() for prefix, idx in pairs if idx is not None]
            for pairs in note_idxs
        ],
        translated_medicine_categories=[
            pick(i) if m.category else None
            for i, m in zip(cat_idxs, analysis.medicines, strict=True)
        ],
        translated_medicine_instructions=[
            pick(i) if m.instructions else None
            for i, m in zip(instr_idxs, analysis.medicines, strict=True)
        ],
        translated_disclaimer=(
            VERIFIED_DISCLAIMERS.get(lang_code) or pick(disc_idx, analysis.disclaimer)
        ),
        ui_labels=ui_labels,
        preserved_notice=pick(notice_idx),
    )


async def translate_analysis(
    analysis: AnalysisResultResponse,
    target_language: str,
    provider: BaseVisionProvider,
    cloud_api_key: str | None = None,
) -> TranslateResponse:
    """Translate validated explanations + UI labels for any selected language cleanly."""
    lang_code, lang_name = resolve_language(target_language)

    if lang_code == "en":
        return _preserved_response(analysis, "English", "en", ui_labels=CANONICAL_EN_UI)

    if not provider.is_configured() and not (cloud_api_key or "").strip():
        raise ProviderNotConfiguredError(
            "No Vision/LLM provider is configured for multilingual translation."
        )

    cached_ui = get_cached_ui_labels(lang_code)

    # Only short-circuit when user explicitly picked Cloud Vision OCR-only mode
    if provider.provider_name == "cloud_vision":
        ui_labels, _, _ = await get_or_translate_ui_labels(
            lang_code, provider, cloud_api_key=cloud_api_key
        )
        cloud_res = await _cloud_translate_analysis(
            analysis, lang_code, lang_name, cloud_api_key, ui_labels
        )
        if cloud_res:
            return cloud_res
        return _preserved_response(
            analysis,
            f"{lang_name} (OCR Preserved)",
            lang_code,
            ui_labels=ui_labels,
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
        "chief_complaints": list(analysis.metadata.chief_complaints),
        "advised_tests": list(analysis.metadata.advised_tests),
        "abbreviation_notes": [list(m.abbreviation_notes) for m in analysis.medicines],
        "medicine_categories": [m.category for m in analysis.medicines],
        "medicine_instructions": [m.instructions for m in analysis.medicines],
        "disclaimer": analysis.disclaimer,
        "preserved_notice": (
            "Original medicine names, numeric values, and clinical units are preserved verbatim."
        ),
    }

    prompt = (
        GROUNDED_TRANSLATION_PROMPT.format(target_language=lang_name)
        + "\n\nValidated JSON to translate:\n"
        + json.dumps(payload, ensure_ascii=False)
    )

    try:
        if cached_ui is None:
            result, (ui_labels, _, _) = await asyncio.gather(
                provider.generate_structured_text(prompt, _TranslatedPayload),
                get_or_translate_ui_labels(lang_code, provider, cloud_api_key=cloud_api_key),
            )
        else:
            result = await provider.generate_structured_text(prompt, _TranslatedPayload)
            ui_labels = cached_ui
    except ProviderExecutionError:
        if provider.provider_name == "auto":
            ui_labels, _, _ = await get_or_translate_ui_labels(
                lang_code, provider, cloud_api_key=cloud_api_key
            )
            cloud_res = await _cloud_translate_analysis(
                analysis, lang_code, lang_name, cloud_api_key, ui_labels
            )
            if cloud_res:
                return cloud_res
            return _preserved_response(
                analysis,
                f"{lang_name} (OCR Preserved)",
                lang_code,
                ui_labels=ui_labels,
                preserved_notice=(
                    "Gemini translation was unavailable; original validated English fields preserved."
                ),
            )
        raise

    return TranslateResponse(
        target_language=lang_name,
        target_language_code=lang_code,
        is_rtl=is_rtl_language(lang_code),
        translated_summary=enforce_safe_output_text(result.translated_summary),
        test_explanations=[enforce_safe_output_text(x) for x in result.test_explanations],
        medicine_explanations=[
            enforce_safe_output_text(x) for x in result.medicine_explanations
        ],
        diagram_descriptions=[
            enforce_safe_output_text(x) for x in result.diagram_descriptions
        ],
        translated_complaints=[
            enforce_safe_output_text(x) for x in result.translated_complaints if x
        ],
        translated_advised_tests=[
            enforce_safe_output_text(x) for x in result.translated_advised_tests if x
        ],
        translated_abbreviation_notes=[
            [enforce_safe_output_text(n) for n in notes if n]
            for notes in result.translated_abbreviation_notes
        ],
        translated_medicine_categories=[
            enforce_safe_output_text(c) if c else None
            for c in result.translated_medicine_categories
        ],
        translated_medicine_instructions=[
            enforce_safe_output_text(instr) if instr else None
            for instr in result.translated_medicine_instructions
        ],
        translated_disclaimer=(
            VERIFIED_DISCLAIMERS.get(lang_code)
            or (
                enforce_safe_output_text(result.translated_disclaimer)
                if result.translated_disclaimer
                else None
            )
        ),
        ui_labels=ui_labels,
        **(
            {"preserved_notice": enforce_safe_output_text(result.preserved_notice)}
            if result.preserved_notice
            else {}
        ),
    )
