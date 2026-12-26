# Ticket 003: Show the conversation view in a browser (at-01)

- **ID**: ticket-003
- **Owner**: unresolved:human
- **Status**: IN_PROGRESS
- **Workflow state**: EDIT
- **Created**: 2026-12-26

## Goal and scope

Scope task `wellmanifest/conversation-atlas/at-01`. The contract from ticket-002 had no picture.
This ticket adds the browser view that reads it. The owner asked for the open Atlas tasks to be
carried out (SESSION_EXECUTION_AUTHORIZATION, 2026-12-26).

## Acceptance criteria

- [x] AC-01: Both layouts, four scales, range selection, legend, play, pause and a 200 ms step work in a real browser.
- [x] AC-02: The value axis stays fixed, and a missing value is never drawn or written as 0.
- [x] AC-03: An incomplete record is marked, and text from the document never runs as code.
- [ ] AC-04: Readers understand the state faster. Not measured; it needs people.

## Tracking boundary

This directory contains the minimal reviewed intent. Optional participant prose
and raw command logs are not required delivery output.

<!-- ticket-radar:start -->
## Ticket Radar

Initial planned-scope estimate; advisory only, not execution or merge approval.

| Measure | Initial assessment |
| --- | --- |
| Impact score | 60/100 |
| Complexity | L |
| Estimated effort | 65 min |
| Planning budget | 30 min |
| Split recommended | yes |

Diagnostics: RADAR-ACCEPTANCE-MISSING, RADAR-BUDGET-EXCEEDED.
<!-- ticket-radar:end -->
