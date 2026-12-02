"""Offline curated prescription medicine reference lexicon and abbreviation helper."""

from __future__ import annotations

import json
import re
from dataclasses import dataclass
from difflib import SequenceMatcher
from functools import lru_cache
from pathlib import Path

_LEXICON_PATH = Path(__file__).resolve().parents[1] / "data" / "medicine_lexicon.json"
_FORM_PREFIX_RE = re.compile(
    r"^\s*(?:\d+[\.\)]\s*)?(?:Tab(?:let)?\.?|Cap(?:sule)?\.?|Syp\.?|Syrup|Inj(?:ection)?\.?|Drops?|Cream|Gel|Oint(?:ment)?\.?|Susp(?:ension)?\.?)\s+",
    re.IGNORECASE,
)


@dataclass(frozen=True)
class LexiconMatch:
    """Verified reference-lexicon candidate matched at high similarity."""

    canonical_name: str
    form: str
    generic: str
    category: str
    similarity: float


@lru_cache
def _load_lexicon_data() -> dict:
    return json.loads(_LEXICON_PATH.read_text(encoding="utf-8"))


def extract_dosage_form_prefix(raw_name: str | None) -> tuple[str | None, str]:
    """Split an optional dosage form prefix ('Cap.', 'Tab.', 'Syp.') from the medicine stem."""
    if not raw_name:
        return None, ""
    cleaned = " ".join(raw_name.strip().split())
    m = _FORM_PREFIX_RE.match(cleaned)
    if not m:
        return None, cleaned
    prefix = m.group(0).strip()
    # Normalize trailing numbering if accidentally attached
    prefix = re.sub(r"^\d+[\.\)]\s*", "", prefix)
    stem = cleaned[m.end() :].strip()
    return prefix, stem


def normalize_med_stem(raw_name: str | None) -> str:
    """Lowercase alphanumeric stem after removing dosage form prefix ('Tab.', 'Cap.', 'Syp.')."""
    _, stem = extract_dosage_form_prefix(raw_name)
    return re.sub(r"[^a-z0-9]+", "", stem.lower())


def find_lexicon_match(
    raw_name: str | None,
    min_similarity: float = 0.80,
) -> LexiconMatch | None:
    """
    Search the local curated prescription reference dictionary ONLY for close fuzzy/exact
    spellings (>= 0.80 similarity) to catch single-character handwriting slips like
    'PANTAKIND RAET' -> 'Pantakind Raft'. Never guesses dissimilar strings.
    """
    norm_input = normalize_med_stem(raw_name)
    if len(norm_input) < 4:
        return None

    data = _load_lexicon_data()
    best: LexiconMatch | None = None

    for entry in data.get("medicines", []):
        norm_entry = re.sub(r"[^a-z0-9]+", "", entry["name"].lower())
        if not norm_entry:
            continue
        score = SequenceMatcher(None, norm_input, norm_entry).ratio()
        if score >= min_similarity and (best is None or score > best.similarity):
            best = LexiconMatch(
                canonical_name=entry["name"],
                form=entry.get("form", ""),
                generic=entry.get("generic", ""),
                category=entry.get("category", ""),
                similarity=round(score, 3),
            )
    return best


def expand_abbreviations(
    frequency: str | None,
    instructions: str | None,
) -> list[str]:
    """Return human-readable explanations for standard clinical abbreviations found in text."""
    combined = f" {frequency or ''} {instructions or ''} ".lower()
    if not combined.strip():
        return []

    abbrevs = _load_lexicon_data().get("abbreviations", {})
    notes: list[str] = []
    tokens = set(re.findall(r"[a-z0-9]+(?:-[a-z0-9]+)*|[a-z]/[a-z]", combined))
    for abbr, meaning in abbrevs.items():
        if abbr in tokens:
            notes.append(f"{abbr.upper()}: {meaning}")
    return notes
