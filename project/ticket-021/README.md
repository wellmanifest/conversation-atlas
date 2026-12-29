# Ticket 021: Add read-only multi-repo same-path distinct-byte and deterministic render projection for Atlas r6.59

- **ID**: ticket-021
- **Owner**: agent:antigravity
- **Status**: IN_PROGRESS
- **Workflow state**: EDIT
- **Created**: 2026-12-29
- **Authorization**: SESSION_EXECUTION_AUTHORIZATION

## Goal and scope

Add standalone pure-stdlib module `src/intersystem_artifact_projection.py` and unit tests `tests/test_intersystem_artifact_projection.py` addressing Atlas r6.59 item 5 (Registry/InterSystem): qualify two-repository same-path distinct-byte artifacts without false collision, enforce repo-scoped ID/path uniqueness, reject unapproved static inputs, digest mismatches, and path traversal, verify permutation-invariant deterministic Markdown rendering, and scan for secrets, host path leaks, and Luhn-valid PANs.

All outputs remain strictly advisory and non-authoritative (`authority: "advisory_only"`, `grants_execution_authority: false`, `auto_publish: false`, `auto_import: false`, `acceptance_granted: false`, `production_gate: "HOLD"`).

## Acceptance criteria

- [x] AC-01: `src/intersystem_artifact_projection.py` implements `project_intersystem_artifacts(...)` and `render_intersystem_markdown(...)` with fail-closed findings and HOLD invariants.
- [x] AC-02: `tests/test_intersystem_artifact_projection.py` covers distinct-repo same-path qualification, permutation determinism, dedupe, repo-scoped collisions, unapproved inputs, digest mismatches, traversal, and leakage scans.
- [x] AC-03: `ruff`, Python `unittest` suite, Node `viewer_model.test.cjs`, `wellman check`, and `./project/governance-check.sh` report `GOV-PASS`.

## Tracking boundary

This directory contains the minimal reviewed intent. Optional participant prose
and raw command logs are not required delivery output.
