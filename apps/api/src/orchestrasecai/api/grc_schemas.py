"""Public request and response contracts for the GRC API."""

from datetime import datetime
from typing import Annotated, Literal
from uuid import UUID

from pydantic import (
    AfterValidator,
    BaseModel,
    ConfigDict,
    Field,
    StringConstraints,
    model_validator,
)

from orchestrasecai.domain.grc import ControlStatus


def reject_null_characters(value: str) -> str:
    if "\x00" in value:
        raise ValueError("Text must not contain null characters")
    return value


Title = Annotated[
    str,
    StringConstraints(strip_whitespace=True, min_length=1, max_length=200),
    AfterValidator(reject_null_characters),
]
Source = Annotated[
    str,
    StringConstraints(strip_whitespace=True, min_length=1, max_length=500),
    AfterValidator(reject_null_characters),
]
Text = Annotated[
    str,
    StringConstraints(strip_whitespace=True, min_length=1, max_length=4000),
    AfterValidator(reject_null_characters),
]
ConclusionStatus = Literal["compliant", "partially_compliant", "non_compliant", "not_applicable"]
ReviewDecision = Literal["approve", "reject"]
RemediationStatus = Literal["open", "done"]


class Input(BaseModel):
    model_config = ConfigDict(extra="forbid")


class Record(BaseModel):
    model_config = ConfigDict(from_attributes=True)


class Page[T](BaseModel):
    items: list[T]
    offset: int
    limit: int
    total: int


class Capabilities(BaseModel):
    permissions: list[str]


class FrameworkOut(Record):
    id: UUID
    key: str
    name: str
    synthetic: bool


class VersionOut(Record):
    id: UUID
    framework_id: UUID
    version: str
    source: str
    published_at: datetime


class ControlOut(Record):
    id: UUID
    version_id: UUID
    code: str
    title: str
    description: str


class AssessmentIn(Input):
    version_id: UUID
    title: Title


class AssessmentOut(Record):
    id: UUID
    version_id: UUID
    title: str
    created_by: UUID
    created_at: datetime
    framework_name: str
    framework_version: str
    synthetic: bool


class EvidenceRevisionIn(Input):
    source: Source
    description: Text


class EvidenceIn(EvidenceRevisionIn):
    title: Title


class EvidenceRevisionOut(Record):
    id: UUID
    revision: int
    source: str
    description: str
    registered_at: datetime
    expires_at: datetime


class EvidenceOut(Record):
    id: UUID
    title: str
    created_by: UUID
    created_at: datetime
    current_revision: EvidenceRevisionOut


class ConclusionIn(Input):
    status: ConclusionStatus
    rationale: Text
    evidence_revision_ids: Annotated[list[UUID], Field(max_length=50)]

    @model_validator(mode="after")
    def validate_evidence(self) -> "ConclusionIn":
        ids = self.evidence_revision_ids
        if len(set(ids)) != len(ids):
            raise ValueError("Evidence revision identifiers must be distinct")
        if self.status == "not_applicable":
            if ids:
                raise ValueError("An applicability decision uses a rationale without evidence")
        elif not ids:
            raise ValueError("At least one evidence revision is required")
        return self


class ReviewIn(Input):
    decision: ReviewDecision
    rationale: Text


class ReviewOut(Record):
    id: UUID
    decision: ReviewDecision
    rationale: str
    reviewed_by: UUID
    reviewed_at: datetime


class ConclusionOut(Record):
    id: UUID
    control_id: UUID
    revision: int
    status: ConclusionStatus
    rationale: str
    submitted_by: UUID
    submitted_at: datetime
    evidence_revision_ids: list[UUID]
    review: ReviewOut | None


class AssessmentControlOut(ControlOut):
    effective_status: ControlStatus
    conclusion: ConclusionOut | None


class ReadinessOut(Record):
    applicable: int
    excluded: int
    validated: int
    readiness_percent: float | None
    coverage_percent: float | None
    synthetic: bool


class RemediationIn(Input):
    control_id: UUID
    title: Title


class RemediationUpdate(Input):
    status: RemediationStatus


class RemediationOut(Record):
    id: UUID
    control_id: UUID
    title: str
    status: RemediationStatus
    created_by: UUID
    created_at: datetime
