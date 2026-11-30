"""Deterministic GRC primitives; not an official regulatory scoring method."""
from dataclasses import dataclass
from enum import StrEnum


class ControlStatus(StrEnum):
    COMPLIANT = "compliant"
    PARTIAL = "partially_compliant"
    NONCOMPLIANT = "non_compliant"
    INSUFFICIENT = "insufficient_evidence"
    NOT_ASSESSED = "not_assessed"
    NOT_APPLICABLE = "not_applicable"


@dataclass(frozen=True)
class ControlAssessment:
    control_id: str
    status: ControlStatus
    approved: bool = False
    evidence_current: bool = False

    def effective_status(self) -> ControlStatus:
        if not self.approved:
            return ControlStatus.NOT_ASSESSED
        if self.status in (ControlStatus.NOT_APPLICABLE, ControlStatus.NOT_ASSESSED):
            return self.status
        if not self.evidence_current:
            return ControlStatus.INSUFFICIENT
        return self.status


@dataclass(frozen=True)
class Readiness:
    applicable: int
    excluded: int
    validated: int
    readiness_percent: float | None
    coverage_percent: float | None


def calculate_readiness(assessments: list[ControlAssessment]) -> Readiness:
    """Count only approved, current evidence; unknowns remain in denominator."""
    if len({a.control_id for a in assessments}) != len(assessments):
        raise ValueError("Duplicate control identifiers")
    statuses = [a.effective_status() for a in assessments]
    excluded = statuses.count(ControlStatus.NOT_APPLICABLE)
    applicable = len(statuses) - excluded
    compliant = statuses.count(ControlStatus.COMPLIANT)
    partial = statuses.count(ControlStatus.PARTIAL)
    validated = compliant + partial + statuses.count(ControlStatus.NONCOMPLIANT)
    return Readiness(
        applicable=applicable,
        excluded=excluded,
        validated=validated,
        readiness_percent=100 * (compliant + 0.5 * partial) / applicable
        if applicable else None,
        coverage_percent=100 * validated / applicable if applicable else None,
    )
