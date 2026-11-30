from datetime import datetime
from enum import StrEnum
from uuid import UUID

from pydantic import BaseModel

from orchestrasecai.domain.advisory_feeds import AdvisorySource
from orchestrasecai.domain.vulnerability_import import ImportedSeverity


class AdvisoryFreshness(StrEnum):
    fresh = "fresh"
    stale = "stale"
    unavailable = "unavailable"


class AdvisoryProvenance(BaseModel):
    source: AdvisorySource
    freshness: AdvisoryFreshness
    url: str
    version: str | None = None
    published_at: datetime | None = None
    fetched_at: datetime | None = None
    sha256: str | None = None


class RemediationAction(StrEnum):
    prioritize_remediation = "prioritize_remediation"
    review_exploitation_likelihood = "review_exploitation_likelihood"
    assess_with_local_context = "assess_with_local_context"


class FindingAdvisory(BaseModel):
    finding_id: UUID
    external_id: str
    reported_severity: ImportedSeverity
    cve: str | None
    kev_listed: bool | None
    epss_score: float | None
    epss_percentile: float | None
    next_action: RemediationAction


class AdvisoryReport(BaseModel):
    sources: list[AdvisoryProvenance]
    findings: list[FindingAdvisory]
