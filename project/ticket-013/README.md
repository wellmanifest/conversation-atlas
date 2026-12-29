# Ticket 013: Unify shared secret/PII redaction core and allow-export gate across PR #8 and PR #9 projectors

- **ID**: ticket-013
- **Workstream**: application
- **Status**: IN_PROGRESS
- **Workflow state**: EDIT
- **Created**: 2026-12-29

## Goal and scope

Close the redaction and CLI export-gate divergence between PR `#8`
(`src/urtlog_projector.py`) and PR `#9` (`standard/journal_projection.py`)
without introducing a third projector:

1. Extract pure-stdlib `standard/redaction_core.py` exporting
   `SECRET_PATTERNS`, `EMAIL_RE`, `PHONE_RE`, `SECRET_PII_PATTERNS`,
   `contains_secret_or_pii(text)`, and `redact_summary(text)` with a
   date-safe phone regex covering `sk-`, `ghp_`, `gho_`, `github_pat_`,
   `AKIA`, `Bearer`, PEM private key headers, email addresses, and phone numbers.
2. Wire `standard/redaction_core.py` into both `src/urtlog_projector.py`
   (masking into `[REDACTED]`, preserving existing exported names) and
   `standard/journal_projection.py` (fail-closed `ATLAS-PROJ-REDACTION`).
3. Add `--allow-export` to `standard/journal_projection.py` CLI and refuse
   to write `--report-out` when `exportAllowed` is false without `--allow-export`.
4. Update `tests/test_projector_parity_and_dockuri.py` and
   `tests/test_journal_projection.py` to cover symmetric redaction, ISO timestamp
   preservation, and `--report-out` / `--allow-export` CLI gating.

## Non-goals

- Do not create a third projector.
- Do not change output schemas (`projection-report/v1`, `view/v1`), synthetic
  gap behavior, or `viewSha256` digest formatting in this ticket.
- Do not add runtime dependencies or modify `operations/dockuri.json`.
- Keep `executionAuthorized: false` and `isEvidence: false`.

## Acceptance criteria

- [ ] AC-01: Both projectors enforce symmetric protection for `github_pat_`, `Bearer`, and `+48 501 234 567` via `standard/redaction_core.py` without false-positiving on ISO timestamps.
- [ ] AC-02: `standard/journal_projection.py` CLI refuses `--report-out` when `exportAllowed` is false without `--allow-export` (`rc=1`, `ATLAS-PROJ-AUTH`, file absent) and succeeds when `--allow-export` is supplied.
- [ ] AC-03: Unit tests (`unittest`), viewer tests (`node --test`), `ruff check`, `./project/governance-check.sh`, and `wellman check` all pass cleanly.
