"""Google Cloud Vision API (DOCUMENT_TEXT_DETECTION) client and deterministic row parser."""

from __future__ import annotations

import base64
import re
from typing import Any

import httpx

from app.schemas.analysis import (
    AnalysisResultResponse,
    DocumentMetadata,
    RawExtractedMedicine,
    RawExtractedTable,
    RawExtractedTest,
    RawVLMExtraction,
    ReferenceRange,
)
from app.services.lexicon_service import find_lexicon_match
from app.services.medical_validator import parse_numeric_value

CLOUD_VISION_ENDPOINT = "https://vision.googleapis.com/v1/images:annotate"

_HEADER_NOISE_RE = re.compile(
    r"(?:\b(?:mbbs|md\s*\(|ms\s*\(|bds|bams|bhms|frcs|regd\.?\s*no|registration|consultant|specialist|physician|surgeon|clinic|hospital|medical\s*cent(?:er|re)|dispensary|timing|morn\.|eve\.|opd|mobile|phone|tel\.|email|synthetic test sample|synthetic rx sample|not real patient|educational demo|test name|diagnostics lab|dr\.\s*demo)\b|@)",
    re.IGNORECASE,
)
_CLINICAL_TEST_NAME_RE = re.compile(
    r"\b(?:hemoglobin|hb|wbc|rbc|platelet|glucose|sugar|pulse|tsh|creatinine|bilirubin|urea|uric acid|hba1c|cholesterol|triglyceride|ldl|hdl|sgot|sgpt|esr|mcv|hematocrit|vitamin|calcium|sodium|potassium)\b",
    re.IGNORECASE,
)
_BP_RE = re.compile(r"\b(?:BP|Blood\s*Pressure)\s*[-:=]?\s*(\d{2,3}\s*/\s*\d{2,3})\b", re.IGNORECASE)
_PULSE_RE = re.compile(r"\b(?:P|Pulse)\s*[-:=]\s*(\d{2,3})(?:\s*/\s*-|\s*bpm)?\b", re.IGNORECASE)

# Pattern: Test Name (text) + numeric value + optional unit + optional low - high range
_TEST_ROW_RE = re.compile(
    r"^(?P<name>[A-Za-z][A-Za-z\-\(\)/\s\.]{1,42}?)"
    r"[\s:]+(?P<val>[+-]?\d+(?:,\d{3})*(?:\.\d+)?)"
    r"(?:\s*(?P<unit>(?:/uL|/µL))|\s+(?P<unit2>(?:g/dL|mg/dL|cells/uL|cells/µL|U/L|IU/L|mEq/L|mmol/L|ng/mL|pg/mL|%|x10\^\d+/[a-zA-Z]+|fL|pg|sec)))?"
    r"(?:\s*\(?(?:Ref(?:erence)?[:\s]*)?(?P<low>\d+(?:\.\d+)?)\s*[-–to]+\s*(?P<high>\d+(?:\.\d+)?)\)?)?"
    r"\s*$",
    re.IGNORECASE,
)


def _normalize_ocr_row_spacing(text: str) -> str:
    """Fix Cloud Vision token spacing around unit slashes, parens, and punctuation."""
    text = re.sub(r"(?<=[A-Za-z])\s*/\s*(?=[A-Za-z])", "/", text)
    text = re.sub(r"\s+/\s+(?=[a-zA-Z])", " /", text)
    text = re.sub(r"\(\s+", "(", text)
    text = re.sub(r"\s+\)", ")", text)
    text = re.sub(r"\b(Tab|Cap|Syr|Inj)\s+\.", r"\1.", text, flags=re.IGNORECASE)
    text = re.sub(r"\s+[-–]\s*(\d)", r" - \1", text)
    return " ".join(text.split())

_MED_HINT_RE = re.compile(
    r"(?:\b(?:Tab\.?|Cap\.?|Syr\.?|Inj\.?|Drop|Drops|Gel|Cream|mg|mcg|ml|IU|twice daily|once daily|OD|BD|TDS|HS|tsf|bbf)\b|\bx\s*\d+\s*days?\b)",
    re.IGNORECASE,
)
_NUMBERED_LINE_RE = re.compile(r"^\d+[\.\)]\s*(.+)$")
_DOSAGE_RE = re.compile(r"\b(\d+(?:\.\d+)?\s*(?:mg|mcg|g|ml|IU|%))\b", re.IGNORECASE)
_FREQ_RE = re.compile(
    r"\b(\d+\s*(?:tab(?:let)?s?|cap(?:sule)?s?|tsf|tsp)?\s*(?:once|twice|thrice)\s*daily|\d+\s*x\s*\d+|\d+-\d+(?:-\d+)?|once daily|twice daily|thrice daily|OD|BD|TDS|QID|HS|SOS|bbf|b/f|af|ac|pc)\b",
    re.IGNORECASE,
)
_DUR_RE = re.compile(r"\b(?:x|for)?\s*(\d+\s*(?:days?|weeks?|months?))\b", re.IGNORECASE)


async def call_cloud_vision_ocr(
    image_bytes: bytes,
    api_key: str,
    timeout: float = 30.0,
) -> dict[str, Any]:
    """Call Google Cloud Vision API DOCUMENT_TEXT_DETECTION cleanly over HTTPS."""
    payload = {
        "requests": [
            {
                "image": {"content": base64.b64encode(image_bytes).decode("ascii")},
                "features": [{"type": "DOCUMENT_TEXT_DETECTION"}],
                "imageContext": {"languageHints": ["en"]},
            }
        ]
    }
    headers = {
        "X-Goog-Api-Key": api_key,
        "Content-Type": "application/json",
    }
    async with httpx.AsyncClient(timeout=timeout) as client:
        resp = await client.post(CLOUD_VISION_ENDPOINT, headers=headers, json=payload)

    resp.raise_for_status()
    body = resp.json()
    first = (body.get("responses") or [{}])[0]
    if "error" in first:
        err = first["error"]
        raise RuntimeError(f"Cloud Vision API error {err.get('code')}: {err.get('message')}")
    return first


def _bbox_from_vertices(vertices: list[dict], width: int, height: int) -> list[int] | None:
    """Convert pixel boundingPoly vertices into normalized 0..1000 [ymin, xmin, ymax, xmax]."""
    if not vertices or width <= 0 or height <= 0:
        return None
    xs = [int(v.get("x", 0)) for v in vertices]
    ys = [int(v.get("y", 0)) for v in vertices]
    ymin = max(0, min(1000, round(min(ys) * 1000 / height)))
    xmin = max(0, min(1000, round(min(xs) * 1000 / width)))
    ymax = max(0, min(1000, round(max(ys) * 1000 / height)))
    xmax = max(0, min(1000, round(max(xs) * 1000 / width)))
    return [ymin, xmin, ymax, xmax]


def _word_text(word: dict[str, Any]) -> str:
    symbols = word.get("symbols") or []
    return "".join(s.get("text", "") for s in symbols).strip()


def _group_words_into_rows(full_annotation: dict[str, Any]) -> list[tuple[str, list[int] | None]]:
    """Reconstruct visual horizontal table/prescription rows from Cloud Vision word boxes."""
    pages = full_annotation.get("pages") or []
    if not pages:
        raw_text = (full_annotation.get("text") or "").strip()
        return [(ln.strip(), None) for ln in raw_text.splitlines() if ln.strip()]

    page = pages[0]
    width = int(page.get("width") or 1000)
    height = int(page.get("height") or 1000)

    words_meta: list[tuple[float, float, str, list[int]]] = []
    for block in page.get("blocks") or []:
        for para in block.get("paragraphs") or []:
            for word in para.get("words") or []:
                text = _word_text(word)
                if not text:
                    continue
                bbox = _bbox_from_vertices(
                    (word.get("boundingBox") or {}).get("vertices") or [],
                    width=width,
                    height=height,
                )
                if not bbox:
                    continue
                y_center = (bbox[0] + bbox[2]) / 2.0
                words_meta.append((y_center, float(bbox[1]), text, bbox))

    if not words_meta:
        raw_text = (full_annotation.get("text") or "").strip()
        return [(ln.strip(), None) for ln in raw_text.splitlines() if ln.strip()]

    words_meta.sort(key=lambda item: (item[0], item[1]))
    rows: list[list[tuple[float, float, str, list[int]]]] = []
    y_tolerance = 22.0  # ~2.2% of normalized page height

    for word_item in words_meta:
        if not rows or abs(word_item[0] - rows[-1][0][0]) > y_tolerance:
            rows.append([word_item])
        else:
            rows[-1].append(word_item)

    reconstructed: list[tuple[str, list[int] | None]] = []
    for row_words in rows:
        row_words.sort(key=lambda item: item[1])
        line_text = " ".join(w[2] for w in row_words).strip()
        ymin = min(w[3][0] for w in row_words)
        xmin = min(w[3][1] for w in row_words)
        ymax = max(w[3][2] for w in row_words)
        xmax = max(w[3][3] for w in row_words)
        reconstructed.append((line_text, [ymin, xmin, ymax, xmax]))
    return reconstructed


def parse_cloud_vision_to_extraction(
    vision_response: dict[str, Any],
    page_number: int = 1,
) -> RawVLMExtraction:
    """Parse Google Cloud Vision DOCUMENT_TEXT_DETECTION output into RawVLMExtraction."""
    full_ann = vision_response.get("fullTextAnnotation") or {}
    rows = _group_words_into_rows(full_ann)

    tests: list[RawExtractedTest] = []
    medicines: list[RawExtractedMedicine] = []
    table_rows: list[list[str]] = []
    meta = DocumentMetadata()

    for raw_line, bbox in rows:
        # Strip non-ASCII OCR artifacts and fix punctuation spacing
        ascii_clean = re.sub(r"[^\x20-\x7E]+", " ", raw_line)
        line_text = _normalize_ocr_row_spacing(ascii_clean)
        if not line_text:
            continue
        table_rows.append([line_text])
        lowered = line_text.lower()

        if not meta.clinic_name and re.search(r"\b(?:clinic|hospital|medical\s*cent(?:er|re))\b", lowered):
            meta.clinic_name = line_text[:80]
        if not meta.doctor_name:
            doc_m = re.search(r"\b(Dr\.?\s+[A-Za-z\.]+(?:\s+[A-Za-z\.]+){0,3})", line_text)
            if doc_m:
                meta.doctor_name = doc_m.group(1).strip(" ,.")
        if not meta.patient_name:
            pat_m = re.search(r"\b(?:Patient\s*)?Name\s*[:\-]\s*([A-Za-z\s\.]{2,40}?)(?:\s+(?:Age|Sex|Date)|$)", line_text, re.IGNORECASE)
            if pat_m:
                meta.patient_name = pat_m.group(1).strip(" .:")
        if not meta.document_date:
            dt_m = re.search(r"\bDate\s*[:\-]\s*([0-9A-Za-z/\-\.]{4,18})", line_text, re.IGNORECASE)
            if dt_m:
                meta.document_date = dt_m.group(1).strip()

        if re.match(r"^rx\s*:?$", line_text, re.IGNORECASE):
            continue
        if _HEADER_NOISE_RE.search(line_text) and not re.search(r"\d+\s*(?:g/dl|mg/dl|/ul|cells/ul)", lowered):
            continue

        # Vital signs (Blood Pressure / Pulse)
        bp_m = _BP_RE.search(line_text)
        if bp_m:
            tests.append(
                RawExtractedTest(
                    name="Blood Pressure",
                    value=bp_m.group(1).replace(" ", ""),
                    unit="mmHg",
                    reference_range=None,
                    source_text=line_text,
                    readability="partial",
                    page_number=page_number,
                    bbox=bbox,
                )
            )
            continue

        pulse_m = _PULSE_RE.search(line_text)
        if pulse_m:
            tests.append(
                RawExtractedTest(
                    name="Pulse",
                    value=parse_numeric_value(pulse_m.group(1)),
                    unit="bpm",
                    reference_range=None,
                    source_text=line_text,
                    readability="partial",
                    page_number=page_number,
                    bbox=bbox,
                )
            )
            continue

        # Numbered medicine row OR medicine hint row (avoiding clinic/lab unit rows)
        num_m = _NUMBERED_LINE_RE.match(line_text)
        lex_cand = find_lexicon_match(num_m.group(1) if num_m else line_text)
        is_med_row = (
            _MED_HINT_RE.search(line_text) or (num_m is not None and lex_cand is not None)
        ) and not re.search(r"\b(?:g/dL|cells/uL|/uL|U/L|IU/L|mg/dL)\b", line_text, re.IGNORECASE)

        if is_med_row:
            dosage_m = _DOSAGE_RE.search(line_text)
            freq_m = _FREQ_RE.search(line_text)
            dur_m = _DUR_RE.search(line_text)
            clean_med = re.sub(r"^\d+[\.\)]\s*", "", line_text)
            med_name = clean_med.split(" - ")[0].split("[")[0].strip()
            if dosage_m and dosage_m.group(0) in med_name:
                med_name = med_name[: med_name.find(dosage_m.group(0))].strip(" -:,.")
            # Skip short stray sub-lines that are ONLY dosing directions (e.g. "1 cap. bbf") if already captured
            if re.match(r"^\d+\s*(?:cap|tab|tsf|t\b)", med_name, re.IGNORECASE) and not lex_cand:
                if medicines and not medicines[-1].frequency:
                    medicines[-1].frequency = freq_m.group(1) if freq_m else line_text
                    medicines[-1].source_text = f"{medicines[-1].source_text} | {line_text}"
                continue
            medicines.append(
                RawExtractedMedicine(
                    name=med_name or clean_med[:40],
                    dosage=dosage_m.group(1) if dosage_m else None,
                    frequency=freq_m.group(1) if freq_m else None,
                    duration=dur_m.group(1) if dur_m else None,
                    instructions="Verify dosage and frequency with original prescription.",
                    source_text=line_text,
                    readability="partial",
                    page_number=page_number,
                    bbox=bbox,
                )
            )
            continue

        test_m = _TEST_ROW_RE.match(line_text)
        if test_m:
            name = test_m.group("name").strip(" :-.")
            unit = test_m.group("unit") or test_m.group("unit2")
            if name.lower() in {"date", "page", "patient", "sample", "age", "name", "sex"}:
                continue
            if not unit and not _CLINICAL_TEST_NAME_RE.search(name):
                continue
            val = parse_numeric_value(test_m.group("val"))
            low_s = test_m.group("low")
            high_s = test_m.group("high")
            ref = None
            if low_s and high_s:
                ref = ReferenceRange(
                    lower=parse_numeric_value(low_s),
                    upper=parse_numeric_value(high_s),
                    raw=f"{low_s} - {high_s}",
                )
            tests.append(
                RawExtractedTest(
                    name=name,
                    value=val if val is not None else test_m.group("val"),
                    unit=unit,
                    reference_range=ref,
                    source_text=line_text,
                    readability="clear" if unit else "partial",
                    page_number=page_number,
                    bbox=bbox,
                )
            )

    if tests and medicines:
        doc_type = "mixed"
    elif medicines:
        doc_type = "prescription"
    elif tests:
        doc_type = "medical_report"
    else:
        doc_type = "unknown"

    summary = (
        f"Extracted via Google Cloud Vision API (DOCUMENT_TEXT_DETECTION): "
        f"{len(tests)} lab value(s) and {len(medicines)} medication row(s) detected across "
        f"{len(rows)} text line(s). Note: Cloud Vision provides OCR text and coordinates without "
        f"clinical AI interpretation—switch to Gemini or Ollama in Settings for conversational summaries."
    )

    warnings: list[str] = [
        "Processed with Google Cloud Vision OCR fallback (text & bounding-box extraction; no VLM double-pass reasoning)."
    ]

    tables = (
        [
            RawExtractedTable(
                title=f"Cloud Vision OCR Lines (Page {page_number})",
                headers=["Detected Text Line"],
                rows=table_rows[:30],
                page_number=page_number,
            )
        ]
        if table_rows
        else []
    )

    return RawVLMExtraction(
        document_type=doc_type,
        language_detected="English",
        metadata=meta,
        tests=tests,
        medicines=medicines,
        diagrams=[],
        tables=tables,
        summary=summary,
        warnings=warnings,
    )


def build_ocr_grounded_chat_answer(
    analysis: AnalysisResultResponse,
    question: str,
) -> tuple[str, list[str]]:
    """Deterministic keyword-grounded Q&A helper when Cloud Vision OCR mode is active."""
    q_words = {
        w.strip("?.,!:;\"'").lower()
        for w in question.split()
        if len(w.strip("?.,!:;\"'")) >= 3
    }
    matches: list[str] = []
    grounded: list[str] = []

    for test in analysis.tests:
        hay = f"{test.name} {test.value} {test.unit or ''} {test.source_text or ''}".lower()
        if q_words & set(hay.split()) or any(w in hay for w in q_words):
            matches.append(
                f"{test.name}: {test.value} {test.unit or ''} ({test.range_status.replace('_', ' ')})".strip()
            )
            grounded.append(test.name)

    for med in analysis.medicines:
        hay = f"{med.name or ''} {med.dosage or ''} {med.frequency or ''} {med.source_text or ''}".lower()
        if q_words & set(hay.split()) or any(w in hay for w in q_words):
            matches.append(
                f"{med.name or 'Medication'} — Dosage: {med.dosage or 'Not confirmed'}, Frequency: {med.frequency or 'Not confirmed'}"
            )
            grounded.append(med.name or "medicine")

    if not matches:
        if analysis.tests:
            matches = [f"{t.name}: {t.value} {t.unit or ''}".strip() for t in analysis.tests[:5]]
            grounded = [t.name for t in analysis.tests[:5]]
        elif analysis.medicines:
            matches = [
                f"{m.name or 'Unconfirmed'}: {m.dosage or 'Not confirmed'}"
                for m in analysis.medicines[:5]
            ]
            grounded = [m.name or "medicine" for m in analysis.medicines[:5]]
        else:
            return (
                f"Cloud Vision OCR summary: {analysis.summary}",
                ["summary"],
            )

    answer = (
        "Grounded Cloud Vision OCR fields matching your question: "
        + "; ".join(matches)
        + ". (For conversational AI explanations or translation, switch Vision Engine to Google Gemini in Settings.)"
    )
    return answer, grounded
