# Ticket 002: Add S1 linear URT view schema, validator, and fixture tests (at-01)

- **ID**: ticket-002
- **Owner**: unresolved:human
- **Status**: IN_PROGRESS
- **Workflow state**: EDIT
- **Created**: 2026-12-25

## Goal and scope

Scope task `wellmanifest/conversation-atlas/at-01`. Add S1 linear URT view contract
(`schemas/conversation-atlas-view.schema.json`), validator (`standard/atlas_view_check.py`),
fixture (`examples/valid-view.json`), and tests (`tests/test_atlas_view.py`).

## Acceptance criteria

- [x] AC-01: Supports `side_by_side` and `presentation_70_30` layouts, `hour`/`day`/`week`/`month` scales, range, legend, play/pause/slider >= 200 ms, fixed axes, participants, events, and radar.
- [x] AC-02: Missing data must use `value: null, state: "missing"` (never `0`).
- [x] AC-03: Keeps `isEvidence: false` and `executionAuthorized: false`.
- [x] AC-04: Schema check, `unittest`, and `./project/governance-check.sh --actor agent` pass.

## Tracking boundary

This directory contains the minimal reviewed intent. Optional participant prose
and raw command logs are not required delivery output.

<!-- ticket-radar:start -->
## Ticket Radar

Initial planned-scope estimate; advisory only, not execution or merge approval.

| Measure | Initial assessment |
| --- | --- |
| Impact score | 72/100 |
| Complexity | L |
| Estimated effort | 80 min |
| Planning budget | 30 min |
| Split recommended | yes |

Diagnostics: RADAR-ACCEPTANCE-MISSING, RADAR-BUDGET-EXCEEDED.
<!-- ticket-radar:end -->
