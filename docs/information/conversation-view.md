---
{
  "schema": "wellmanifest.docs/document/v1",
  "id": "conversation-view",
  "kind": "information",
  "version": 1,
  "title": "Conversation view in a browser",
  "status": "implemented",
  "owner": "wellmanifest/conversation-atlas",
  "scope": "repository",
  "created": "2026-12-26",
  "updated": "2026-12-26",
  "review_after": "2027-03-26",
  "source_revision": "cb738aa15dddbcf963e836a34df77ba85fec9b64",
  "affected_repositories": [
    "wellmanifest/conversation-atlas"
  ],
  "evidence": [
    "repo://wellmanifest/conversation-atlas/src/viewer/build.py",
    "repo://wellmanifest/conversation-atlas/tests/test_viewer.py"
  ]
}
---

# Conversation view in a browser

<!-- docs:section purpose -->
## Purpose

The view shows how a conversation developed: what was decided, what came out and what is still open.
It reads one JSON document that follows `schemas/conversation-atlas-view.schema.json`.

<!-- docs:section scope -->
## Scope

This page covers the builder and the page in `src/viewer`. The data format belongs to the schema and to `standard/atlas_view_check.py`.

<!-- docs:section evidence -->
## Evidence

`tests/test_viewer.py` checks the builder and drives the page in Chrome. `tests/viewer_model.test.cjs` checks the time rules.
Run both with `python3 -m unittest discover -s tests`. Without Node, or without Playwright and Chrome, the matching tests are reported as skipped.

<!-- docs:section content -->
## Content

Build the page and open it. It is one file, works offline and loads nothing from the network.

```bash
python3 src/viewer/build.py examples/project-week.json view.html
```

The builder needs Python 3.11 or newer and `jsonschema`. The example is synthetic.

- **Layout:** side by side (50/50), or presentation (70/30). A narrow screen gets one column.
- **Scale:** hour, day, week or month sets the grid lines. With a small unit, the window narrows to at most 24 of them. Time runs evenly, in UTC.
- **Range:** two date fields choose the visible part. The value axis never changes.
- **Playback:** one step every 200 ms, or slower when the document says so. One pass through the window takes 100 steps. The slider or a click on the chart moves to any moment.
- **Legend:** each kind has its own shape and colour. A click hides or shows the kind on the timeline.
- **State:** the last measurement, the number of entries of each kind and the newest one, at the chosen moment.
- **Radar:** the values of the whole range, on the same scale as the value axis. The document has no radar history, so the radar does not move with the playback.

A missing value is a hatched area with the words "no data". The line breaks there, and the state shows "no data" instead of a number.
The page says "Incomplete record" when a value is missing or when the last entry is earlier than the end of the range.

The builder refuses a document that breaks the contract, has an entry outside the range, or has a radar value outside the scale.
Otherwise such an entry would disappear without a word.

<!-- docs:section limitations -->
## Limitations

- The picture is not evidence and authorizes no work. The builder checks the form of the document, not whether the entries are true.
- Nothing here creates a view document from a real conversation or a signed journal yet.
- Nobody has measured whether readers understand the state faster with this view.

<!-- docs:section next_actions -->
## Next actions

- Create a view document from a signed urtlog journal, so that the entries can be traced to their source.
- Measure with real readers whether they understand the state faster.
