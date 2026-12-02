"""Unit tests for Cloud Vision OCR row parser and Gemini -> Cloud Vision auto-fallback."""

import asyncio
from unittest.mock import AsyncMock, patch

from app.core.config import Settings
from app.schemas.analysis import RawVLMExtraction
from app.services.cloud_vision_service import (
    build_ocr_grounded_chat_answer,
    parse_cloud_vision_to_extraction,
)
from app.services.vision_adapter import (
    AutoHybridVisionProvider,
    ProviderExecutionError,
    get_vision_provider,
)


def _word(text: str, x1: int, y1: int, x2: int, y2: int) -> dict:
    return {
        "symbols": [{"text": ch} for ch in text],
        "boundingBox": {
            "vertices": [
                {"x": x1, "y": y1},
                {"x": x2, "y": y1},
                {"x": x2, "y": y2},
                {"x": x1, "y": y2},
            ]
        },
    }


def test_cloud_vision_parser_reconstructs_rows_tests_and_bboxes() -> None:
    sample_response = {
        "fullTextAnnotation": {
            "pages": [
                {
                    "width": 1000,
                    "height": 1000,
                    "blocks": [
                        {
                            "paragraphs": [
                                {
                                    "words": [
                                        _word("Hemoglobin", 50, 200, 180, 230),
                                        _word("9.8", 300, 202, 350, 230),
                                        _word("g", 400, 201, 415, 230),
                                        _word("/", 416, 201, 425, 230),
                                        _word("dL", 426, 201, 460, 230),
                                        _word("12.0-16.0", 560, 200, 680, 230),
                                        _word("WBC", 50, 280, 110, 310),
                                        _word("Count", 115, 280, 180, 310),
                                        _word("7200", 300, 280, 360, 310),
                                        _word("cells", 400, 280, 445, 310),
                                        _word("/", 446, 280, 455, 310),
                                        _word("uL", 456, 280, 480, 310),
                                        _word("4000-11000", 560, 280, 680, 310),
                                        _word("Platelets", 50, 330, 150, 360),
                                        _word("240000", 300, 330, 370, 360),
                                        _word("/", 400, 330, 410, 360),
                                        _word("uL", 412, 330, 440, 360),
                                        _word("150000-450000", 560, 330, 700, 360),
                                        _word("Rx", 50, 375, 80, 390),
                                        _word(":", 82, 375, 90, 390),
                                        _word("Tab.", 50, 400, 110, 430),
                                        _word("Paracetamol", 120, 401, 260, 430),
                                        _word("500mg", 270, 402, 350, 430),
                                        _word("twice", 400, 401, 470, 430),
                                        _word("daily", 480, 401, 550, 430),
                                    ]
                                }
                            ]
                        }
                    ],
                }
            ]
        }
    }

    parsed = parse_cloud_vision_to_extraction(sample_response, page_number=1)
    assert parsed.document_type == "mixed"
    assert len(parsed.tests) == 3
    assert parsed.tests[0].name == "Hemoglobin"
    assert parsed.tests[0].value == 9.8
    assert parsed.tests[0].unit == "g/dL"
    assert parsed.tests[0].reference_range is not None
    assert parsed.tests[0].reference_range.lower == 12.0
    assert parsed.tests[0].reference_range.upper == 16.0
    assert parsed.tests[0].bbox == [200, 50, 230, 680]
    assert parsed.tests[1].name == "WBC Count"
    assert parsed.tests[1].value == 7200.0
    assert parsed.tests[1].unit == "cells/uL"
    assert parsed.tests[2].name == "Platelets"
    assert parsed.tests[2].value == 240000.0
    assert parsed.tests[2].unit == "/uL"

    assert len(parsed.medicines) == 1
    assert "Paracetamol" in (parsed.medicines[0].name or "")
    assert parsed.medicines[0].dosage == "500mg"
    assert parsed.medicines[0].bbox == [400, 50, 430, 550]


def test_auto_hybrid_provider_falls_back_to_cloud_vision_on_gemini_failure() -> None:
    settings = Settings(
        vision_provider="auto",
        gemini_api_key="fake-gemini",
        cloud_vision_api_key="fake-cloud-vision",
    )
    hybrid = get_vision_provider(settings)
    assert isinstance(hybrid, AutoHybridVisionProvider)

    fallback_extraction = RawVLMExtraction(
        document_type="medical_report",
        summary="Cloud Vision OCR fallback succeeded.",
    )

    with (
        patch.object(
            hybrid._gemini,
            "analyze_image",
            new=AsyncMock(side_effect=ProviderExecutionError("429 quota exceeded")),
        ),
        patch.object(
            hybrid._cloud_vision,
            "analyze_image",
            new=AsyncMock(return_value=fallback_extraction),
        ) as cv_mock,
    ):
        result = asyncio.run(
            hybrid.analyze_image(b"png", "image/png", "prompt", RawVLMExtraction)
        )

    assert cv_mock.await_count == 1
    assert hybrid.last_used_provider == "cloud_vision"
    assert hybrid.last_used_model == "google-cloud-vision-ocr"
    assert result.summary == "Cloud Vision OCR fallback succeeded."


def test_provider_factory_respects_explicit_settings_override() -> None:
    settings = Settings(
        vision_provider="auto",
        gemini_api_key="fake-g",
        cloud_vision_api_key="fake-cv",
    )
    assert get_vision_provider(settings, override="gemini").provider_name == "gemini"
    assert get_vision_provider(settings, override="cloud_vision").provider_name == "cloud_vision"
    assert get_vision_provider(settings, override="ollama").provider_name == "ollama"
    assert get_vision_provider(settings, override="auto").provider_name == "auto"


def test_ocr_grounded_chat_returns_matching_fields() -> None:
    from app.schemas.analysis import AnalysisResultResponse, ReferenceRange, ValidatedTestItem
    from app.schemas.document import QualityMetrics

    analysis = AnalysisResultResponse(
        analysis_id="anl_test",
        provider="cloud_vision",
        model="google-cloud-vision-ocr",
        document_type="medical_report",
        requested_document_type="Medical Report",
        language="en",
        page_count=1,
        quality_summary=QualityMetrics(
            status="clear",
            blur_score=500.0,
            brightness=210.0,
            width=900,
            height=680,
        ),
        tests=[
            ValidatedTestItem(
                name="Hemoglobin",
                value=9.8,
                unit="g/dL",
                reference_range=ReferenceRange(lower=12.0, upper=16.0, raw="12-16"),
                range_status="below_report_range",
            )
        ],
        summary="Sample OCR summary.",
    )
    ans, fields = build_ocr_grounded_chat_answer(analysis, "What is my Hemoglobin level?")
    assert "Hemoglobin" in fields
    assert "9.8 g/dL" in ans


def test_handwriting_stem_lexicon_and_abbreviation_enrichment() -> None:
    from app.schemas.analysis import RawExtractedMedicine
    from app.schemas.document import QualityMetrics
    from app.services.confidence_service import compute_field_reliability
    from app.services.handwriting_service import reconcile_medicine_passes

    q = QualityMetrics(status="clear", blur_score=200.0, brightness=200.0, width=960, height=1280)
    p1 = RawExtractedMedicine(
        name="AUGMENTN 625",
        dosage="1 tab",
        frequency="BD",
        instructions="after food",
        readability="partial",
        source_text="Tab. AUGMENTN 625 BD after food",
    )
    p2 = RawExtractedMedicine(
        name="Tab. Augmentin 625",
        dosage="1 tab",
        readability="clear",
    )
    res = reconcile_medicine_passes(
        p1,
        p2,
        lambda readability, agreement, has_source: compute_field_reliability(
            q, readability, agreement, has_source
        ),
    )
    assert res.agreement == "matched"
    assert res.name == "Tab. Augmentin 625"
    assert res.lexicon_match is True
    assert "Amoxicillin" in (res.generic_composition or "")
    assert any("BD:" in note for note in res.abbreviation_notes)


def test_cloud_vision_skips_doctor_header_degrees_and_non_clinical_rows() -> None:
    header_response = {
        "fullTextAnnotation": {
            "pages": [
                {
                    "width": 960,
                    "height": 1280,
                    "blocks": [
                        {
                            "paragraphs": [
                                {
                                    "words": [
                                        _word("MBBS", 50, 100, 120, 120),
                                        _word("Consultant", 130, 100, 260, 120),
                                        _word("(BD)", 270, 100, 320, 120),
                                        _word("BP", 80, 400, 110, 420),
                                        _word("110/80", 120, 400, 200, 420),
                                        _word("I", 80, 500, 90, 520),
                                        _word("time", 95, 500, 140, 520),
                                        _word("x", 145, 500, 160, 520),
                                        _word("RAFT", 165, 500, 220, 520),
                                        _word("0", 230, 500, 250, 520),
                                    ]
                                }
                            ]
                        }
                    ],
                }
            ]
        }
    }
    parsed = parse_cloud_vision_to_extraction(header_response, page_number=1)
    assert len(parsed.medicines) == 0
    assert len(parsed.tests) == 1
    assert parsed.tests[0].name == "Blood Pressure"
    assert parsed.tests[0].value == "110/80"


def test_diagram_svg_sanitizer_blocks_xss_and_generates_fallback() -> None:
    from app.schemas.analysis import RawExtractedDiagram
    from app.services.diagram_service import sanitize_svg_schematic, validate_diagram_item

    malicious_svg = (
        '<svg viewBox="0 0 420 260" onload="alert(1)">'
        '<script>alert("xss")</script>'
        '<rect x="10" y="10" width="100" height="50" onclick="evil()" fill="#FFF8F2" />'
        '<text x="20" y="30" fill="#2F2420">Knee Joint</text>'
        "</svg>"
    )
    cleaned = sanitize_svg_schematic(malicious_svg)
    assert cleaned is not None
    assert "<script" not in cleaned
    assert "onload" not in cleaned
    assert "onclick" not in cleaned
    assert "Knee Joint" in cleaned

    # When AI omits redrawn_svg, deterministic fallback builder renders crisp vector boxes
    raw_diag = RawExtractedDiagram(
        diagram_type="anatomical_sketch",
        title="Knee Joint Schematic",
        labels=["Femur", "Meniscus", "Tibia"],
        relationships=["Meniscus sits between Femur and Tibia"],
    )
    validated = validate_diagram_item(raw_diag)
    assert validated.redrawn_svg is not None
    assert "<svg" in validated.redrawn_svg
    assert "Meniscus" in validated.redrawn_svg


def test_rxnorm_lookup_returns_reference_for_unseen_drug() -> None:
    from app.services.lexicon_service import _RXNORM_CACHE, lookup_rxnorm_reference

    _RXNORM_CACHE.clear()
    fake_json = {"approximateGroup": {"candidate": [{"score": "50", "name": "Lisinopril Oral Tablet"}]}}
    fake_resp = AsyncMock()
    fake_resp.status_code = 200
    fake_resp.json = lambda: fake_json

    with patch("app.services.lexicon_service.httpx.AsyncClient.get", new=AsyncMock(return_value=fake_resp)):
        ref = asyncio.run(lookup_rxnorm_reference("Tab. Lisinopril"))

    assert ref == "NIH RxNorm Reference: Lisinopril Oral Tablet"


def test_lexicon_never_swaps_drug_variants_or_strength_suffixes() -> None:
    from app.services.lexicon_service import find_lexicon_match

    # Standalone "Telma" must NEVER become "Telma AM" (which contains Amlodipine!)
    match_telma = find_lexicon_match("Tab. Telma")
    if match_telma is not None:
        assert "AM" not in match_telma.canonical_name.upper()

    # "-SP" must NEVER become "-P"
    match_sp = find_lexicon_match("Tab. Zerodol-SP")
    assert match_sp is not None
    assert match_sp.canonical_name == "Zerodol-SP"

    match_p = find_lexicon_match("Tab. Zerodol-P")
    assert match_p is not None
    assert match_p.canonical_name == "Zerodol-P"
