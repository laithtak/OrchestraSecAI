import pytest

from orchestrasecai.domain.grc import ControlAssessment, ControlStatus, Readiness
from orchestrasecai.domain.grc_frameworks import (
    FrameworkAssessment,
    FrameworkDefinition,
    FrameworkRegistry,
    FrameworkVersion,
)

V1 = FrameworkVersion("example", "1")
V2 = FrameworkVersion("example", "2")


@pytest.fixture
def registry() -> FrameworkRegistry:
    return FrameworkRegistry(
        [
            FrameworkDefinition(V1, ("access",)),
            FrameworkDefinition(V2, ("access", "audit", "backup")),
        ]
    )


def test_readiness_counts_missing_inventory_and_approved_exclusions(registry):
    result = registry.readiness(
        V2,
        [
            FrameworkAssessment(
                V2, ControlAssessment("access", ControlStatus.COMPLIANT, True, True)
            ),
            FrameworkAssessment(V2, ControlAssessment("audit", ControlStatus.NOT_APPLICABLE, True)),
        ],
    )
    assert result == Readiness(2, 1, 1, 50, 50)


def test_empty_submissions_still_score_complete_inventory(registry):
    assert registry.readiness(V2, []) == Readiness(3, 0, 0, 0, 0)


def test_all_controls_excluded_produces_no_score(registry):
    excluded = ControlAssessment("access", ControlStatus.NOT_APPLICABLE, True)
    assert registry.readiness(V1, [FrameworkAssessment(V1, excluded)]) == Readiness(
        0, 1, 0, None, None
    )


def test_rejects_version_mismatch_even_for_shared_control_id(registry):
    assessment = FrameworkAssessment(V1, ControlAssessment("access", ControlStatus.NOT_ASSESSED))
    with pytest.raises(ValueError, match="different framework version"):
        registry.readiness(V2, [assessment])


def test_rejects_unknown_version_and_unknown_control(registry):
    with pytest.raises(ValueError, match="Unknown framework version"):
        registry.readiness(FrameworkVersion("example", "3"), [])
    assessment = FrameworkAssessment(V1, ControlAssessment("audit", ControlStatus.NOT_ASSESSED))
    with pytest.raises(ValueError, match="Unknown control"):
        registry.readiness(V1, [assessment])


def test_rejects_duplicate_assessments(registry):
    assessment = FrameworkAssessment(V1, ControlAssessment("access", ControlStatus.NOT_ASSESSED))
    with pytest.raises(ValueError, match="Duplicate control"):
        registry.readiness(V1, [assessment, assessment])


@pytest.mark.parametrize("controls", [(), ("access", "access"), ("",), (" access",)])
def test_rejects_invalid_inventories(controls):
    with pytest.raises(ValueError):
        FrameworkDefinition(V1, controls)


@pytest.mark.parametrize("framework_id, version", [("", "1"), ("example", " 1")])
def test_rejects_invalid_framework_keys(framework_id, version):
    with pytest.raises(ValueError, match="nonempty"):
        FrameworkVersion(framework_id, version)


def test_rejects_duplicate_registry_versions():
    with pytest.raises(ValueError, match="Duplicate framework version"):
        FrameworkRegistry(
            [
                FrameworkDefinition(V1, ("access",)),
                FrameworkDefinition(V1, ("audit",)),
            ]
        )


def test_rejects_scalar_inventory_and_nonstring_identifier():
    with pytest.raises(TypeError, match="collection"):
        FrameworkDefinition(V1, "access")
    with pytest.raises(ValueError, match="nonempty"):
        FrameworkDefinition(V1, (123,))
