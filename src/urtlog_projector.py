#!/usr/bin/env python3
"""Deterministic, fail-closed URTLog-to-Atlas projector (wellmanifest/conversation-atlas at-01)."""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any

STANDARD_DIR = Path(__file__).resolve().parents[1] / "standard"
if str(STANDARD_DIR) not in sys.path:
    sys.path.insert(0, str(STANDARD_DIR))

from atlas_view_check import validate_view

PROJECTION_SCHEMA = "wellmanifest.conversation-atlas/urtlog-projection/v1"
REPORT_SCHEMA = "wellmanifest.conversation-atlas/projection-report/v1"
VIEW_SCHEMA = "wellmanifest.conversation-atlas/view/v1"

SECRET_PATTERNS = (
    re.compile(r"\bsk-[A-Za-z0-9_-]{16,}\b"),
    re.compile(r"\bghp_[A-Za-z0-9]{20,}\b"),
    re.compile(r"\bgho_[A-Za-z0-9]{20,}\b"),
    re.compile(r"\bAKIA[0-9A-Z]{16}\b"),
    re.compile(r"-----BEGIN (?:RSA |EC |OPENSSH )?PRIVATE KEY-----"),
)
EMAIL_RE = re.compile(r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b")
PHONE_RE = re.compile(r"(?<!\w)(?:\+?\d[\d\s\-()]{7,}\d)(?!\w)")

PRIVATE_KEYS = frozenset(
    {
        "rawText",
        "raw_text",
        "transcript",
        "privateNotes",
        "private_notes",
        "password",
        "secret",
        "token",
        "api_key",
        "apiKey",
        "authorization",
    }
)

VALID_TOPIC_STATES = frozenset({"proposed", "next", "active", "stopped", "closed"})
VALID_RECONCILE_STATUSES = frozenset({"HOLD", "REVIEW_UPDATE", "EXACT_MATCH", "LOCAL_ADAPTATION", "UNKNOWN"})
VALID_EVENT_KINDS = frozenset({"history", "decision", "gap", "result"})
INITIAL_CURSOR_SHA = "0" * 64


def _sha256_text(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def _canonical_json(obj: Any) -> str:
    return json.dumps(obj, ensure_ascii=False, sort_keys=True, separators=(",", ":"))


def _parse_ts(value: str) -> datetime:
    normalized = value[:-1] + "+00:00" if value.endswith("Z") else value
    dt = datetime.fromisoformat(normalized)
    if dt.tzinfo is None:
        raise ValueError(f"timestamp must include timezone: {value}")
    return dt.astimezone(timezone.utc)


def _format_utc(dt: datetime) -> str:
    return dt.astimezone(timezone.utc).isoformat(timespec="milliseconds").replace("+00:00", "Z")


def redact_summary(text: str) -> tuple[str, int]:
    """Replace secret literals, emails, and phone numbers with [REDACTED]."""
    redactions = 0
    sanitized = str(text)
    for pattern in SECRET_PATTERNS:
        sanitized, count = pattern.subn("[REDACTED]", sanitized)
        redactions += count
    sanitized, count = EMAIL_RE.subn("[REDACTED]", sanitized)
    redactions += count
    sanitized, count = PHONE_RE.subn("[REDACTED]", sanitized)
    redactions += count
    return sanitized, redactions


def _strip_private_fields(obj: Any) -> tuple[Any, int]:
    if isinstance(obj, dict):
        cleaned: dict[str, Any] = {}
        removed = 0
        for key, value in obj.items():
            if key in PRIVATE_KEYS:
                removed += 1
                continue
            sub_val, sub_removed = _strip_private_fields(value)
            cleaned[key] = sub_val
            removed += sub_removed
        return cleaned, removed
    if isinstance(obj, list):
        items: list[Any] = []
        removed = 0
        for entry in obj:
            sub_val, sub_removed = _strip_private_fields(entry)
            items.append(sub_val)
            removed += sub_removed
        return items, removed
    return obj, 0


def parse_urtlog_jsonl(raw_text: str) -> list[dict[str, Any]]:
    """Parse strict JSONL rejecting duplicate keys and non-standard JSON constants."""

    def unique_object(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
        result: dict[str, Any] = {}
        for key, value in pairs:
            if key in result:
                raise ValueError(f"duplicate JSON key: {key}")
            result[key] = value
        return result

    def reject_constant(token: str) -> Any:
        raise ValueError(f"invalid JSON constant: {token}")

    records: list[dict[str, Any]] = []
    for line_no, raw_line in enumerate(raw_text.splitlines(), 1):
        line = raw_line.strip()
        if not line:
            continue
        parsed = json.loads(
            line,
            object_pairs_hook=unique_object,
            parse_constant=reject_constant,
        )
        if not isinstance(parsed, dict):
            raise ValueError(f"line {line_no}: URTLog record must be a JSON object")
        records.append(parsed)
    return records


def _normalize_event_kind(raw_kind: str) -> str:
    kind = str(raw_kind or "history").strip().lower()
    if kind in VALID_EVENT_KINDS:
        return kind
    if kind in ("stop", "consent_refused", "consent_missing", "stale_revision", "conflict"):
        return "gap"
    return "history"


def _add_participant(participants: dict[str, dict[str, str]], pid: str, role: str) -> None:
    if pid not in participants:
        participants[pid] = {"id": pid, "role": role or "participant"}


def project_urtlog_records(
    records: list[dict[str, Any]],
    *,
    view_id: str,
    layout: str = "presentation_70_30",
    scale: str = "day",
    expected_start_seq: int = 1,
    previous_cursor: dict[str, Any] | None = None,
    can_export: bool = False,
) -> dict[str, Any]:
    """Project URTLog records into a validated, read-only Conversation Atlas view."""
    if not isinstance(expected_start_seq, int) or expected_start_seq < 1:
        raise ValueError("expected_start_seq must be a positive integer")

    authority = {"read": True, "export": bool(can_export), "execute": False}
    hold_reasons: set[str] = set()
    deduplicated_count = 0
    redaction_count = 0

    seen_by_id: dict[str, tuple[int, str]] = {}
    seen_by_seq: dict[int, tuple[str, str]] = {}

    participants: dict[str, dict[str, str]] = {}
    events: list[dict[str, Any]] = []
    series: list[dict[str, Any]] = []
    topics: dict[str, dict[str, Any]] = {}
    topic_revisions: dict[str, int] = {}
    active_decisions: dict[str, list[dict[str, Any]]] = {}
    all_decisions: list[dict[str, Any]] = []
    invalidated_decisions: list[dict[str, Any]] = []
    reconcile_bindings: list[dict[str, Any]] = []

    expected_seq = expected_start_seq
    cursor_sha = INITIAL_CURSOR_SHA
    last_seq = expected_start_seq - 1
    last_event_id = ""

    if previous_cursor is not None:
        prev_seq = previous_cursor.get("lastSeq")
        prev_sha = previous_cursor.get("cursorSha256")
        if not isinstance(prev_seq, int) or not isinstance(prev_sha, str) or len(prev_sha) != 64:
            hold_reasons.add("ATLAS-CURSOR-MISMATCH")
        else:
            last_seq = prev_seq
            last_event_id = str(previous_cursor.get("lastEventId") or "")
            cursor_sha = prev_sha
            expected_seq = prev_seq + 1
            if "expectedCursorSha256" in previous_cursor and previous_cursor["expectedCursorSha256"] != prev_sha:
                hold_reasons.add("ATLAS-CURSOR-MISMATCH")

    accepted_digests: list[str] = []
    timestamps: list[datetime] = []
    synth_counter = 0

    def next_synthetic_id(prefix: str) -> str:
        nonlocal synth_counter
        synth_counter += 1
        return f"{prefix}-{synth_counter:03d}"

    def ensure_system_participant() -> str:
        sid = "system:projector"
        _add_participant(participants, sid, "system")
        return sid

    for idx, raw_record in enumerate(records):
        if not isinstance(raw_record, dict):
            raise ValueError(f"record[{idx}] must be a dict")
        cleaned, stripped = _strip_private_fields(raw_record)
        redaction_count += stripped

        event_id = str(cleaned.get("id") or "").strip()
        seq = cleaned.get("seq")
        raw_ts = str(cleaned.get("timestamp") or "").strip()
        if not event_id:
            raise ValueError(f"record[{idx}] missing non-empty id")
        if not isinstance(seq, int) or isinstance(seq, bool) or seq < 1:
            raise ValueError(f"record[{idx}] seq must be a positive integer")
        if not raw_ts:
            raise ValueError(f"record[{idx}] missing timestamp")

        ts = _parse_ts(raw_ts)
        ts_str = _format_utc(ts)
        payload_sha = _sha256_text(_canonical_json(cleaned))

        # Idempotent replay or conflict check on id/seq.
        id_seen = seen_by_id.get(event_id)
        seq_seen = seen_by_seq.get(seq)

        if id_seen is not None and seq_seen is not None:
            if id_seen == (seq, payload_sha) and seq_seen == (event_id, payload_sha):
                deduplicated_count += 1
                continue
            hold_reasons.add("ATLAS-SEQ-CONFLICT")
            sid = ensure_system_participant()
            timestamps.append(ts)
            events.append(
                {
                    "id": next_synthetic_id("conflict"),
                    "timestamp": ts_str,
                    "kind": "gap",
                    "participantId": sid,
                    "summary": f"Conflict detected for event {event_id} at seq {seq}",
                }
            )
            series.append({"timestamp": ts_str, "value": None, "state": "missing"})
            continue

        if id_seen is not None or seq_seen is not None:
            hold_reasons.add("ATLAS-SEQ-CONFLICT")
            sid = ensure_system_participant()
            timestamps.append(ts)
            events.append(
                {
                    "id": next_synthetic_id("conflict"),
                    "timestamp": ts_str,
                    "kind": "gap",
                    "participantId": sid,
                    "summary": f"Collision detected for event {event_id} at seq {seq}",
                }
            )
            series.append({"timestamp": ts_str, "value": None, "state": "missing"})
            continue

        if previous_cursor is not None and seq <= last_seq:
            hold_reasons.add("ATLAS-CURSOR-MISMATCH")
            sid = ensure_system_participant()
            timestamps.append(ts)
            events.append(
                {
                    "id": next_synthetic_id("cursor-mismatch"),
                    "timestamp": ts_str,
                    "kind": "gap",
                    "participantId": sid,
                    "summary": f"Record {event_id} seq {seq} does not advance cursor seq {last_seq}",
                }
            )
            series.append({"timestamp": ts_str, "value": None, "state": "missing"})
            continue

        # Sequence gap detection (missing != 0).
        if seq > expected_seq:
            hold_reasons.add("ATLAS-SEQ-GAP")
            sid = ensure_system_participant()
            gap_start = expected_seq
            gap_end = seq - 1
            gap_ts = _format_utc(ts - timedelta(milliseconds=1)) if timestamps and ts > min(timestamps) else ts_str
            timestamps.append(_parse_ts(gap_ts))
            events.append(
                {
                    "id": next_synthetic_id("gap"),
                    "timestamp": gap_ts,
                    "kind": "gap",
                    "participantId": sid,
                    "summary": f"Missing sequence range {gap_start}..{gap_end}",
                }
            )
            series.append({"timestamp": gap_ts, "value": None, "state": "missing"})

        # Register accepted record identity and chain cursor.
        seen_by_id[event_id] = (seq, payload_sha)
        seen_by_seq[seq] = (event_id, payload_sha)
        cursor_sha = _sha256_text(f"{cursor_sha}:{event_id}:{seq}:{payload_sha}")
        last_seq = seq
        last_event_id = event_id
        expected_seq = seq + 1
        accepted_digests.append(payload_sha)

        participant_id = str(cleaned.get("participantId") or "system:unknown").strip() or "system:unknown"
        participant_role = str(cleaned.get("role") or "participant").strip() or "participant"
        _add_participant(participants, participant_id, participant_role)

        raw_summary = str(cleaned.get("summary") or f"Event {event_id}")
        summary, summary_redactions = redact_summary(raw_summary)
        redaction_count += summary_redactions

        raw_kind = str(cleaned.get("kind") or "history").strip().lower()
        action = str(cleaned.get("action") or "").strip().upper()
        consent = str(cleaned.get("consent") or "").strip().lower()
        topic_id = str(cleaned.get("topicId") or "").strip()
        topic_rev = cleaned.get("topicRevision")
        requested_state = str(cleaned.get("topicState") or "").strip().lower()

        emitted_kind = _normalize_event_kind(raw_kind)
        block_topic_mutation = False

        # Topic revision checks.
        if topic_id and isinstance(topic_rev, int) and not isinstance(topic_rev, bool):
            current_rev = topic_revisions.get(topic_id, 0)
            if current_rev and topic_rev < current_rev:
                hold_reasons.add("ATLAS-STALE-REVISION")
                block_topic_mutation = True
                emitted_kind = "gap"
                summary = f"Stale revision {topic_rev} < {current_rev} for topic {topic_id}: {summary}"
            elif current_rev and topic_rev > current_rev:
                prior = active_decisions.pop(topic_id, [])
                for dec in prior:
                    invalidated_decisions.append(
                        {
                            **dec,
                            "status": "invalidated",
                            "invalidatedByEventId": event_id,
                            "supersededByRevision": topic_rev,
                        }
                    )
                topic_revisions[topic_id] = topic_rev
            elif not current_rev:
                topic_revisions[topic_id] = topic_rev

        # Consent gate.
        if consent in ("missing", "refused"):
            hold_reasons.add("ATLAS-CONSENT-REQUIRED")
            emitted_kind = "gap"
            if requested_state == "active":
                block_topic_mutation = True

        # STOP gate.
        if action == "STOP" or raw_kind == "stop":
            hold_reasons.add("ATLAS-STOP-ACTIVE")
            if topic_id:
                topic_entry = topics.setdefault(
                    topic_id,
                    {"topicId": topic_id, "revision": topic_revisions.get(topic_id, 1), "state": "stopped"},
                )
                topic_entry["state"] = "stopped"
                topic_entry["revision"] = topic_revisions.get(topic_id, topic_entry["revision"])
            block_topic_mutation = True

        # Topic state transitions.
        if topic_id and not block_topic_mutation:
            topic_entry = topics.setdefault(
                topic_id,
                {"topicId": topic_id, "revision": topic_revisions.get(topic_id, 1), "state": "proposed"},
            )
            topic_entry["revision"] = topic_revisions.get(topic_id, topic_entry["revision"])
            if requested_state in VALID_TOPIC_STATES:
                topic_entry["state"] = requested_state

        # Track decisions.
        if emitted_kind == "decision" and not block_topic_mutation:
            decision_rec = {
                "eventId": event_id,
                "seq": seq,
                "topicId": topic_id or None,
                "topicRevision": topic_revisions.get(topic_id) if topic_id else None,
                "participantId": participant_id,
                "summary": summary,
                "status": "active",
            }
            all_decisions.append(decision_rec)
            if topic_id:
                active_decisions.setdefault(topic_id, []).append(decision_rec)

        # Proposal Reconcile link.
        ticket_ref = str(cleaned.get("ticketRef") or "").strip()
        reconcile_status = str(cleaned.get("reconcileStatus") or "").strip().upper()
        if ticket_ref or reconcile_status:
            status_norm = reconcile_status if reconcile_status in VALID_RECONCILE_STATUSES else "UNKNOWN"
            reconcile_bindings.append(
                {
                    "eventId": event_id,
                    "ticketRef": ticket_ref or None,
                    "reconcileStatus": status_norm,
                }
            )

        timestamps.append(ts)
        events.append(
            {
                "id": event_id,
                "timestamp": ts_str,
                "kind": emitted_kind,
                "participantId": participant_id,
                "summary": summary,
            }
        )

        # Series point (never convert missing measurements to 0).
        if "progress" in cleaned:
            progress = cleaned["progress"]
            if progress is None:
                series.append({"timestamp": ts_str, "value": None, "state": "missing"})
            elif isinstance(progress, (int, float)) and not isinstance(progress, bool):
                clamped = float(progress)
                if 0.0 <= clamped <= 100.0:
                    series.append({"timestamp": ts_str, "value": clamped, "state": "observed"})
                else:
                    raise ValueError(f"record[{idx}] progress out of fixed axis bounds [0, 100]: {progress}")
            else:
                raise ValueError(f"record[{idx}] progress must be numeric or null")

    if not timestamps:
        now_placeholder = datetime(2026, 12, 29, 0, 0, tzinfo=timezone.utc)
        timestamps.append(now_placeholder)

    range_start_dt = min(timestamps)
    range_end_dt = max(timestamps)
    if range_end_dt <= range_start_dt:
        range_end_dt = range_start_dt + timedelta(minutes=1)

    if not participants:
        ensure_system_participant()

    if not series:
        series.append({"timestamp": _format_utc(range_start_dt), "value": None, "state": "missing"})

    observed_count = sum(1 for pt in series if pt["state"] == "observed")
    missing_count = sum(1 for pt in series if pt["state"] == "missing")
    total_points = observed_count + missing_count
    completeness_pct: float | None = round((observed_count / total_points) * 100.0, 2) if total_points else None
    has_missing = missing_count > 0 or bool(hold_reasons)

    radar_dimensions = [
        {
            "name": "completeness",
            "value": completeness_pct,
            "state": "observed" if completeness_pct is not None else "missing",
        },
        {
            "name": "decisions",
            "value": float(min(len(all_decisions) * 25, 100)) if all_decisions else None,
            "state": "observed" if all_decisions else "missing",
        },
        {
            "name": "gaps",
            "value": float(min(sum(1 for ev in events if ev["kind"] == "gap") * 25, 100)) if has_missing else 0.0,
            "state": "observed",
        },
    ]

    view: dict[str, Any] = {
        "schema": VIEW_SCHEMA,
        "viewId": view_id,
        "layout": layout,
        "timeline": {
            "linearUrt": True,
            "scale": scale,
            "rangeStart": _format_utc(range_start_dt),
            "rangeEnd": _format_utc(range_end_dt),
            "playback": {
                "playing": False,
                "sliderMs": 200,
                "minSliderMs": 200,
            },
        },
        "axes": {
            "fixed": True,
            "min": 0,
            "max": 100,
            "unit": "%",
        },
        "legend": [
            {"id": "history", "label": "History", "kind": "history"},
            {"id": "decision", "label": "Decision", "kind": "decision"},
            {"id": "gap", "label": "Gap", "kind": "gap"},
            {"id": "result", "label": "Result", "kind": "result"},
        ],
        "participants": list(participants.values()),
        "series": series,
        "events": events,
        "radar": {
            "fixedScale": True,
            "dimensions": radar_dimensions,
        },
        "isEvidence": False,
        "executionAuthorized": False,
    }

    findings = validate_view(view)
    if findings:
        raise ValueError("; ".join(f"{item['code']}: {item['detail']}" for item in findings))

    view_sha256 = _sha256_text(_canonical_json(view))
    journal_sha256 = _sha256_text(_canonical_json(accepted_digests))
    sorted_holds = sorted(hold_reasons)

    return {
        "schema": PROJECTION_SCHEMA,
        "view": view,
        "viewSha256": view_sha256,
        "journalSha256": journal_sha256,
        "cursor": {
            "lastSeq": last_seq,
            "lastEventId": last_event_id,
            "cursorSha256": cursor_sha,
        },
        "hold": bool(sorted_holds),
        "holdReasons": sorted_holds,
        "deduplicatedCount": deduplicated_count,
        "redactionCount": redaction_count,
        "topics": [topics[tid] for tid in sorted(topics)],
        "decisions": all_decisions,
        "invalidatedDecisions": invalidated_decisions,
        "reconcileBindings": reconcile_bindings,
        "authority": authority,
    }


def build_view_report_parity(projection: dict[str, Any]) -> dict[str, Any]:
    """Emit a summary report matching the projected view byte-for-byte on counters and digests."""
    view = projection["view"]
    events = view["events"]
    series = view["series"]
    counts_by_kind: dict[str, int] = {k: 0 for k in sorted(VALID_EVENT_KINDS)}
    for ev in events:
        counts_by_kind[ev["kind"]] = counts_by_kind.get(ev["kind"], 0) + 1
    return {
        "schema": REPORT_SCHEMA,
        "viewId": view["viewId"],
        "viewSha256": projection["viewSha256"],
        "eventCount": len(events),
        "eventCountsByKind": counts_by_kind,
        "participantIds": [p["id"] for p in view["participants"]],
        "observedSeriesCount": sum(1 for pt in series if pt["state"] == "observed"),
        "missingSeriesCount": sum(1 for pt in series if pt["state"] == "missing"),
        "hold": projection["hold"],
        "holdReasons": list(projection["holdReasons"]),
        "cursor": dict(projection["cursor"]),
        "redactionCount": projection["redactionCount"],
        "isEvidence": False,
        "executionAuthorized": False,
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Project sanitized URTLog JSONL into a Conversation Atlas view.")
    parser.add_argument("input", type=Path, help="Input URTLog JSONL path")
    parser.add_argument("--view-id", required=True, help="Output viewId")
    parser.add_argument("--view-out", type=Path, required=True, help="Destination path for the Atlas view JSON")
    parser.add_argument("--report-out", type=Path, help="Optional destination path for the parity report JSON")
    parser.add_argument("--layout", default="presentation_70_30", choices=("side_by_side", "presentation_70_30"))
    parser.add_argument("--scale", default="day", choices=("hour", "day", "week", "month"))
    parser.add_argument("--allow-export", action="store_true", help="Explicitly authorize writing report/export output")
    args = parser.parse_args(argv)

    if args.report_out is not None and not args.allow_export:
        print("error: writing --report-out requires explicit --allow-export authority", file=sys.stderr)
        return 2

    try:
        records = parse_urtlog_jsonl(args.input.read_text(encoding="utf-8"))
        projection = project_urtlog_records(
            records,
            view_id=args.view_id,
            layout=args.layout,
            scale=args.scale,
            can_export=bool(args.allow_export),
        )
        args.view_out.write_text(
            json.dumps(projection["view"], ensure_ascii=False, indent=2) + "\n",
            encoding="utf-8",
            newline="\n",
        )
        if args.report_out is not None:
            report = build_view_report_parity(projection)
            args.report_out.write_text(
                json.dumps(report, ensure_ascii=False, indent=2) + "\n",
                encoding="utf-8",
                newline="\n",
            )
    except (OSError, ValueError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
