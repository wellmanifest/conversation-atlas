# Ticket 018: Publish versioned criterion evidence PR-9.json for AT-01

- **ID**: ticket-018
- **Owner**: tom-sapletta-com
- **Status**: IN_PROGRESS
- **Workflow state**: EDIT
- **Created**: 2026-12-29

## Goal and scope

Publish versioned read-only criterion evidence `docs/evidence/PR-9.json` (`wellmanifest.urg/criterion-evidence-record/v1alpha1`) binding both `wellmanifest/conversation-atlas/at-01` criteria (`#primary:3bb2f503d8626146` and `#history-0:16906e0f6278fea1`) to merged PR #3 (`00a739b66ea6fdaa9907ff5d902d9f9d8a54316d`, `PRR_kwDOWgucZ88AAAABhE4Qrg`) and PR #9 (`8b081e2ff61ed6fb95753055d2630bf9d164393f`, `PRR_kwDOWgucZ88AAAABhgPN1Q`), pinning `src/viewer/build.py` and `standard/journal_projection.py` SHA-256 digests without granting execution authority or formal acceptance (`production_gate: HOLD`).

## Acceptance criteria

- [x] AC-01: `docs/evidence/PR-9.json` passes strict duplicate-key JSON, SHA-256 pin, distinct verifier, and `HOLD` flag checks.
- [x] AC-02: Full `tests/` unittest suite (`47` tests) passes with 0 failures.
- [x] AC-03: `./project/governance-check.sh` and `wellman check` pass with 0 errors.

## Tracking boundary

This directory contains the minimal reviewed intent. Optional participant prose
and raw command logs are not required delivery output.
