"""Integration tests for full-field grounded translation and language localization propagation."""

from typing import TypeVar

from fastapi.testclient import TestClient
from pydantic import BaseModel

from app.api.routes_analyze import resolve_vision_provider
from app.core.security import AuthenticatedUser, get_current_user
from app.main import app
from app.schemas.analysis import (
    DocumentMetadata,
    RawExtractedDiagram,
    RawExtractedMedicine,
    RawExtractedTest,
    RawVLMExtraction,
    ReferenceRange,
    RereadPrescriptionPass,
)
from app.services.vision_adapter import BaseVisionProvider
from tests.conftest import make_synthetic_report_png

SchemaT = TypeVar("SchemaT", bound=BaseModel)


class BengaliMockProvider(BaseVisionProvider):
    """Mock provider returning deterministic Bengali translations across all clinical metadata fields."""

    provider_name = "gemini"
    model_name = "mock-gemini-bn"

    def is_configured(self) -> bool:
        return True

    async def analyze_image(
        self,
        image_bytes: bytes,
        mime_type: str,
        prompt: str,
        schema: type[SchemaT],
    ) -> SchemaT:
        if schema is RereadPrescriptionPass:
            return schema.model_validate(
                {
                    "medicines": [
                        RawExtractedMedicine(
                            name="Cap. Veloz-D",
                            dosage="1 cap",
                            frequency="BBF",
                            duration="14 days",
                            instructions="after lunch / dinner",
                            readability="clear",
                            source_text="Cap. Veloz-D BBF x 14d",
                        ).model_dump()
                    ],
                    "notes": [],
                }
            )
        return schema.model_validate(
            RawVLMExtraction(
                document_type="prescription",
                language_detected="English",
                metadata=DocumentMetadata(
                    doctor_name="Dr. G. C. Mondal",
                    clinic_name="DR. G. C. MONDAL CLINIC",
                    patient_name="Himangshu Anand",
                    patient_age_sex="20 + / M",
                    document_date="07/02/26",
                    chief_complaints=["Abd. pain", "Dyspepsia"],
                    advised_tests=["CBC"],
                ),
                tests=[
                    RawExtractedTest(
                        name="BP",
                        value="110/80",
                        unit="mmHg",
                        reference_range=ReferenceRange(),
                        source_text="BP 110/80 mmHg",
                        readability="clear",
                    )
                ],
                medicines=[
                    RawExtractedMedicine(
                        name="Cap. Veloz-D",
                        dosage="1 cap",
                        frequency="BBF",
                        duration="14 days",
                        instructions="after lunch / dinner",
                        readability="clear",
                        source_text="Cap. Veloz-D BBF x 14d",
                    )
                ],
                diagrams=[
                    RawExtractedDiagram(
                        diagram_type="anatomical_sketch",
                        title="Appendix",
                        labels=["Appendix"],
                        educational_description="Hand-drawn anatomical sketch indicating appendix area.",
                    )
                ],
                summary="Prescription issued for Abd. pain and Dyspepsia.",
            ).model_dump()
        )

    async def generate_structured_text(
        self,
        prompt: str,
        schema: type[SchemaT],
    ) -> SchemaT:
        return schema.model_validate(
            {
                "translated_summary": "পেটে ব্যথা (Abd. pain) এবং বদহজমের (Dyspepsia) জন্য প্রেসক্রিপশন।",
                "test_explanations": ["রক্তচাপ BP 110/80 mmHg নথিভুক্ত হয়েছে।"],
                "medicine_explanations": ["Cap. Veloz-D (Rabeprazole + Domperidone) ডাক্তারের পরামর্শে নিন।"],
                "diagram_descriptions": ["অ্যাপেন্ডিক্স এলাকা নির্দেশকারী স্কেচ।"],
                "translated_complaints": ["পেটে ব্যথা (Abd. pain)", "বদহজম (Dyspepsia)"],
                "translated_advised_tests": ["CBC (সম্পূর্ণ রক্ত পরীক্ষা)"],
                "translated_abbreviation_notes": [
                    ["BBF: নাস্তার আগে (ডাক্তারের পরামর্শ যাচাই করুন)"]
                ],
                "translated_medicine_categories": ["গ্যাস্ট্রিক ও অ্যাসিড রিফ্লাক্স"],
                "translated_medicine_instructions": ["দুপুর ও রাতের খাবারের পর"],
                "translated_disclaimer": "শুধুমাত্র তথ্যের জন্য; রোগ নির্ণয় বা ওষুধের মাত্রা পরিবর্তন করে না।",
            }
        )


def test_non_english_pipeline_translates_complaints_notes_and_disclaimer():
    provider = BengaliMockProvider()
    app.dependency_overrides[resolve_vision_provider] = lambda: provider
    app.dependency_overrides[get_current_user] = lambda: AuthenticatedUser(
        user_id="test-bn-user",
        email="bn@example.com",
        is_guest=False,
    )
    try:
        client = TestClient(app)
        png_bytes = make_synthetic_report_png(blurry=False)

        analyze_resp = client.post(
            "/api/analyze/auto",
            files={"file": ("rx.png", png_bytes, "image/png")},
            data={"document_type": "Prescription", "language": "bn"},
        )
        assert analyze_resp.status_code == 200
        body = analyze_resp.json()

        assert body["summary"].startswith("পেটে ব্যথা")
        assert body["metadata"]["chief_complaints"] == [
            "পেটে ব্যথা (Abd. pain)",
            "বদহজম (Dyspepsia)",
        ]
        assert body["metadata"]["advised_tests"] == ["CBC (সম্পূর্ণ রক্ত পরীক্ষা)"]
        assert "BBF:" in body["medicines"][0]["abbreviation_notes"][0]
        assert "নাস্তার আগে" in body["medicines"][0]["abbreviation_notes"][0]
        assert body["medicines"][0]["category"] == "গ্যাস্ট্রিক ও অ্যাসিড রিফ্লাক্স"
        assert body["medicines"][0]["instructions"] == "দুপুর ও রাতের খাবারের পর"
        assert "শুধুমাত্র তথ্যমূলক" in body["disclaimer"]
        assert "110/80" in body["tests"][0]["explanation"]
        assert "Cap. Veloz-D" in body["medicines"][0].get("explanation", "")

        tr_resp = client.post(
            "/api/translate",
            json={"analysis": body, "target_language": "Bengali"},
        )
        assert tr_resp.status_code == 200
        tr_body = tr_resp.json()
        assert tr_body["target_language"] == "Bengali"
        assert tr_body["target_language_code"] == "bn"
        assert tr_body["translated_complaints"] == [
            "পেটে ব্যথা (Abd. pain)",
            "বদহজম (Dyspepsia)",
        ]
        assert tr_body["translated_medicine_categories"] == ["গ্যাস্ট্রিক ও অ্যাসিড রিফ্লাক্স"]
        assert "শুধুমাত্র তথ্যমূলক" in tr_body["translated_disclaimer"]
    finally:
        app.dependency_overrides.clear()


def test_every_frontend_language_registered_and_dynamic_ui_route_caches():
    import pathlib
    import re
    from app.schemas.localization import TranslatedUiLabels
    from app.services.ui_localization import LANGUAGE_LABELS

    lang_js = pathlib.Path(__file__).resolve().parents[2] / "ai-medical" / "src" / "languages.js"
    frontend_codes = re.findall(r'code:\s*"([^"]+)"', lang_js.read_text(encoding="utf-8"))
    assert len(frontend_codes) >= 50
    missing = [code for code in frontend_codes if code not in LANGUAGE_LABELS]
    assert missing == []

    class TamilUiMockProvider(BaseVisionProvider):
        provider_name = "gemini"
        model_name = "mock-gemini-ta"

        def is_configured(self) -> bool:
            return True

        async def analyze_image(self, image_bytes, mime_type, prompt, schema):
            raise NotImplementedError

        async def generate_structured_text(self, prompt: str, schema: type[SchemaT]) -> SchemaT:
            if schema is TranslatedUiLabels:
                return schema.model_validate(
                    {
                        "analysis_complete": "பகுப்பாய்வு முடிந்தது",
                        "visit_overview_title": "மருந்து சீட்டு மற்றும் வருகை சுருக்கம்",
                        "how_much_dose": "எவ்வளவு (அளவு)",
                        "when_to_take": "எப்போது எடுக்க வேண்டும்",
                        "how_many_days": "எத்தனை நாட்கள்",
                        "full_report_and_chat": "முழு அறிக்கை & அரட்டை",
                        "detected_type": "ஆவண வகை",
                        "language_tile": "மொழி",
                        "pages_tile": "பக்கங்கள்",
                        "clarity_score": "தெளிவு மதிப்பெண்",
                        "verified_disclaimer": "தகவல் உதவிக்கு மட்டுமே.",
                    }
                )
            return schema.model_validate({"translated_summary": "ok"})

    app.dependency_overrides[resolve_vision_provider] = lambda: TamilUiMockProvider()
    app.dependency_overrides[get_current_user] = lambda: AuthenticatedUser(
        user_id="test-ta-user",
        email="ta@example.com",
        is_guest=False,
    )
    try:
        client = TestClient(app)
        first = client.post("/api/translate/ui", json={"target_language": "ta"})
        assert first.status_code == 200
        body1 = first.json()
        assert body1["target_language"] == "Tamil"
        assert body1["target_language_code"] == "ta"
        assert body1["cached"] is False
        assert body1["labels"]["how_much_dose"] == "எவ்வளவு (அளவு)"
        # Missing keys fall back smoothly to English instead of returning blank
        assert body1["labels"]["patient_name"] == "Patient Name"

        second = client.post("/api/translate/ui", json={"target_language": "Tamil"})
        assert second.status_code == 200
        assert second.json()["cached"] is True
        assert second.json()["labels"]["how_much_dose"] == "எவ்வளவு (அளவு)"
    finally:
        app.dependency_overrides.clear()


def test_auto_provider_still_translates_via_llm_after_cloud_vision_ocr_fallback():
    import asyncio
    from app.services.translation_service import translate_analysis
    from app.schemas.analysis import AnalysisResultResponse, QualityMetrics

    class AutoAfterCloudOcrMock(BaseVisionProvider):
        provider_name = "auto"
        model_name = "google-cloud-vision-ocr"
        last_used_provider = "cloud_vision"

        def is_configured(self) -> bool:
            return True

        async def analyze_image(self, image_bytes, mime_type, prompt, schema):
            raise NotImplementedError

        async def generate_structured_text(self, prompt: str, schema: type[SchemaT]) -> SchemaT:
            return schema.model_validate(
                {
                    "translated_summary": "Cloud Vision OCR से निकाला गया सारांश हिंदी में।",
                    "test_explanations": [],
                    "medicine_explanations": [],
                    "diagram_descriptions": [],
                }
            )

    sample = AnalysisResultResponse(
        analysis_id="auto-ocr-1",
        provider="cloud_vision",
        model="google-cloud-vision-ocr",
        document_type="prescription",
        requested_document_type="Prescription",
        language="hi",
        page_count=1,
        quality_summary=QualityMetrics(
            status="clear",
            blur_score=99.0,
            quality_score=0.95,
            brightness=140.0,
            width=800,
            height=600,
        ),
        summary="Prescription parsed by Cloud Vision OCR.",
    )
    res = asyncio.run(translate_analysis(sample, "hi", AutoAfterCloudOcrMock()))
    assert res.target_language == "Hindi"
    assert res.translated_summary.startswith("Cloud Vision OCR से")
