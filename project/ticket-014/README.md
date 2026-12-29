# Ticket 014: Resolve REPORT_SCHEMA collision and share canonical digest core across PR #8 and PR #9 projectors

- **ID**: ticket-014
- **Workstream**: application
- **Status**: IN_PROGRESS
- **Workflow state**: EDIT
- **Created**: 2026-12-29

## Goal and scope

Resolve the remaining `REPORT_SCHEMA` identifier collision and share canonical JSON / SHA-256 digest normalization across PR `#8` (`src/urtlog_projector.py`) and PR `#9` (`standard/journal_projection.py`) without creating a third projector and preserving 100% compatibility with `operations/dockuri.json`:

1. Add pure-stdlib `standard/projection_core.py` exporting `VIEW_SCHEMA`,
   `JOURNAL_REPORT_SCHEMA`, `URTLOG_PARITY_REPORT_SCHEMA`, `HEX64_RE`,
   `canonical_json`, `sha256_text`, `sha256_canonical_hex`,
   `sha256_canonical_prefixed`, `normalize_sha256_hex`, and
   `format_sha256_prefixed`.
2. Wire `standard/projection_core.py` into `src/urtlog_projector.py`
   (`REPORT_SCHEMA = "wellmanifest.conversation-atlas/urtlog-parity-report/v1"`,
   keep `project_urtlog_records()` output untouched for DockURI conformance, and
   add `viewSha256Prefixed` to `build_view_report_parity()`).
3. Wire `standard/projection_core.py` into `standard/journal_projection.py`
   (`REPORT_SCHEMA = "wellmanifest.conversation-atlas/projection-report/v1"`).
4. Update `tests/test_projector_parity_and_dockuri.py` to verify disjoint report
   schemas, digest normalization and error handling, and JSON Schema validation
   of `project_urtlog_records()` against `operations/dockuri.json`.

## Non-goals

- Do not create a third projector.
- Do not alter `operations/dockuri.json` or `project_urtlog_records()` output keys/format.
- Do not change synthetic gap injection behavior in this ticket.
- Keep `executionAuthorized: false` and `isEvidence: false`.

## Acceptance criteria

- [ ] AC-01: `urtlog_projector.REPORT_SCHEMA` and `journal_projection.REPORT_SCHEMA` are distinct schema identifiers sourced from `standard/projection_core.py`.
- [ ] AC-02: `build_view_report_parity()` preserves bare 64-hex `viewSha256` and emits `viewSha256Prefixed`, while `project_urtlog_records()` passes `operations/dockuri.json` `outputSchema` validation.
- [ ] AC-03: Unit tests (`unittest`), viewer tests (`node --test`), `ruff check`, `./project/governance-check.sh`, and `wellman check` pass cleanly.
