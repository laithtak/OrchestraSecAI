import pytest

from orchestrasecai.domain.grc import (
    ControlAssessment,
    ControlStatus,
    calculate_readiness,
)


def test_readiness_keeps_unknown_and_stale_controls_in_denominator():
    result = calculate_readiness(
        [
            ControlAssessment("1", ControlStatus.COMPLIANT, True, True),
            ControlAssessment("2", ControlStatus.PARTIAL, True, True),
            ControlAssessment("3", ControlStatus.COMPLIANT, True, False),
            ControlAssessment("4", ControlStatus.NOT_APPLICABLE, False),
            ControlAssessment("5", ControlStatus.NOT_APPLICABLE, True),
            ControlAssessment("6", ControlStatus.NONCOMPLIANT, True, True),
        ]
    )
    assert result.applicable == 5
    assert result.excluded == 1
    assert result.validated == 3
    assert result.readiness_percent == 30
    assert result.coverage_percent == 60


def test_unapproved_positive_claim_cannot_raise_score():
    result = calculate_readiness(
        [
            ControlAssessment("1", ControlStatus.COMPLIANT, False, True),
        ]
    )
    assert result.readiness_percent == 0
    assert result.coverage_percent == 0


def test_empty_or_excluded_framework_has_no_score():
    assert calculate_readiness([]).readiness_percent is None
    result = calculate_readiness(
        [
            ControlAssessment("1", ControlStatus.NOT_APPLICABLE, True),
        ]
    )
    assert result.coverage_percent is None


def test_duplicate_control_rejected():
    item = ControlAssessment("1", ControlStatus.NOT_ASSESSED)
    with pytest.raises(ValueError, match="Duplicate"):
        calculate_readiness([item, item])
