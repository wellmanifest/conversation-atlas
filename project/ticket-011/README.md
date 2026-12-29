# Ticket 011: Add read-only DockURI operations catalog for Conversation Atlas

- **ID**: ticket-011
- **Workstream**: integration
- **Status**: IN_PROGRESS
- **Workflow state**: EDIT
- **Created**: 2026-12-29

## Goal and scope

Declare a closed, read-only `operations/dockuri.json` catalog (`wellmanifest.dockuri/manifest/v1`)
binding the 4 existing pure Conversation Atlas callables (`validate_view`, `project_journal`,
`project_urtlog_records`, and `build_viewer_html`) with `grants_execution_authority: false`
and `authority: "catalog_only_no_execution_grant"`.

This ticket belongs strictly to the `integration` workstream (`operations/**`).
Cross-projector parity tests and the governed Atlas r6.49 comparison report live in a
separate `application` workstream ticket.

## Non-goals

- Do not modify `src/urtlog_projector.py`, `standard/journal_projection.py`,
  `standard/atlas_view_check.py`, or `schemas/conversation-atlas-view.schema.json`.
- Do not build a third projector or invent new canonical Atlas IDs.
- Do not grant execution, auto-import, approval, or publication authority.

## Acceptance criteria

- [ ] AC-01: `operations/dockuri.json` parses strictly, declares 4 unique `proc://wellmanifest-conversation-atlas/.../v1` pure operations, and every `runtimeRef` imports as a callable.
- [ ] AC-02: Zero secrets, zero machine-local paths, all existing tests pass, `wellman check` reports 0 errors, and `./project/governance-check.sh` reports `GOV-PASS`.
