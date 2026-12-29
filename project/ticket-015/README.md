# Ticket 015: Add read-only Conversation Atlas bottleneck projection with evidence links for Atlas r6.56

- **ID**: ticket-015
- **Owner**: agent:antigravity
- **Status**: IN_PROGRESS
- **Workflow state**: EDIT
- **Created**: 2026-12-29

## Goal and scope

Implement the read-only Conversation Atlas bottleneck view and Markdown
projection from Atlas r6.56 `COTUTORIAL-BOTTLENECK-REPORT.md` Section D
(`src/bottleneck_projection.py` + `tests/test_bottleneck_projection.py`).

Separates `CONFIRMED_SYMPTOM` from `HYPOTHESIS` and `UNKNOWN`/`HOLD`, enforces
evidence digest bindings on confirmed symptoms, preserves redacted derivative
checksums separately from originals, rejects secrets/host-paths/out-of-scope
repos, and keeps all outputs strictly advisory (`HOLD`).

Authorization: `SESSION_EXECUTION_AUTHORIZATION` (user request to continue
using `cotutorial` for decisions and operations).

## Acceptance criteria

- [ ] AC-01: `src/bottleneck_projection.py` exposes `project_bottleneck_atlas` and `render_bottleneck_markdown` (stdlib-only, deterministic `view_digest`, strict HOLD invariants, derivative lineage separation, secret/host-path/scope checks).
- [ ] AC-02: `tests/test_bottleneck_projection.py` and existing `tests/` suite (plus `node --test tests/viewer_model.test.cjs` and `ruff check` when available) pass with zero failures.
- [ ] AC-03: `./project/governance-check.sh` reports `GOV-PASS` with 0 errors and 0 warnings.

## Tracking boundary

This directory contains the minimal reviewed intent. Optional participant prose
and raw command logs are not required delivery output.
