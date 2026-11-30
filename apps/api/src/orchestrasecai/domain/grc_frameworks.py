"""Versioned control inventories for deterministic GRC readiness."""

from collections.abc import Iterable
from dataclasses import dataclass

from orchestrasecai.domain.grc import (
    ControlAssessment,
    ControlStatus,
    Readiness,
    calculate_readiness,
)


def _validate_identifier(value: str) -> None:
    if not isinstance(value, str) or not value or value != value.strip():
        raise ValueError("Identifiers must be nonempty and have no surrounding whitespace")


@dataclass(frozen=True)
class FrameworkVersion:
    framework_id: str
    version: str

    def __post_init__(self) -> None:
        _validate_identifier(self.framework_id)
        _validate_identifier(self.version)


@dataclass(frozen=True)
class FrameworkDefinition:
    version: FrameworkVersion
    control_ids: tuple[str, ...]

    def __post_init__(self) -> None:
        if isinstance(self.control_ids, (str, bytes)):
            raise TypeError("Framework controls must be a collection of identifiers")
        control_ids = tuple(self.control_ids)
        if not control_ids:
            raise ValueError("Framework must contain at least one control")
        for control_id in control_ids:
            _validate_identifier(control_id)
        if len(set(control_ids)) != len(control_ids):
            raise ValueError("Duplicate framework control identifiers")
        object.__setattr__(self, "control_ids", control_ids)


@dataclass(frozen=True)
class FrameworkAssessment:
    """A control assessment with the framework version from its server record."""

    version: FrameworkVersion
    control: ControlAssessment


class FrameworkRegistry:
    def __init__(self, definitions: Iterable[FrameworkDefinition]) -> None:
        self._definitions: dict[FrameworkVersion, FrameworkDefinition] = {}
        for definition in definitions:
            if definition.version in self._definitions:
                raise ValueError("Duplicate framework version")
            self._definitions[definition.version] = definition

    def get(self, version: FrameworkVersion) -> FrameworkDefinition:
        try:
            return self._definitions[version]
        except KeyError:
            raise ValueError("Unknown framework version") from None

    def readiness(
        self,
        version: FrameworkVersion,
        assessments: Iterable[FrameworkAssessment],
    ) -> Readiness:
        """Score the selected inventory using server-validated assessment records."""
        definition = self.get(version)
        inventory = set(definition.control_ids)
        assessed: set[str] = set()
        controls: list[ControlAssessment] = []
        for assessment in assessments:
            if assessment.version != version:
                raise ValueError("Assessment belongs to a different framework version")
            control = assessment.control
            if control.control_id not in inventory:
                raise ValueError("Unknown control for this framework version")
            assessed.add(control.control_id)
            controls.append(control)
        controls.extend(
            ControlAssessment(control_id, ControlStatus.NOT_ASSESSED)
            for control_id in definition.control_ids
            if control_id not in assessed
        )
        return calculate_readiness(controls)
