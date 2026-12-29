# Ticket 017: Register project_bottleneck_atlas in Conversation Atlas DockURI manifest

- **ID**: ticket-017
- **Owner**: agent:antigravity
- **Status**: IN_PROGRESS
- **Workflow state**: EDIT
- **Created**: 2026-12-29
- **Authorization**: `SESSION_EXECUTION_AUTHORIZATION` (user requested continuing Atlas r6.57 deliverables with `cotutorial` for decisions and operations)

## Goal and scope

Register `src/bottleneck_projection.py:project_bottleneck_atlas` (merged in PR #15) in
`operations/dockuri.json` as the 5th pure catalog operation
(`proc://wellmanifest-conversation-atlas/project-bottleneck-atlas/v1`).

## Acceptance criteria

- [x] AC-01: `operations/dockuri.json` exposes `project_bottleneck_atlas` with closed Draft202012 schemas and HOLD constants, verified by `tests/test_projector_parity_and_dockuri.py` (prepared in PR #16).
- [x] AC-02: Full Python `unittest` suite, Node viewer tests, `wellman check`, and `./project/governance-check.sh` pass with 0 errors.
