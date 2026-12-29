# Ticket 024: Align project_intersystem_artifacts outputSchema in DockURI manifest with ticket-023 fields

- **ID**: ticket-024
- **Owner**: agent:antigravity
- **Status**: IN_PROGRESS
- **Workflow state**: EDIT
- **Created**: 2026-12-29
- **Authorization**: `SESSION_EXECUTION_AUTHORIZATION` (user `kontynuuj`, Scope Ecosystem Atlas r6.60 DockURI schema parity fix, read-only advisory mode, `production_gate: HOLD`)

## Goal and scope

Fix the live `Draft202012Validator` drift in `operations/dockuri.json` for
`project_intersystem_artifacts` introduced by commit `9a40b62` (`ticket-023`),
by adding the 4 newly returned keys (`drift_summary`, `visibility_scope`,
`license_scope`, `non_executable_markdown`) to `outputSchema.required` and
`outputSchema.properties`, and updating `desc`.

## Non-goals

- Modifying `src/**` or `tests/**` (owned by `application`).
- Touching foreign worktrees `ticket-010` or `ticket-019`.
- Granting execution, approval, auto-import, or publication authority.

## Acceptance criteria

- [x] AC-01: `operations/dockuri.json` declares `drift_summary`, `visibility_scope`, `license_scope`, and `non_executable_markdown` in `project_intersystem_artifacts.outputSchema`.
- [x] AC-02: Both `QUALIFIED` and `HOLD` invocations validate cleanly against `Draft202012Validator(op["outputSchema"])` (24 keys).
- [x] AC-03: Full `tests` suite, `wellman check`, and `./project/governance-check.sh` (`GOV-PASS`) pass.

## Tracking boundary

This directory contains the minimal reviewed intent. Optional participant prose
and raw command logs are not required delivery output.
