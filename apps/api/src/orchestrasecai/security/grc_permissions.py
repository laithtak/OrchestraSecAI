"""GRC permissions for existing organization roles."""

from orchestrasecai.persistence.tables.core import UserRole

FRAMEWORKS_READ = "grc:frameworks:read"
ASSESSMENTS_READ = "grc:assessments:read"
ASSESSMENTS_CREATE = "grc:assessments:create"
EVIDENCE_WRITE = "grc:evidence:write"
CONCLUSIONS_WRITE = "grc:conclusions:write"
REVIEWS_WRITE = "grc:reviews:write"
CONCLUSIONS_APPROVE = "grc:conclusions:approve"
REMEDIATION_WRITE = "grc:remediation:write"
AUDIT_READ = "grc:audit:read"
CATALOG_MANAGE = "grc:catalog:manage"
CATALOG_DRAFT = "grc:catalog:draft"
RISKS_READ = "grc:risks:read"
RISKS_WRITE = "grc:risks:write"
RISKS_ACCEPT = "grc:risks:accept"

GRC_READ = frozenset({FRAMEWORKS_READ, ASSESSMENTS_READ, RISKS_READ})
GRC_CONTRIBUTE = GRC_READ | {
    ASSESSMENTS_CREATE,
    EVIDENCE_WRITE,
    CONCLUSIONS_WRITE,
    REMEDIATION_WRITE,
    CATALOG_DRAFT,
    RISKS_WRITE,
}
GRC_APPROVAL = {REVIEWS_WRITE, CONCLUSIONS_APPROVE, AUDIT_READ, CATALOG_MANAGE, RISKS_ACCEPT}

GRC_ROLE_PERMISSIONS = {
    UserRole.owner: GRC_CONTRIBUTE | GRC_APPROVAL,
    UserRole.admin: GRC_CONTRIBUTE,
    UserRole.analyst: GRC_CONTRIBUTE,
    UserRole.viewer: GRC_READ,
}
