# Ticket 010: Add cross-projector parity and boundary tests for PR 8 and PR 9

- **ID**: ticket-010
- **Owner**: unresolved:human
- **Status**: IN_PROGRESS
- **Workflow state**: EDIT
- **Created**: 2026-12-29

## Goal and scope

`SESSION_EXECUTION_AUTHORIZATION`: User requested continuation from Atlas
r6.49 (`TODAY.md` P1, `LATEST-READBACK.md`, `URIExchange/PLAN.md` item 5,
`at-01`, `application` workstream).

Scope (repo-relative):
- `tests/test_projector_parity.py`: side-by-side synthetic parity and boundary tests comparing PR #8 (`src/urtlog_projector.py`) and PR #9 (`standard/journal_projection.py`) without modifying either projector or creating a third projector.

## Acceptance criteria

- [x] AC-01: Both projectors agree on happy-path `view/v1` validity, HTML rendering, `isEvidence=false`, `executionAuthorized=false`, replay idempotency, conflict/gap `HOLD` (`missing != 0`), revision invalidation, stale revision `HOLD`, and `STOP` `HOLD`.
- [x] AC-02: Intentional boundary differences are asserted explicitly: consent refusal (`HOLD` in PR #8 vs `blockedDecisions` + `gaps` in PR #9) and sensitive-data handling (redaction in PR #8 vs fail-closed `HOLD` in PR #9), with zero raw secret/email/transcript leakage in either.
- [x] AC-03: Full `unittest` suite, Node model tests, `./project/governance-check.sh`, and `wellman check` pass.

## Tracking boundary

This directory contains the minimal reviewed intent. Optional participant prose
and raw command logs are not required delivery output.

<!-- ticket-radar:start -->
## Ticket Radar

Initial planned-scope estimate; advisory only, not execution or merge approval.

| Measure | Initial assessment |
| --- | --- |
| Impact score | 48/100 |
| Complexity | M |
| Estimated effort | 44 min |
| Planning budget | 30 min |
| Split recommended | yes |

Diagnostics: RADAR-ACCEPTANCE-MISSING, RADAR-BUDGET-EXCEEDED.
<!-- ticket-radar:end -->
