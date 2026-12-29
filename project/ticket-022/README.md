# Ticket 022: Register project_intersystem_artifacts in Conversation Atlas DockURI manifest

- **ID**: ticket-022
- **Owner**: agent:antigravity
- **Status**: IN_PROGRESS
- **Workflow state**: EDIT
- **Created**: 2026-12-29
- **Authorization**: SESSION_EXECUTION_AUTHORIZATION

## Goal and scope

Register `src/intersystem_artifact_projection.py:project_intersystem_artifacts` (PR #21) in `operations/dockuri.json` as the 6th pure read-only catalog operation (`proc://wellmanifest-conversation-atlas/project-intersystem-artifacts/v1`) with closed schemas and HOLD invariants.

No files under `tests/*` or `src/*` are modified because `tests/**` belongs to `application` in this repository.

## Acceptance criteria

- [x] AC-01: `operations/dockuri.json` registers `proc://wellmanifest-conversation-atlas/project-intersystem-artifacts/v1` with closed schemas and HOLD constants.
- [x] AC-02: `test_projector_parity_and_dockuri.py`, Draft202012Validator smoke check, full Python tests, and Node tests pass.
- [x] AC-03: `wellman check` and `./project/governance-check.sh` report `GOV-PASS`.

## Tracking boundary

This directory contains the minimal reviewed intent. Optional participant prose
and raw command logs are not required delivery output.
