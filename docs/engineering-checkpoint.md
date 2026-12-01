# Engineering checkpoint

Updated 2026-12-01, Asia/Amman.

## Current task

Develop AI-Native GRC Beta on Alpha release v0.2.0-alpha. Main is e278a118ea45299669f5b5164407534f23978052. All six authorized Alpha PRs are merged, and hosted CI passed on this main commit.

Evidence branch feat/grc-evidence-artifacts is at 250c40b. Draft PR #14 contains quarantined upload, private object storage, malware scan gate, bounded extraction, PostgreSQL text search, preview, and download. Ruff, compilation, parser smoke, and single Alembic head check passed locally. Database-backed test skipped because the restored environment has no Docker socket. Hosted CI is pending.

## Recovered work

| Worktree | State | Next action |
| --- | --- | --- |
| osc-beta-artifacts | Pushed in PR #14 | Inspect CI and fix failures. |
| grc-beta-gateway | Uncommitted gateway and tests | Commit, rebase, run tests, open draft PR. |
| osc-grc-catalog | Uncommitted catalog and migration | Commit, reconcile migrations, verify, open draft PR. |
| grc-beta-web | Local artifact and AI settings UI | Rebase after API contracts settle. |
| osc-grc-beta-docs | Local documentation and evaluation commits | Rebase and verify evaluation. |
| osc-beta-vulnerability | Local vulnerability UI commit | Rebase, verify, open draft PR. |
| osc-beta-vulnerability-triage | Uncommitted backend and migration | Finish and verify. |
| grc-proposal-persistence | Local proposal schema commit | Reparent after artifact migration. |

## Constraints

The restored environment has no managed Docker socket. PostgreSQL integration must run in hosted CI unless an equivalent database becomes available. Object storage and malware scanning have no configured service here, so tests use injected synthetic services. External model credentials and reviewed regulatory content are unavailable. The published framework remains synthetic.

## Next executable action

Check PR #14 hosted CI. Correct failures on the artifact branch and push. Add a tested storage reconciliation path. Continue gateway and catalog branches independently.
