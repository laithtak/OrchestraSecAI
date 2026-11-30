# Claude Code autonomous execution workflow

## Runtime
Use Claude Code's **auto** permission mode for a trusted developer workstation or an appropriately isolated coding container. **Do not use `bypassPermissions` on your host.** Auto mode provides action classification but does not replace filesystem, GitHub, network or billing controls. Keep production credentials absent and prefer a dedicated least-privilege GitHub token.

Agent Teams are currently experimental: enable `CLAUDE_CODE_EXPERIMENTAL_AGENT_TEAMS=1` in the Claude Code environment; actual team spawning depends on supported interactive sessions and installed version. Alternative: independent `claude --worktree <name>` sessions. Multiple subagents/teammates increase token usage.

## Workflow
1. On startup, inspect current branch, status, docs, CI, implementation and known limitations. Do not overwrite unrelated changes.
2. Build dependency-ordered issue backlog; assign acceptance criteria and files/modules.
3. Spawn at most 3 independent implementation workers concurrently for first iteration; prefer 2 until throughput/cost is measured. Add a read-only reviewer as needed.
4. Work in isolated branches and worktrees. One owner per migration and shared interface; cross-cutting API contracts first.
5. Each worker implements one vertical slice including tests and docs; record security impact and known limitations.
6. Run focused tests, then full applicable CI. Ask independent reviewer for security-impactful changes.
7. Push a branch and open a PR against protected main; never merge autonomously.
8. Update issue state, task log, roadmap, and link PR to acceptance criteria.
9. Continue with next independent ready task after creating a PR; do not wait for approval unless a blocked dependency or high-risk action requires it.

## Permissions
Autonomous: local code changes, virtualenv/container creation with development config, safe tests with simulated services, commits, feature branch creation, PR opening, documentation, issue tracking.
Approval required: main merge, release/deployment, repository rename/transfer/deletion, paid infrastructure, secrets or permissions change, authorization exception, live endpoint scanning, active probing or exploitation, destructive data migration, legal/regulatory claims.
Prohibited: bypassing ownership/SSRF/scope checks, hidden telemetry exfiltration, broad shell access for agents, sharing secrets to external model providers, disabling security tests.

## Parallel task ownership
- Lead: architecture, interfaces, ADRs, integration, acceptance.
- Backend: `apps/api/src/.../api`, domain services and migrations only on assigned tasks.
- Frontend: `apps/web` and generated typed client after contract frozen.
- AI/GRC: versioned controls, evidence mappings, prompts, retrieval, evaluation fixtures.
- Security/QA: independent review, adversarial tests, CI; avoid editing implementation files concurrently.

## PR checklist
- [ ] Linked requirement and scoped issue
- [ ] User-facing behavior and acceptance criteria
- [ ] Migrations and rollback implications
- [ ] Authorization/tenant/data sensitivity review
- [ ] Focused tests and full CI status
- [ ] Documentation and OpenAPI changes
- [ ] No secrets or real customer data
- [ ] Non-authoritative AI outputs labelled as such
- [ ] Independent review for security-sensitive changes
