# Ticket 016: Prepare DockURI manifest tests for project_bottleneck_atlas

- **ID**: ticket-016
- **Owner**: agent:antigravity
- **Status**: IN_PROGRESS
- **Workflow state**: EDIT
- **Created**: 2026-12-29
- **Authorization**: `SESSION_EXECUTION_AUTHORIZATION` (user requested continuing Atlas r6.57 deliverables with `cotutorial` for decisions and operations)

## Goal and scope

Prepare `tests/test_projector_parity_and_dockuri.py` (application workstream) ahead of
registering `src/bottleneck_projection.py:project_bottleneck_atlas` in integration-owned
`operations/dockuri.json`.

## Acceptance criteria

- [x] AC-01: `tests/test_projector_parity_and_dockuri.py` allows additive operations beyond the original 4, asserts closed HOLD schema constants and Draft202012 schema validation when `project_bottleneck_atlas` is present via `test_project_bottleneck_atlas_manifest_smoke`.
- [x] AC-02: `ruff check`, full Python `unittest` suite, Node viewer tests, `wellman check`, and `./project/governance-check.sh` pass with 0 errors.
