# Ticket 009: Project anonymized URTLog journals to Conversation Atlas views

- **ID**: ticket-009
- **Owner**: agent:antigravity
- **Status**: IN_PROGRESS
- **Workflow state**: EDIT
- **Created**: 2026-12-29

## Goal and scope

Implement Atlas r6.48 headline adoption for `wellmanifest/conversation-atlas/at-01`
(Conversation PLAN Steps 3 & 6): deterministic, fail-closed projection from
anonymized, read-authorized URTLog-style journal events into valid
`wellmanifest.conversation-atlas/view/v1` documents via
`standard/journal_projection.py`, reusing `standard/atlas_view_check.py`.

Non-goals:
- No raw conversation, transcript, PII, or secret export.
- No execution authority (`executionAuthorized: false`, `isEvidence: false`).
- No edits to `schemas/conversation-atlas-view.schema.json`, `standard/atlas_view_check.py`,
  `src/viewer/*`, `docs/*`, or existing test files.
- No new canonical Atlas IDs.

## Acceptance criteria

- [x] AC-01: `project_journal` enforces privacy redaction and authorization
  gates, idempotent `(id, seq)` dedupe, conflict and sequence-gap `HOLD`,
  incremental `cursor + SHA` checkpoints, topic revision invalidation,
  consent/`STOP` enforcement, and `view/v1` parity validated by
  `atlas_view_check.validate_view`.
- [x] AC-02: Zero-skip tests in `tests/test_journal_projection.py` cover the
  synthetic 2-human + 3-agent scenario, end-to-end `src/viewer/build.py::build`,
  replay, conflicts, gaps, checkpoints, topic revisions, consent/`STOP`,
  redaction/permissions, and CLI.
- [x] AC-03: `ruff check`, `python3 -m unittest discover -s tests -v` (0 skipped),
  `compileall`, and `./project/governance-check.sh` pass.

## Verification commands

- `ruff check standard/journal_projection.py tests/test_journal_projection.py`
- `PYTHONDONTWRITEBYTECODE=1 python3 -m unittest discover -s tests -v`
- `PYTHONDONTWRITEBYTECODE=1 python3 -m compileall -q standard src tests`
- `PYTHONDONTWRITEBYTECODE=1 ./project/governance-check.sh`
