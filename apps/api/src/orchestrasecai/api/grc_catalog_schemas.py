"""Structured synthetic regulatory catalog exchanges."""

from datetime import datetime
from typing import Annotated, Literal
from uuid import UUID

from pydantic import Field, StringConstraints, model_validator

from orchestrasecai.api.grc_schemas import Input, Source, Text, Title

FrameworkKey = Annotated[str, StringConstraints(pattern=r"^synthetic-[a-z0-9][a-z0-9-]{0,49}$")]
Edition = Annotated[str, StringConstraints(pattern=r"^[A-Za-z0-9][A-Za-z0-9._-]{0,79}$")]
ControlCode = Annotated[str, StringConstraints(pattern=r"^[A-Za-z0-9][A-Za-z0-9._:-]{0,79}$")]


class SourceReference(Input):
    page: Annotated[int, Field(strict=True, ge=1, le=100_000)] | None = None
    section: Title | None = None

    @model_validator(mode="after")
    def require_location(self) -> "SourceReference":
        if self.page is None and self.section is None:
            raise ValueError("A source reference requires a page or section")
        return self


class CatalogControl(Input):
    code: ControlCode
    parent_code: ControlCode | None = None
    title: Title
    description: Text
    applicability: Text
    evidence_requirements: Annotated[list[Title], Field(max_length=12)]
    references: Annotated[list[SourceReference], Field(min_length=1, max_length=8)]


class CatalogDocument(Input):
    synthetic: Literal[True]
    framework_key: FrameworkKey
    framework_name: Title
    version: Edition
    source: Source
    controls: Annotated[list[CatalogControl], Field(min_length=1, max_length=150)]

    @model_validator(mode="after")
    def validate_hierarchy(self) -> "CatalogDocument":
        parents = {item.code: item.parent_code for item in self.controls}
        if len(parents) != len(self.controls):
            raise ValueError("Control codes must be unique")
        for code, parent in parents.items():
            active = {code}
            while parent is not None:
                if parent in active or parent not in parents:
                    raise ValueError(
                        "Control hierarchy must reference existing controls without cycles"
                    )
                active.add(parent)
                parent = parents[parent]
        return self


class CatalogApproval(Input):
    expected_sha256: Annotated[str, StringConstraints(pattern=r"^[a-f0-9]{64}$")]


class CatalogDraftSummary(Input):
    id: UUID
    framework_key: str
    version: str
    sha256: str
    created_by: UUID
    created_at: datetime
    published_version_id: UUID | None
    published_by: UUID | None
    published_at: datetime | None


class CatalogDraftOut(CatalogDraftSummary):
    document: CatalogDocument


class PublishedCatalogOut(Input):
    version_id: UUID
    sha256: str
    document: CatalogDocument


class CatalogComparison(Input):
    baseline_version_id: UUID
    baseline_sha256: str
    draft_sha256: str
    added: list[ControlCode]
    removed: list[ControlCode]
    changed: list[ControlCode]
