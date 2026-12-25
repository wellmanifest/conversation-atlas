#!/usr/bin/env python3
"""Validator for wellmanifest.conversation-atlas/view/v1 (at-01)."""

from __future__ import annotations

import json
from datetime import datetime
from pathlib import Path
from typing import Any

from jsonschema import Draft202012Validator

SCHEMA_PATH = (
    Path(__file__).resolve().parents[1] / "schemas/conversation-atlas-view.schema.json"
)


def _parse_iso(ts: str) -> datetime:
    normalized = ts[:-1] + "+00:00" if ts.endswith("Z") else ts
    dt = datetime.fromisoformat(normalized)
    if dt.tzinfo is None:
        raise ValueError(f"timestamp must include timezone: {ts}")
    return dt


def load_strict_json(path: Path) -> dict[str, Any]:
    def unique_object(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
        result: dict[str, Any] = {}
        for key, value in pairs:
            if key in result:
                raise ValueError(f"duplicate JSON key: {key}")
            result[key] = value
        return result

    def reject_constant(token: str) -> Any:
        raise ValueError(f"invalid JSON constant: {token}")

    data = json.loads(
        path.read_text(encoding="utf-8"),
        object_pairs_hook=unique_object,
        parse_constant=reject_constant,
    )
    if not isinstance(data, dict):
        raise ValueError("view document must be a JSON object")
    return data


def validate_view(
    view: dict[str, Any],
    *,
    schema_path: Path = SCHEMA_PATH,
) -> list[dict[str, str]]:
    """Validate linear URT view invariants fail-closed."""
    schema = json.loads(schema_path.read_text(encoding="utf-8"))
    errors = sorted(
        Draft202012Validator(schema).iter_errors(view),
        key=lambda err: list(err.path),
    )
    if errors:
        return [
            {"code": "ATLAS-001", "detail": f"schema violation: {err.message}"}
            for err in errors
        ]

    findings: list[dict[str, str]] = []
    try:
        start = _parse_iso(view["timeline"]["rangeStart"])
        end = _parse_iso(view["timeline"]["rangeEnd"])
        if start >= end:
            findings.append({"code": "ATLAS-002", "detail": "rangeStart must precede rangeEnd"})
    except ValueError as exc:
        findings.append({"code": "ATLAS-002", "detail": str(exc)})

    axes = view["axes"]
    if axes["min"] >= axes["max"]:
        findings.append({"code": "ATLAS-003", "detail": "axes.min must be less than axes.max"})

    legend_ids = [item["id"] for item in view["legend"]]
    if len(legend_ids) != len(set(legend_ids)):
        findings.append({"code": "ATLAS-004", "detail": "duplicate legend item id"})

    for idx, point in enumerate(view["series"]):
        if point["state"] == "missing" and point["value"] is not None:
            findings.append({
                "code": "ATLAS-005",
                "detail": f"series[{idx}]: missing data must use null, never a numeric value",
            })
        elif point["state"] == "observed" and point["value"] is None:
            findings.append({
                "code": "ATLAS-005",
                "detail": f"series[{idx}]: observed point requires a numeric value",
            })
        elif point["value"] is not None and not (axes["min"] <= point["value"] <= axes["max"]):
            findings.append({
                "code": "ATLAS-003",
                "detail": f"series[{idx}]: value outside fixed axis bounds",
            })

    for dim in view["radar"]["dimensions"]:
        if dim["state"] == "missing" and dim["value"] is not None:
            findings.append({
                "code": "ATLAS-005",
                "detail": f"radar dimension {dim['name']!r}: missing data must use null",
            })
        elif dim["state"] == "observed" and dim["value"] is None:
            findings.append({
                "code": "ATLAS-005",
                "detail": f"radar dimension {dim['name']!r}: observed dimension requires a numeric value",
            })

    participant_ids = {p["id"] for p in view["participants"]}
    for ev in view["events"]:
        if ev["participantId"] not in participant_ids:
            findings.append({
                "code": "ATLAS-004",
                "detail": f"event {ev['id']!r} references unknown participant {ev['participantId']!r}",
            })

    return findings
