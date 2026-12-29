# Ticket 012: Add DockURI manifest tests, boundary pins, and r6.49 parity report

- **ID**: ticket-012
- **Workstream**: application
- **Status**: IN_PROGRESS
- **Workflow state**: EDIT
- **Created**: 2026-12-29

## Goal and scope

Complement `ticket-010` (PR `#10`, `tests/test_projector_parity.py`) and `ticket-011`
(PR `#11`, `operations/dockuri.json`) with:

1. `tests/test_projector_parity_and_dockuri.py`:
   - `ConversationAtlasDockuriManifestTests`: strict JSON, closed authority flags
     (`grants_execution_authority: false`), 4 unique `proc://wellmanifest-conversation-atlas/.../v1`
     pure operations, dynamic callable import check for every `runtimeRef`, secret-free
     and machine-local-path-free verification.
   - `ProjectorBoundaryDivergencePins`: pins asymmetric redaction patterns
     (`github_pat_`/`Bearer ` in `src/urtlog_projector.py`, phone regex in
     `standard/journal_projection.py`), synthetic `gap-001` injection vs no synthetic
     events on sequence gaps/`STOP`, and `REPORT_SCHEMA` collision + `"sha256:"` prefix
     vs bare 64-hex `viewSha256`.
2. `docs/analysis/atlas-r649-projector-parity-and-boundary-comparison.{md,report.json}`
   linked from `docs/README.md`: governed `wellmanifest/docs` analysis comparing
   PR `#8` (`src/urtlog_projector.py`) and PR `#9` (`standard/journal_projection.py`)
   with a 12-row comparison table, observed test results, `operations/dockuri.json`
   catalog summary, and convergence roadmap without building a third projector.

## Non-goals

- Do not modify `src/urtlog_projector.py`, `standard/journal_projection.py`,
  `standard/atlas_view_check.py`, `schemas/conversation-atlas-view.schema.json`,
  or `operations/dockuri.json`.
- Do not duplicate `tests/test_projector_parity.py` (PR `#10`).
- Do not build a third projector or invent new canonical Atlas IDs.
- Keep `execution_authority: false`, `isEvidence: false`, and `native_conversation_integration: NOT_RUN`.

## Acceptance criteria

- [ ] AC-01: `PYTHONDONTWRITEBYTECODE=1 python3 -m unittest discover -s tests -v` passes with 0 failures, 0 errors, and 0 skipped.
- [ ] AC-02: Governed analysis report passes `wellmanifest/docs` `check.py --deliverable`, `compileall` exits 0, `wellman check` has 0 errors, and `./project/governance-check.sh` reports `GOV-PASS`.
