"""Diagram intelligence validator ensuring safe, visible-evidence descriptions."""

from app.schemas.analysis import RawExtractedDiagram, ValidatedDiagramItem
from app.services.safety_service import enforce_safe_output_text


def _clamp_bbox(bbox: list[int] | None) -> list[int] | None:
    if not bbox or len(bbox) != 4:
        return None
    clamped = [max(0, min(1000, int(coord))) for coord in bbox]
    if clamped[0] >= clamped[2] or clamped[1] >= clamped[3]:
        return None
    return clamped


def validate_diagram_item(raw: RawExtractedDiagram) -> ValidatedDiagramItem:
    """Normalize extracted diagram metadata and enforce non-diagnostic framing."""
    raw_desc = (raw.educational_description or "").strip()
    if not raw_desc:
        label_count = len(raw.labels)
        raw_desc = (
            f"Visual {raw.diagram_type} containing {label_count} visible label(s). "
            "Description reflects visible annotations only, not a clinical diagnosis."
        )

    safe_desc = enforce_safe_output_text(raw_desc)
    return ValidatedDiagramItem(
        diagram_type=raw.diagram_type or "diagram",
        title=raw.title,
        labels=[lbl.strip() for lbl in raw.labels if lbl and lbl.strip()],
        relationships=[rel.strip() for rel in raw.relationships if rel and rel.strip()],
        annotations=[ann.strip() for ann in raw.annotations if ann and ann.strip()],
        educational_description=safe_desc,
        page_number=max(1, raw.page_number),
        bbox=_clamp_bbox(raw.bbox),
    )
