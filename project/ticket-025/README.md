# Ticket 025: Reject conflicting provenance on duplicate InterSystem artifact inputs (PLF-26116)

- **ID**: ticket-025
- **Owner**: agent:codex (implementation)
- **Status**: IN_PROGRESS
- **Workflow state**: VALIDATION
- **Created**: 2026-12-29

## Goal and scope

PLF-26116, SESSION_EXECUTION_AUTHORIZATION, 2026-12-29. A local comparison of
two README previews revealed an order-dependent metadata conflict on #24.
Restrict the repair to the existing InterSystem qualifier and its unit tests.
Reject mismatched provenance on otherwise identical artifacts. Keep unrelated
entries, the current result schema and all advisory-only authority limits.
No import, export or execution of document content.

On 2026-12-29 the owner authorized this change for protected review and
merge into `main`. The independent Validator must approve the exact head.
The request excludes releases and deployment.

## Acceptance criteria

- [x] AC-01: Conflicting visibility, license, source, approval or baseline yields HOLD and omits the disputed row in every input order.
- [x] AC-02: Equivalent normalized inputs still deduplicate and distinct repositories keep separate scope.
- [x] AC-03: Verify unchanged clean outputs on the pinned Registry example and both private README previews.

## Local validation

The six metadata subcases failed on the original code. A second regression
covers overlapping claims on two paths. Across 24 permutations the full
report went from six distinct results to one HOLD with no disputed rows.
The 63-test project suite passed on Python 3.11 with no skips. All three
sealed comparison sets (8 Registry inputs, 2 previews, and both together)
retained the original report and Markdown bytes.

## Tracking boundary

This directory contains the minimal reviewed intent. Optional participant prose
and raw command logs are not required delivery output.

<!-- ticket-radar:start -->
## Ticket Radar

Initial planned-scope estimate; advisory only, not execution or merge approval.

| Measure | Initial assessment |
| --- | --- |
| Impact score | 52/100 |
| Complexity | M |
| Estimated effort | 51 min |
| Planning budget | 30 min |
| Split recommended | yes |

Diagnostics: RADAR-ACCEPTANCE-MISSING, RADAR-BUDGET-EXCEEDED.
<!-- ticket-radar:end -->
