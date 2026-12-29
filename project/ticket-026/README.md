# Ticket 026: Describe InterSystem item fields for lossless API mapping (PLF-26116)

- **ID**: ticket-026
- **Owner**: agent:codex (implementation)
- **Status**: IN_PROGRESS
- **Workflow state**: VALIDATION
- **Created**: 2026-12-29

## Goal and scope

PLF-26116, SESSION_EXECUTION_AUTHORIZATION, 2026-12-29. API mapping rejects
the first nested property of the request and of each response array on #24.
Name those fields in the existing pure v1 operation. Preserve the accepted
value space, owner, URI, runtime and authority flags.
No service calls, imports from data or activation.

On 2026-12-29 the owner authorized this change for protected review and
merge into `main`. The independent Validator must approve the exact head.
The request excludes releases and deployment.

## Acceptance criteria

- [x] AC-01: Match the native request and output keys without losing rejection diagnostics.
- [x] AC-02: Verify a lossless request and response, existing tests and governance checks.

## Local validation

On the base, three item declarations fail field discovery. With the new
annotations, both transport tests and the existing 59 tests pass without skips.
Pinned APIFit source preserved seven requests and fourteen native responses.
A controlled CoTutorial preview rejected the old mapping and accepted only
a plan with the revised one. No operation was dispatched. The installed
APIFit distribution lacks uribus and still blocks both previews.

## Tracking boundary

This directory contains the minimal reviewed intent. Optional participant prose
and raw command logs are not required delivery output.

<!-- ticket-radar:start -->
## Ticket Radar

Initial planned-scope estimate; advisory only, not execution or merge approval.

| Measure | Initial assessment |
| --- | --- |
| Impact score | 56/100 |
| Complexity | M |
| Estimated effort | 47 min |
| Planning budget | 30 min |
| Split recommended | yes |

Diagnostics: RADAR-ACCEPTANCE-MISSING, RADAR-BUDGET-EXCEEDED.
<!-- ticket-radar:end -->
