# Plan: ticket-027

Close `project_journal` `outputSchema` in `operations/dockuri.json` (both `prefixItems` and `items` using closed `view_or_null` and `closed_report` shapes with exact finding keys `code`, `detail`, optional `path`) and add `operations/test_dockuri_closure.py` verifying schema closure and live `HOLD` return-shape parity.
