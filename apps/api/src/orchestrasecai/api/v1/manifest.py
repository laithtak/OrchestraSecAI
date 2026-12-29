"""Reviewed domain allowlist. Registration confers no permissions or worker access."""

from orchestrasecai.api.domains import Domain
from orchestrasecai.api.v1 import (
    findings,
    grc,
    grc_ai_settings,
    grc_artifacts,
    grc_catalog,
    grc_proposals,
    grc_risks,
    policies,
    reports,
    scans,
    targets,
    vulnerability_imports,
    vulnerability_triage,
)

DOMAINS = (
    Domain("web", (targets.router, policies.router, scans.router, findings.router, reports.router)),
    Domain(
        "grc",
        (
            grc.router,
            grc_catalog.router,
            grc_artifacts.router,
            grc_ai_settings.router,
            grc_proposals.router,
            grc_risks.router,
        ),
    ),
    Domain(
        "vulnerability_intelligence", (vulnerability_imports.router, vulnerability_triage.router)
    ),
)
