"""Local bilingual hints stay conservative on mixed and unsupported content."""

from orchestrasecai.domain.evidence.language import language_hint
from orchestrasecai.domain.evidence.parser import extract

ENGLISH = (
    "The access review is completed by the security team and documented in the control register."
)
ARABIC = "يتم مراجعة صلاحيات الوصول في النظام من قبل فريق الأمن وعلى أساس دوري. هذا الإجراء موثق في السجل."
FRENCH = "La politique de sécurité est approuvée par la direction et publiée dans le registre."


def test_bilingual_hints_and_unknown_state():
    assert language_hint(ENGLISH)[0] == "en"
    assert language_hint(ARABIC)[0] == "ar"
    assert language_hint(FRENCH) == ("unknown", 0.0)
    assert language_hint("Access review") == ("unknown", 0.0)
    assert language_hint(f"{ENGLISH} {ARABIC}") == ("unknown", 0.0)
    assert 0.8 <= language_hint(ENGLISH)[1] <= 1.0
    assert 0.8 <= language_hint(ARABIC)[1] <= 1.0


def test_extracted_chunks_carry_bounded_hints(tmp_path):
    source = tmp_path / "policy.txt"
    source.write_text(ARABIC)
    chunks = extract(source, ".txt")
    assert len(chunks) == 1
    assert chunks[0]["page"] is None
    assert chunks[0]["language"] == "ar"
    assert 0.8 <= chunks[0]["language_confidence"] <= 1.0
