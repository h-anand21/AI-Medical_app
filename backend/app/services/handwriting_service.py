"""Handwriting verification service with independent two-pass agreement checks."""

import re

from app.schemas.analysis import RawExtractedMedicine, ValidatedMedicineItem
from app.schemas.common import ReliabilityLevel


def _normalize_token(text: str | None) -> str:
    if not text:
        return ""
    return re.sub(r"[^a-z0-9]+", "", text.lower())


def _format_reading_summary(med: RawExtractedMedicine) -> str | None:
    parts = [p for p in [med.name, med.dosage, med.frequency, med.duration] if p]
    return " ".join(parts) if parts else med.source_text


def reconcile_medicine_passes(
    pass1: RawExtractedMedicine,
    pass2: RawExtractedMedicine | None,
    reliability_fn,
) -> ValidatedMedicineItem:
    """
    Compare primary and independent second-pass readings.
    If unreadable or passes disagree on critical medicine/dosage, return null
    for unconfirmed values and require professional verification.
    """
    p1_str = _format_reading_summary(pass1)
    p2_str = _format_reading_summary(pass2) if pass2 else None

    if pass1.readability == "unreadable" or not pass1.name:
        return ValidatedMedicineItem(
            name=None,
            dosage=None,
            frequency=pass1.frequency,
            duration=pass1.duration,
            instructions=pass1.instructions,
            pass1_reading=p1_str,
            pass2_reading=p2_str,
            agreement="unreadable",
            readability="unreadable",
            reliability="unreadable_flagged",
            requires_professional_verification=True,
            source_text=pass1.source_text,
            page_number=max(1, pass1.page_number),
            bbox=pass1.bbox,
            explanation=(
                "Handwriting could not be read reliably. Do not guess this medication—"
                "verify directly with the prescribing doctor or pharmacist."
            ),
        )

    if pass2 is None:
        agreement = "single_pass"
        confirmed_name = pass1.name
        confirmed_dosage = pass1.dosage
    else:
        name_match = _normalize_token(pass1.name) == _normalize_token(pass2.name)
        dose_match = (
            not pass1.dosage
            or not pass2.dosage
            or _normalize_token(pass1.dosage) == _normalize_token(pass2.dosage)
        )
        if name_match and dose_match:
            agreement = "matched"
            confirmed_name = pass1.name
            confirmed_dosage = pass1.dosage
        else:
            agreement = "mismatch"
            # Return null for unconfirmed critical medicine fields on disagreement
            confirmed_name = None if not name_match else pass1.name
            confirmed_dosage = None if not dose_match else pass1.dosage

    reliability: ReliabilityLevel = reliability_fn(
        readability=pass1.readability,
        agreement=agreement,
        has_source=bool(pass1.source_text),
    )

    if agreement == "mismatch":
        explanation = (
            "Two independent reading passes disagreed on this handwritten entry. "
            "Original source image must be verified by a pharmacist or doctor."
        )
    else:
        dose_text = f" ({confirmed_dosage})" if confirmed_dosage else ""
        explanation = (
            f"Recorded medicine entry: {confirmed_name or 'Unconfirmed'}{dose_text}. "
            "Always confirm handwritten prescriptions with a qualified pharmacist or doctor."
        )

    return ValidatedMedicineItem(
        name=confirmed_name,
        dosage=confirmed_dosage,
        frequency=pass1.frequency,
        duration=pass1.duration,
        instructions=pass1.instructions,
        pass1_reading=p1_str,
        pass2_reading=p2_str,
        agreement=agreement,
        readability=pass1.readability,
        reliability=reliability,
        requires_professional_verification=True,
        source_text=pass1.source_text,
        page_number=max(1, pass1.page_number),
        bbox=pass1.bbox,
        explanation=explanation,
    )
