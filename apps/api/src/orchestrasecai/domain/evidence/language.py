"""Conservative local English/Arabic hints for bounded evidence chunks.

Confidence is a deterministic heuristic, not a statistical probability. Mixed,
short, or unsupported-script text stays unknown so retrieval never treats a hint
as a compliance conclusion.
"""

import re
import unicodedata

ENGLISH_MARKERS = frozenset(
    {
        "a",
        "and",
        "are",
        "as",
        "by",
        "for",
        "from",
        "in",
        "is",
        "of",
        "on",
        "or",
        "that",
        "the",
        "this",
        "to",
        "was",
        "were",
        "with",
    }
)
ARABIC_MARKERS = frozenset(
    {
        "إلى",
        "أن",
        "أو",
        "التي",
        "الذي",
        "على",
        "عن",
        "في",
        "من",
        "هذا",
        "هذه",
        "هو",
        "هي",
        "و",
    }
)
WORDS = re.compile(r"[^\W\d_]+", re.UNICODE)


def _script(char: str) -> str:
    if not unicodedata.category(char).startswith("L"):
        return "other"
    code = ord(char)
    if 0x0600 <= code <= 0x06FF or 0x0750 <= code <= 0x077F or 0x08A0 <= code <= 0x08FF:
        return "arabic"
    if "A" <= char <= "Z" or "a" <= char <= "z":
        return "latin"
    return "other_letter"


def language_hint(text: str) -> tuple[str, float]:
    """Return a cautious hint and a bounded support score for English or Arabic."""
    sample = text[:2_000]
    counts = {"arabic": 0, "latin": 0, "other_letter": 0}
    for char in sample:
        script = _script(char)
        if script in counts:
            counts[script] += 1
    letters = sum(counts.values())
    if letters < 20:
        return "unknown", 0.0
    arabic_share = counts["arabic"] / letters
    latin_share = counts["latin"] / letters
    if arabic_share >= 0.85:
        words = WORDS.findall(sample)
        markers = sum(word in ARABIC_MARKERS for word in words)
        if markers >= 2:
            return "ar", round(min(0.99, arabic_share * (0.75 + 0.05 * markers)), 3)
    if latin_share >= 0.85:
        words = [word.lower() for word in WORDS.findall(sample)]
        markers = sum(word in ENGLISH_MARKERS for word in words)
        if markers >= 3:
            return "en", round(min(0.99, latin_share * (0.7 + 0.05 * markers)), 3)
    return "unknown", 0.0
