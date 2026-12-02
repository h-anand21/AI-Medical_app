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
