"""End-to-end multimodal document analysis pipeline coordinator."""

import uuid

from app.core.config import Settings
from app.core.logging import get_logger
from app.prompts.medical_prompts import (
    BASE_EXTRACTION_PROMPT,
    HANDWRITING_REREAD_PROMPT,
)
from app.schemas.analysis import (
    AnalysisResultResponse,
    DocumentMetadata,
    RawVLMExtraction,
    RereadPrescriptionPass,
    ValidatedDiagramItem,
    ValidatedMedicineItem,
    ValidatedTestItem,
)
from app.schemas.document import PagePreviewMeta
from app.services.confidence_service import compute_field_reliability
from app.services.diagram_service import validate_diagram_item
from app.services.explanation_service import build_test_explanation
from app.services.handwriting_service import reconcile_medicine_passes, select_best_pass2_match
from app.services.lexicon_service import lookup_rxnorm_reference
from app.services.image_processor import ProcessedPageImage, preprocess_page_image
from app.services.medical_validator import validate_test_item
from app.services.pdf_processor import render_pdf_pages
from app.services.safety_service import enforce_safe_output_text
from app.services.storage_service import controlled_temp_workspace, save_analysis_record
from app.services.translation_service import translate_analysis
from app.services.upload_validator import ValidatedUpload
from app.services.vision_adapter import (
    BaseVisionProvider,
    ProviderNotConfiguredError,
)

logger = get_logger("ai_medical.pipeline")


def prepare_document_pages(upload: ValidatedUpload) -> list[ProcessedPageImage]:
    """Render PDF or prepare image into clean RGB PNG pages with quality metrics."""
    with controlled_temp_workspace() as _tmp:
        # Temp dir guaranteed isolated & wiped on exit; work on validated in-memory streams
        if upload.kind == "pdf":
            rendered = render_pdf_pages(upload.raw_bytes)
            return [
                preprocess_page_image(page.png_bytes, page_number=page.page_number)
                for page in rendered
            ]
        return [preprocess_page_image(upload.raw_bytes, page_number=1)]


async def run_document_analysis(
    upload: ValidatedUpload,
    requested_document_type: str,
    target_language: str,
    user_id: str,
    settings: Settings,
    provider: BaseVisionProvider,
) -> AnalysisResultResponse:
    """
    Execute the complete pipeline:
    Preprocess -> Vision AI Extraction -> Two-Pass Handwriting Check ->
    Deterministic Validation -> Reliability -> Diagrams -> Grounded Explanations -> Translation.
    """
    processed_pages = prepare_document_pages(upload)
    primary_quality = processed_pages[0].quality
    page_metas = [
        PagePreviewMeta(
            page_number=p.page_number,
            width=p.quality.width,
            height=p.quality.height,
            quality=p.quality,
        )
        for p in processed_pages
    ]

    analysis_id = f"anl_{uuid.uuid4().hex[:12]}"

    # If no real AI provider key / local server is configured, do NOT fabricate AI data.
    if not provider.is_configured():
        raise ProviderNotConfiguredError(
            "Vision AI provider is not configured yet. Set GEMINI_API_KEY in backend/.env "
            "or start Ollama with qwen3-vl:4b and set VISION_PROVIDER=ollama."
        )

    all_tests: list[ValidatedTestItem] = []
    all_medicines: list[ValidatedMedicineItem] = []
    all_diagrams: list[ValidatedDiagramItem] = []
    all_tables = []
    summaries: list[str] = []
    warnings: list[str] = list(primary_quality.warnings)
    detected_type = "unknown"
    merged_meta = DocumentMetadata()

    for page in processed_pages:
        prompt = BASE_EXTRACTION_PROMPT.format(
            requested_type=requested_document_type,
            target_language="English",
            page_number=page.page_number,
        )
        raw_page: RawVLMExtraction = await provider.analyze_image(
            image_bytes=page.png_bytes,
            mime_type="image/png",
            prompt=prompt,
            schema=RawVLMExtraction,
        )

        # Merge visible letterhead/patient/advised-test metadata cleanly across pages
        page_meta = raw_page.metadata
        merged_meta.doctor_name = merged_meta.doctor_name or page_meta.doctor_name
        merged_meta.clinic_name = merged_meta.clinic_name or page_meta.clinic_name
        merged_meta.patient_name = merged_meta.patient_name or page_meta.patient_name
        merged_meta.patient_age_sex = merged_meta.patient_age_sex or page_meta.patient_age_sex
        merged_meta.document_date = merged_meta.document_date or page_meta.document_date
        for comp in page_meta.chief_complaints:
            if comp and comp.strip() and comp.strip() not in merged_meta.chief_complaints:
                merged_meta.chief_complaints.append(comp.strip())
        for adv in page_meta.advised_tests:
            if adv and adv.strip() and adv.strip() not in merged_meta.advised_tests:
                merged_meta.advised_tests.append(adv.strip())

        if detected_type == "unknown" and raw_page.document_type != "unknown":
            detected_type = raw_page.document_type
        elif detected_type != "unknown" and raw_page.document_type not in ("unknown", detected_type):
            detected_type = "mixed"

        if raw_page.summary:
            summaries.append(enforce_safe_output_text(raw_page.summary))
        warnings.extend(raw_page.warnings)

        # Deterministic validation for lab/report tests (moving advised-only orders cleanly to metadata)
        for raw_test in raw_page.tests:
            src_low = (raw_test.source_text or "").lower()
            if (
                raw_test.value is None
                and raw_test.unit is None
                and raw_test.reference_range is None
                and raw_test.name
                and ("adv" in src_low or raw_test.name.strip().upper() in {"CBC", "LFT", "KFT", "USG", "X-RAY", "ECG", "MRI", "CT"})
            ):
                clean_adv = raw_test.name.strip()
                if clean_adv not in merged_meta.advised_tests:
                    merged_meta.advised_tests.append(clean_adv)
                continue
            raw_test.page_number = page.page_number
            reliability = compute_field_reliability(
                quality=page.quality,
                readability=raw_test.readability,
                agreement="single_pass",
                has_source=bool(raw_test.source_text),
            )
            validated_test = validate_test_item(raw_test, reliability=reliability)
            validated_test.explanation = build_test_explanation(validated_test)
            all_tests.append(validated_test)

        # Two-pass handwriting verification whenever medicines are extracted
        pass2_meds = []
        if raw_page.medicines:
            needs_reread = any(
                m.readability in ("partial", "unreadable") for m in raw_page.medicines
            ) or "prescription" in requested_document_type.lower()
            if needs_reread:
                try:
                    reread = await provider.analyze_image(
                        image_bytes=page.png_bytes,
                        mime_type="image/png",
                        prompt=HANDWRITING_REREAD_PROMPT,
                        schema=RereadPrescriptionPass,
                    )
                    pass2_meds = reread.medicines
                    warnings.extend(reread.notes)
                except Exception as exc:
                    logger.info("Second handwriting pass skipped: %s", type(exc).__name__)

        used_pass2: set[int] = set()
        for raw_med in raw_page.medicines:
            raw_med.page_number = page.page_number
            pass2_match = select_best_pass2_match(raw_med, pass2_meds, used_pass2)
            validated_med = reconcile_medicine_passes(
                pass1=raw_med,
                pass2=pass2_match,
                reliability_fn=lambda readability, agreement, has_source, q=page.quality: compute_field_reliability(
                    quality=q,
                    readability=readability,
                    agreement=agreement,
                    has_source=has_source,
                ),
            )
            if (
                settings.enable_public_drug_lookup
                and validated_med.name
                and not validated_med.lexicon_match
            ):
                rxnorm_info = await lookup_rxnorm_reference(validated_med.name)
                if rxnorm_info:
                    validated_med.generic_composition = rxnorm_info
            all_medicines.append(validated_med)

        # Diagrams & tables
        for raw_diag in raw_page.diagrams:
            raw_diag.page_number = page.page_number
            all_diagrams.append(validate_diagram_item(raw_diag))

        for tbl in raw_page.tables:
            tbl.page_number = page.page_number
            all_tables.append(tbl)

    combined_summary = (
        " ".join(summaries).strip()
        or f"Processed {len(processed_pages)} page(s) as {detected_type}."
    )
    actual_provider = getattr(provider, "last_used_provider", provider.provider_name)
    actual_model = getattr(provider, "last_used_model", provider.model_name)

    result = AnalysisResultResponse(
        analysis_id=analysis_id,
        ai_status="completed",
        provider=actual_provider,
        model=actual_model,
        document_type=detected_type,
        requested_document_type=requested_document_type,
        language=target_language,
        page_count=len(processed_pages),
        metadata=merged_meta,
        quality_summary=primary_quality,
        pages=page_metas,
        tests=all_tests,
        medicines=all_medicines,
        diagrams=all_diagrams,
        tables=all_tables,
        summary=combined_summary,
        warnings=list(dict.fromkeys(w for w in warnings if w)),
        requires_professional_verification=True,
        synthetic_demo_mode=settings.synthetic_demo_mode,
    )

    # Apply grounded translation if user picked a non-English language
    if target_language.lower() not in ("en", "english"):
        translated = await translate_analysis(
            result,
            target_language,
            provider,
            cloud_api_key=settings.cloud_vision_api_key,
        )
        result.summary = translated.translated_summary
        result.is_rtl = translated.is_rtl
        result.ui_labels = translated.ui_labels
        if translated.translated_complaints:
            result.metadata.chief_complaints = translated.translated_complaints
        if translated.translated_advised_tests:
            result.metadata.advised_tests = translated.translated_advised_tests
        if translated.translated_disclaimer:
            result.disclaimer = translated.translated_disclaimer
        for i, exp in enumerate(translated.test_explanations):
            if i < len(result.tests):
                result.tests[i].explanation = exp
        for i, exp in enumerate(translated.medicine_explanations):
            if i < len(result.medicines):
                result.medicines[i].explanation = exp
        for i, notes in enumerate(translated.translated_abbreviation_notes):
            if i < len(result.medicines) and notes:
                result.medicines[i].abbreviation_notes = notes
        for i, cat in enumerate(translated.translated_medicine_categories):
            if i < len(result.medicines) and cat:
                result.medicines[i].category = cat
        for i, instr in enumerate(translated.translated_medicine_instructions):
            if i < len(result.medicines) and instr:
                result.medicines[i].instructions = instr
        for i, desc in enumerate(translated.diagram_descriptions):
            if i < len(result.diagrams):
                result.diagrams[i].educational_description = desc

    save_analysis_record(user_id=user_id, filename=upload.filename, result=result)
    return result
