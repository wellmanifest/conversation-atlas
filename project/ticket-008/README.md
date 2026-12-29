# Ticket 008: Add URTLog journal projector with dedupe hold cursor and redaction

- **ID**: ticket-008
- **Owner**: unresolved:human
- **Status**: IN_PROGRESS
- **Workflow state**: EDIT
- **Created**: 2026-12-29

## Goal and scope

`SESSION_EXECUTION_AUTHORIZATION`: User requested continuation from Atlas
r6.48 (`adoption/Conversation/PLAN.md`, `at-01`, `application` workstream).

Scope (repo-relative):
- `src/urtlog_projector.py`: deterministic, fail-closed URTLog-to-Atlas projector supporting strict JSONL parsing, idempotent `(id, seq)` deduplication, conflict/gap `HOLD` handling (`missing != 0`), chained incremental cursor validation, topic queue & revision invalidation, consent/STOP gates, Proposal Reconcile bindings, private-field/secret/PII redaction, separate `read`/`export`/`execute=false` authority flags, and `view -> report` parity helper + CLI.
- `tests/test_urtlog_projector.py`: synthetic acceptance suite covering 2 humans / 3 agents, revision invalidation, stale revision HOLD, consent/STOP gates, replay idempotency, conflict/gap HOLD, cursor chaining/mismatch, redaction, strict JSONL, HTML build, and CLI export gate.

## Acceptance criteria

- [x] AC-01: Projected views pass `validate_view` with `isEvidence: false` and `executionAuthorized: false`.
- [x] AC-02: Sequence gaps emit `HOLD` (`ATLAS-SEQ-GAP`) and `missing` (`value: null`) points, never `0`.
- [x] AC-03: Exact `(id, seq)` replay is idempotent; conflicting collision emits `HOLD` (`ATLAS-SEQ-CONFLICT`).
- [x] AC-04: Private keys, secret patterns, emails, and phone numbers are stripped/redacted from view, report, and HTML output.
- [x] AC-05: Full unittest suite (including Playwright browser tests), Node model tests, `./project/governance-check.sh`, and `wellman check` pass.

## Tracking boundary

This directory contains the minimal reviewed intent. Optional participant prose
and raw command logs are not required delivery output.

<!-- ticket-radar:start -->
## Ticket Radar

Initial planned-scope estimate; advisory only, not execution or merge approval.

| Measure | Initial assessment |
| --- | --- |
| Impact score | 52/100 |
| Complexity | M |
| Estimated effort | 51 min |
| Planning budget | 30 min |
| Split recommended | yes |

Diagnostics: RADAR-ACCEPTANCE-MISSING, RADAR-BUDGET-EXCEEDED.
<!-- ticket-radar:end -->
