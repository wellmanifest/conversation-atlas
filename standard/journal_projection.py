"""Deterministic, fail-closed journal-to-Conversation-Atlas projector (at-01)."""

from __future__ import annotations

import argparse
import hashlib
import json
import math
import re
import sys
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any

_STD_DIR = str(Path(__file__).resolve().parent)
if _STD_DIR not in sys.path:
    sys.path.insert(0, _STD_DIR)

from atlas_view_check import SCHEMA_PATH, load_strict_json, validate_view
from redaction_core import contains_secret_or_pii

JOURNAL_SCHEMA = "wellmanifest.conversation-atlas/journal-input/v1"
REPORT_SCHEMA = "wellmanifest.conversation-atlas/projection-report/v1"
VIEW_SCHEMA = "wellmanifest.conversation-atlas/view/v1"

VALID_LAYOUTS = {"side_by_side", "presentation_70_30"}
VALID_SCALES = {"hour", "day", "week", "month"}
VALID_KINDS = {"history", "decision", "gap", "result"}
VALID_QUEUES = {"proposed", "next", "active", "closed"}
VALID_CONSENT = {"granted", "missing", "refused", "not_required"}
VALID_CONTROL = {"NONE", "STOP"}

JOURNAL_REQUIRED_KEYS = {
    "schema",
    "journalId",
    "viewId",
    "layout",
    "scale",
    "readAuthorized",
    "exportAuthorized",
    "anonymized",
    "axes",
    "events",
}
JOURNAL_ALLOWED_KEYS = JOURNAL_REQUIRED_KEYS | {
    "rangeStart",
    "rangeEnd",
    "sliderMs",
    "radarDimensions",
}
AXES_KEYS = {"min", "max", "unit"}
EVENT_REQUIRED_KEYS = {
    "id",
    "seq",
    "timestamp",
    "topicId",
    "topicRevision",
    "kind",
    "participantId",
    "participantRole",
    "summary",
}
EVENT_ALLOWED_KEYS = EVENT_REQUIRED_KEYS | {
    "queue",
    "consentState",
    "control",
    "ticketId",
    "proposalStatus",
    "evidenceRef",
    "metricValue",
    "radarScores",
}
CHECKPOINT_REQUIRED_KEYS = {"lastSeq", "sourceSha256"}
CHECKPOINT_ALLOWED_KEYS = CHECKPOINT_REQUIRED_KEYS | {
    "prefixEventsSha256",
    "viewSha256",
    "eventCount",
}

DENIED_KEY_MARKERS = {
    "rawtranscript",
    "rawmessage",
    "rawtext",
    "messages",
    "transcript",
    "privatenote",
    "email",
    "phone",
    "password",
    "token",
    "apikey",
    "secret",
    "authorization",
    "cookie",
}

SHA256_RE = re.compile(r"\Asha256:[a-f0-9]{64}\Z")

DEFAULT_LEGEND = [
    {"id": "leg-history", "label": "History", "kind": "history"},
    {"id": "leg-decision", "label": "Decisions", "kind": "decision"},
    {"id": "leg-gap", "label": "Open gaps", "kind": "gap"},
    {"id": "leg-result", "label": "Verified results", "kind": "result"},
]
DEFAULT_RADAR_DIMENSIONS = ["scope", "uncertainty"]


def _canonical_json(value: Any) -> str:
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"))


def _sha256(value: Any) -> str:
    return "sha256:" + hashlib.sha256(_canonical_json(value).encode("utf-8")).hexdigest()


def _is_finite_number(value: Any) -> bool:
    if isinstance(value, bool):
        return False
    return isinstance(value, (int, float)) and math.isfinite(float(value))


def _is_non_negative_int(value: Any) -> bool:
    return type(value) is int and value >= 0


def _is_positive_int(value: Any) -> bool:
    return type(value) is int and value >= 1


def _is_non_empty_str(value: Any) -> bool:
    return isinstance(value, str) and bool(value.strip())


def _parse_rfc3339(ts: Any) -> datetime:
    if not isinstance(ts, str) or not ts.strip():
        raise ValueError("timestamp must be a non-empty RFC3339 string")
    normalized = ts[:-1] + "+00:00" if ts.endswith(("Z", "z")) else ts
    dt = datetime.fromisoformat(normalized)
    if dt.tzinfo is None:
        raise ValueError(f"timestamp must include timezone: {ts}")
    return dt


def _utc_iso(dt: datetime) -> str:
    return dt.astimezone(UTC).isoformat().replace("+00:00", "Z")


def _finding(code: str, detail: str, path: str = "") -> dict[str, str]:
    item = {"code": code, "detail": detail}
    if path:
        item["path"] = path
    return item


def _scan_sensitive(value: Any, path: str, findings: list[dict[str, str]]) -> None:
    if isinstance(value, dict):
        for key, nested in value.items():
            norm_key = re.sub(r"[^a-z0-9]", "", str(key).lower())
            cur_path = f"{path}/{key}"
            if any(marker in norm_key for marker in DENIED_KEY_MARKERS):
                findings.append(
                    _finding("ATLAS-PROJ-REDACTION", f"denied field key: {key}", cur_path)
                )
            _scan_sensitive(nested, cur_path, findings)
    elif isinstance(value, list):
        for idx, item in enumerate(value):
            _scan_sensitive(item, f"{path}/{idx}", findings)
    elif isinstance(value, str) and contains_secret_or_pii(value):
        findings.append(
            _finding("ATLAS-PROJ-REDACTION", "secret or PII pattern detected", path)
        )


def _base_report(
    *,
    status: str,
    findings: list[dict[str, str]],
    journal_id: str | None = None,
    view_id: str | None = None,
    export_allowed: bool = False,
    source_sha256: str | None = None,
    view_sha256: str | None = None,
    exported_sha256: str | None = None,
    deduped_event_count: int = 0,
    stopped: bool = False,
    stop_event_id: str | None = None,
    active_decisions: list[dict[str, Any]] | None = None,
    superseded_decisions: list[dict[str, Any]] | None = None,
    blocked_decisions: list[dict[str, Any]] | None = None,
    stale_revision_events: list[str] | None = None,
    results: list[dict[str, Any]] | None = None,
    gaps: list[dict[str, Any]] | None = None,
    unknowns: list[dict[str, Any]] | None = None,
    proposal_links: list[dict[str, Any]] | None = None,
    resume_checkpoint: dict[str, Any] | None = None,
    parity: dict[str, Any] | None = None,
) -> dict[str, Any]:
    return {
        "schema": REPORT_SCHEMA,
        "status": status,
        "journalId": journal_id,
        "viewId": view_id,
        "executionAuthorized": False,
        "isEvidence": False,
        "exportAllowed": export_allowed,
        "sourceSha256": source_sha256,
        "viewSha256": view_sha256,
        "exportedSha256": exported_sha256,
        "dedupedEventCount": deduped_event_count,
        "stopped": stopped,
        "stopEventId": stop_event_id,
        "activeDecisions": active_decisions or [],
        "supersededDecisions": superseded_decisions or [],
        "blockedDecisions": blocked_decisions or [],
        "staleRevisionEvents": stale_revision_events or [],
        "results": results or [],
        "gaps": gaps or [],
        "unknowns": unknowns or [],
        "proposalLinks": proposal_links or [],
        "resumeCheckpoint": resume_checkpoint,
        "parity": parity or {
            "viewEventCount": 0,
            "projectedUniqueEventCount": 0,
            "viewParticipantCount": 0,
            "viewSeriesCount": 0,
            "viewValid": False,
            "parityOk": False,
        },
        "findings": findings,
    }


def _validate_event(
    event: Any,
    idx: int,
    findings: list[dict[str, str]],
) -> tuple[dict[str, Any], datetime] | None:
    path = f"/events/{idx}"
    if not isinstance(event, dict):
        findings.append(_finding("ATLAS-PROJ-SCHEMA", "event must be an object", path))
        return None
    missing = sorted(EVENT_REQUIRED_KEYS - set(event))
    unknown = sorted(set(event) - EVENT_ALLOWED_KEYS)
    if missing:
        findings.append(
            _finding("ATLAS-PROJ-SCHEMA", f"missing event fields: {', '.join(missing)}", path)
        )
    if unknown:
        findings.append(
            _finding("ATLAS-PROJ-SCHEMA", f"unknown event fields: {', '.join(unknown)}", path)
        )
    if missing or unknown:
        return None
    for field in ("id", "topicId", "participantId", "participantRole", "summary"):
        if not _is_non_empty_str(event.get(field)):
            findings.append(
                _finding("ATLAS-PROJ-SCHEMA", f"{field} must be a non-empty string", path)
            )
            return None
    if not _is_positive_int(event.get("seq")):
        findings.append(_finding("ATLAS-PROJ-SCHEMA", "seq must be a positive integer", path))
        return None
    if not _is_positive_int(event.get("topicRevision")):
        findings.append(
            _finding("ATLAS-PROJ-SCHEMA", "topicRevision must be a positive integer", path)
        )
        return None
    if event.get("kind") not in VALID_KINDS:
        findings.append(_finding("ATLAS-PROJ-SCHEMA", f"invalid kind: {event.get('kind')}", path))
        return None
    try:
        ts = _parse_rfc3339(event.get("timestamp"))
    except ValueError as exc:
        findings.append(_finding("ATLAS-PROJ-SCHEMA", str(exc), f"{path}/timestamp"))
        return None
    if "queue" in event and event["queue"] not in VALID_QUEUES:
        findings.append(_finding("ATLAS-PROJ-SCHEMA", f"invalid queue: {event['queue']}", path))
        return None
    if "consentState" in event and event["consentState"] not in VALID_CONSENT:
        findings.append(
            _finding("ATLAS-PROJ-SCHEMA", f"invalid consentState: {event['consentState']}", path)
        )
        return None
    if "control" in event and event["control"] not in VALID_CONTROL:
        findings.append(_finding("ATLAS-PROJ-SCHEMA", f"invalid control: {event['control']}", path))
        return None
    for opt_str in ("ticketId", "proposalStatus", "evidenceRef"):
        if opt_str in event and event[opt_str] is not None and not _is_non_empty_str(event[opt_str]):
            findings.append(
                _finding("ATLAS-PROJ-SCHEMA", f"{opt_str} must be non-empty string or null", path)
            )
            return None
    metric = event.get("metricValue")
    if metric is not None and not _is_finite_number(metric):
        findings.append(
            _finding("ATLAS-PROJ-SCHEMA", "metricValue must be a finite number or null", path)
        )
        return None
    if "radarScores" in event and event["radarScores"] is not None:
        scores = event["radarScores"]
        if not isinstance(scores, dict):
            findings.append(
                _finding("ATLAS-PROJ-SCHEMA", "radarScores must be an object or null", path)
            )
            return None
        for rkey, rval in scores.items():
            if not _is_non_empty_str(rkey):
                findings.append(
                    _finding("ATLAS-PROJ-SCHEMA", "radarScores keys must be non-empty", path)
                )
                return None
            if rval is not None and not _is_finite_number(rval):
                findings.append(
                    _finding(
                        "ATLAS-PROJ-SCHEMA",
                        f"radarScores[{rkey!r}] must be finite number or null",
                        path,
                    )
                )
                return None
    return event, ts


def _validate_checkpoint(
    checkpoint: dict[str, Any],
    findings: list[dict[str, str]],
) -> tuple[int, str, str | None] | None:
    if not isinstance(checkpoint, dict):
        findings.append(
            _finding("ATLAS-PROJ-CURSOR-DRIFT", "previous checkpoint must be an object")
        )
        return None
    missing = sorted(CHECKPOINT_REQUIRED_KEYS - set(checkpoint))
    unknown = sorted(set(checkpoint) - CHECKPOINT_ALLOWED_KEYS)
    if missing or unknown:
        findings.append(
            _finding(
                "ATLAS-PROJ-CURSOR-DRIFT",
                f"invalid checkpoint keys (missing={missing}, unknown={unknown})",
            )
        )
        return None
    last_seq = checkpoint.get("lastSeq")
    if not _is_non_negative_int(last_seq):
        findings.append(
            _finding("ATLAS-PROJ-CURSOR-DRIFT", "checkpoint lastSeq must be non-negative int")
        )
        return None
    src_sha = checkpoint.get("sourceSha256")
    if not isinstance(src_sha, str) or not SHA256_RE.fullmatch(src_sha):
        findings.append(
            _finding("ATLAS-PROJ-CURSOR-DRIFT", "checkpoint sourceSha256 must be sha256 digest")
        )
        return None
    prefix_sha = checkpoint.get("prefixEventsSha256")
    if prefix_sha is not None and (
        not isinstance(prefix_sha, str) or not SHA256_RE.fullmatch(prefix_sha)
    ):
        findings.append(
            _finding(
                "ATLAS-PROJ-CURSOR-DRIFT",
                "checkpoint prefixEventsSha256 must be sha256 digest",
            )
        )
        return None
    return last_seq, src_sha, prefix_sha


def project_journal(
    journal: dict[str, Any],
    *,
    previous_checkpoint: dict[str, Any] | None = None,
    schema_path: Path = SCHEMA_PATH,
) -> tuple[dict[str, Any] | None, dict[str, Any]]:
    """Project an anonymized, read-authorized journal into a Conversation Atlas view/v1."""
    findings: list[dict[str, str]] = []
    if not isinstance(journal, dict):
        findings.append(_finding("ATLAS-PROJ-SCHEMA", "journal document must be an object"))
        return None, _base_report(status="HOLD", findings=findings)

    journal_id = journal.get("journalId") if _is_non_empty_str(journal.get("journalId")) else None
    view_id = journal.get("viewId") if _is_non_empty_str(journal.get("viewId")) else None

    _scan_sensitive(journal, "", findings)
    if journal.get("readAuthorized") is not True:
        findings.append(
            _finding("ATLAS-PROJ-AUTH", "readAuthorized must be true to project journal")
        )
    if journal.get("anonymized") is not True:
        findings.append(
            _finding("ATLAS-PROJ-REDACTION", "anonymized must be true to project journal")
        )
    if any(item["code"] in {"ATLAS-PROJ-AUTH", "ATLAS-PROJ-REDACTION"} for item in findings):
        return None, _base_report(
            status="HOLD",
            findings=findings,
            journal_id=journal_id,
            view_id=view_id,
            export_allowed=False,
        )

    missing = sorted(JOURNAL_REQUIRED_KEYS - set(journal))
    unknown = sorted(set(journal) - JOURNAL_ALLOWED_KEYS)
    if missing:
        findings.append(
            _finding("ATLAS-PROJ-SCHEMA", f"missing journal fields: {', '.join(missing)}")
        )
    if unknown:
        findings.append(
            _finding("ATLAS-PROJ-SCHEMA", f"unknown journal fields: {', '.join(unknown)}")
        )
    if journal.get("schema") != JOURNAL_SCHEMA:
        findings.append(_finding("ATLAS-PROJ-SCHEMA", f"unsupported schema: {journal.get('schema')}"))
    if journal_id is None:
        findings.append(_finding("ATLAS-PROJ-SCHEMA", "journalId must be a non-empty string"))
    if view_id is None:
        findings.append(_finding("ATLAS-PROJ-SCHEMA", "viewId must be a non-empty string"))
    layout = journal.get("layout")
    if layout not in VALID_LAYOUTS:
        findings.append(_finding("ATLAS-PROJ-SCHEMA", f"invalid layout: {layout}"))
    scale = journal.get("scale")
    if scale not in VALID_SCALES:
        findings.append(_finding("ATLAS-PROJ-SCHEMA", f"invalid scale: {scale}"))
    if not isinstance(journal.get("exportAuthorized"), bool):
        findings.append(_finding("ATLAS-PROJ-SCHEMA", "exportAuthorized must be a boolean"))
    export_authorized = journal.get("exportAuthorized") is True

    axes = journal.get("axes")
    if not isinstance(axes, dict) or set(axes) != AXES_KEYS:
        findings.append(_finding("ATLAS-PROJ-SCHEMA", "axes must contain exactly min, max, unit"))
    elif (
        not _is_finite_number(axes.get("min"))
        or not _is_finite_number(axes.get("max"))
        or not _is_non_empty_str(axes.get("unit"))
        or float(axes["min"]) >= float(axes["max"])
    ):
        findings.append(_finding("ATLAS-PROJ-BOUNDS", "axes requires finite min < max and unit"))

    slider_ms = journal.get("sliderMs", 200)
    if not _is_positive_int(slider_ms) or slider_ms < 200:
        findings.append(_finding("ATLAS-PROJ-SCHEMA", "sliderMs must be integer >= 200"))

    radar_dims_raw = journal.get("radarDimensions")
    radar_dims_configured: list[str] = []
    if radar_dims_raw is not None:
        if (
            not isinstance(radar_dims_raw, list)
            or not all(_is_non_empty_str(d) for d in radar_dims_raw)
        ):
            findings.append(
                _finding("ATLAS-PROJ-SCHEMA", "radarDimensions must be a list of strings")
            )
        else:
            radar_dims_configured = list(radar_dims_raw)

    raw_events = journal.get("events")
    if not isinstance(raw_events, list):
        findings.append(_finding("ATLAS-PROJ-SCHEMA", "events must be an array"))
        return None, _base_report(
            status="HOLD",
            findings=findings,
            journal_id=journal_id,
            view_id=view_id,
        )

    source_sha256 = _sha256(journal)
    if findings:
        return None, _base_report(
            status="HOLD",
            findings=findings,
            journal_id=journal_id,
            view_id=view_id,
            source_sha256=source_sha256,
        )

    validated_events: list[tuple[dict[str, Any], datetime]] = []
    for idx, raw_event in enumerate(raw_events):
        parsed = _validate_event(raw_event, idx, findings)
        if parsed is not None:
            validated_events.append(parsed)

    # Dedupe (id, seq, digest) and reject conflicts.
    by_id: dict[str, tuple[int, str]] = {}
    by_seq: dict[int, tuple[str, str]] = {}
    unique_events: list[tuple[dict[str, Any], datetime, str]] = []
    deduped_event_count = 0
    for ev, ts in validated_events:
        ev_id = ev["id"]
        seq = ev["seq"]
        digest = _sha256(ev)
        seen_id = by_id.get(ev_id)
        seen_seq = by_seq.get(seq)
        if seen_id == (seq, digest) and seen_seq == (ev_id, digest):
            deduped_event_count += 1
            continue
        conflict = False
        if seen_id is not None and seen_id != (seq, digest):
            findings.append(
                _finding(
                    "ATLAS-PROJ-CONFLICT",
                    f"event id {ev_id!r} conflicts with existing seq/digest",
                    f"/events/{ev_id}",
                )
            )
            conflict = True
        if seen_seq is not None and seen_seq != (ev_id, digest):
            findings.append(
                _finding(
                    "ATLAS-PROJ-CONFLICT",
                    f"event seq {seq} conflicts with existing id/digest",
                    f"/events/{ev_id}",
                )
            )
            conflict = True
        if conflict:
            continue
        by_id[ev_id] = (seq, digest)
        by_seq[seq] = (ev_id, digest)
        unique_events.append((ev, ts, digest))

    unique_events.sort(key=lambda item: item[0]["seq"])

    cp_info: tuple[int, str, str | None] | None = None
    if previous_checkpoint is not None:
        cp_info = _validate_checkpoint(previous_checkpoint, findings)

    seqs = [ev["seq"] for ev, _, _ in unique_events]
    if not seqs:
        findings.append(_finding("ATLAS-PROJ-SEQ-GAP", "journal contains no valid events"))
    else:
        for i in range(1, len(seqs)):
            if seqs[i] != seqs[i - 1] + 1:
                findings.append(
                    _finding(
                        "ATLAS-PROJ-SEQ-GAP",
                        f"sequence gap between {seqs[i - 1]} and {seqs[i]}",
                    )
                )
                break
        if cp_info is None:
            if seqs[0] != 1:
                findings.append(
                    _finding(
                        "ATLAS-PROJ-SEQ-GAP",
                        f"sequence must start at 1 without checkpoint, got {seqs[0]}",
                    )
                )
        else:
            last_seq, _cp_source_sha, cp_prefix_sha = cp_info
            if seqs[0] == 1:
                if seqs[-1] < last_seq:
                    findings.append(
                        _finding(
                            "ATLAS-PROJ-CURSOR-DRIFT",
                            f"replay ends at seq {seqs[-1]} before checkpoint lastSeq {last_seq}",
                        )
                    )
                elif cp_prefix_sha is not None:
                    prefix_events = [ev for ev, _, _ in unique_events if ev["seq"] <= last_seq]
                    if _sha256(prefix_events) != cp_prefix_sha:
                        findings.append(
                            _finding(
                                "ATLAS-PROJ-CURSOR-DRIFT",
                                "prefix events SHA-256 does not match checkpoint",
                            )
                        )
            elif seqs[0] > last_seq + 1:
                findings.append(
                    _finding(
                        "ATLAS-PROJ-SEQ-GAP",
                        f"delta slice starts at seq {seqs[0]}, expected {last_seq + 1}",
                    )
                )
            elif seqs[0] <= last_seq:
                findings.append(
                    _finding(
                        "ATLAS-PROJ-CURSOR-DRIFT",
                        f"delta slice starts at seq {seqs[0]} inside checkpoint <= {last_seq}",
                    )
                )

    # Protocol semantics in sequence order.
    topic_revisions: dict[str, int] = {}
    active_decisions: list[dict[str, Any]] = []
    superseded_decisions: list[dict[str, Any]] = []
    blocked_decisions: list[dict[str, Any]] = []
    stale_revision_events: list[str] = []
    results: list[dict[str, Any]] = []
    gaps: list[dict[str, Any]] = []
    unknowns: list[dict[str, Any]] = []
    proposal_links: list[dict[str, Any]] = []
    stopped = False
    stop_event_id: str | None = None
    participants_map: dict[str, str] = {}
    radar_latest: dict[str, float | int | None] = {}

    for ev, _ts, _digest in unique_events:
        ev_id = ev["id"]
        pid = ev["participantId"]
        role = ev["participantRole"]
        if pid in participants_map and participants_map[pid] != role:
            findings.append(
                _finding(
                    "ATLAS-PROJ-PARTICIPANT",
                    f"participant {pid!r} changed role from "
                    f"{participants_map[pid]!r} to {role!r}",
                    f"/events/{ev_id}",
                )
            )
        else:
            participants_map[pid] = role

        if ev.get("control") == "STOP":
            stopped = True
            stop_event_id = ev_id
            findings.append(
                _finding("ATLAS-PROJ-STOP", f"STOP control received at event {ev_id}", f"/events/{ev_id}")
            )

        topic_id = ev["topicId"]
        topic_rev = ev["topicRevision"]
        current_rev = topic_revisions.get(topic_id, 0)
        if topic_rev > current_rev:
            topic_revisions[topic_id] = topic_rev
            remaining_active: list[dict[str, Any]] = []
            for dec in active_decisions:
                if dec["topicId"] == topic_id and dec["topicRevision"] < topic_rev:
                    superseded_decisions.append(
                        {
                            **dec,
                            "reason": "superseded_by_topic_revision",
                            "supersededByEventId": ev_id,
                        }
                    )
                else:
                    remaining_active.append(dec)
            active_decisions = remaining_active
        elif topic_rev < current_rev:
            stale_revision_events.append(ev_id)
            findings.append(
                _finding(
                    "ATLAS-PROJ-STALE-REV",
                    f"event {ev_id} targets stale topicRevision {topic_rev} < {current_rev}",
                    f"/events/{ev_id}",
                )
            )

        kind = ev["kind"]
        if kind == "decision":
            dec_record = {
                "eventId": ev_id,
                "seq": ev["seq"],
                "topicId": topic_id,
                "topicRevision": topic_rev,
                "queue": ev.get("queue", "proposed"),
                "consentState": ev.get("consentState", "missing"),
                "ticketId": ev.get("ticketId"),
            }
            if stopped:
                blocked_decisions.append({**dec_record, "reason": "halted_by_stop"})
            elif topic_rev < topic_revisions[topic_id]:
                blocked_decisions.append({**dec_record, "reason": "stale_topic_revision"})
            elif dec_record["consentState"] in {"missing", "refused"}:
                reason = f"consent_{dec_record['consentState']}"
                blocked_decisions.append({**dec_record, "reason": reason})
                gaps.append(
                    {
                        "eventId": ev_id,
                        "topicId": topic_id,
                        "reason": reason,
                        "ticketId": ev.get("ticketId"),
                    }
                )
            else:
                active_decisions.append(dec_record)
        elif kind == "result":
            results.append(
                {
                    "eventId": ev_id,
                    "seq": ev["seq"],
                    "topicId": topic_id,
                    "evidenceRef": ev.get("evidenceRef"),
                    "ticketId": ev.get("ticketId"),
                }
            )
        elif kind == "gap":
            gaps.append(
                {
                    "eventId": ev_id,
                    "topicId": topic_id,
                    "reason": ev["summary"],
                    "ticketId": ev.get("ticketId"),
                }
            )

        if ev.get("metricValue") is None or ev.get("proposalStatus") == "UNKNOWN":
            unknowns.append(
                {
                    "eventId": ev_id,
                    "metricMissing": ev.get("metricValue") is None,
                    "proposalStatus": ev.get("proposalStatus"),
                    "ticketId": ev.get("ticketId"),
                }
            )
        if ev.get("ticketId") is not None or ev.get("proposalStatus") is not None:
            proposal_links.append(
                {
                    "eventId": ev_id,
                    "ticketId": ev.get("ticketId"),
                    "proposalStatus": ev.get("proposalStatus"),
                    "evidenceRef": ev.get("evidenceRef"),
                }
            )
        scores = ev.get("radarScores")
        if isinstance(scores, dict):
            for rkey, rval in scores.items():
                radar_latest[rkey] = rval

    ordered_events = sorted(
        unique_events, key=lambda item: (item[1], item[0]["seq"], item[0]["id"])
    )
    if not ordered_events:
        return None, _base_report(
            status="HOLD",
            findings=findings,
            journal_id=journal_id,
            view_id=view_id,
            source_sha256=source_sha256,
            deduped_event_count=deduped_event_count,
            stopped=stopped,
            stop_event_id=stop_event_id,
        )

    min_ts = ordered_events[0][1]
    max_ts = ordered_events[-1][1]
    if "rangeStart" in journal:
        try:
            range_start_dt = _parse_rfc3339(journal["rangeStart"])
        except ValueError as exc:
            findings.append(_finding("ATLAS-PROJ-SCHEMA", str(exc), "/rangeStart"))
            range_start_dt = min_ts
    else:
        range_start_dt = min_ts
    if "rangeEnd" in journal:
        try:
            range_end_dt = _parse_rfc3339(journal["rangeEnd"])
        except ValueError as exc:
            findings.append(_finding("ATLAS-PROJ-SCHEMA", str(exc), "/rangeEnd"))
            range_end_dt = max_ts if max_ts > range_start_dt else range_start_dt + timedelta(hours=1)
    else:
        range_end_dt = max_ts if max_ts > range_start_dt else range_start_dt + timedelta(hours=1)

    ax_min = float(axes["min"])
    ax_max = float(axes["max"])
    series: list[dict[str, Any]] = []
    view_events: list[dict[str, Any]] = []
    for ev, ts, _digest in ordered_events:
        ts_str = _utc_iso(ts)
        metric = ev.get("metricValue")
        if metric is None:
            series.append({"timestamp": ts_str, "value": None, "state": "missing"})
        else:
            if not (ax_min <= float(metric) <= ax_max):
                findings.append(
                    _finding(
                        "ATLAS-PROJ-BOUNDS",
                        f"event {ev['id']} metricValue {metric} outside [{ax_min}, {ax_max}]",
                        f"/events/{ev['id']}/metricValue",
                    )
                )
            series.append({"timestamp": ts_str, "value": metric, "state": "observed"})
        view_events.append(
            {
                "id": ev["id"],
                "timestamp": ts_str,
                "kind": ev["kind"],
                "participantId": ev["participantId"],
                "summary": ev["summary"],
            }
        )

    all_dim_names = sorted(
        set(radar_dims_configured or (DEFAULT_RADAR_DIMENSIONS if not radar_latest else []))
        | set(radar_latest.keys())
    )
    radar_dimensions: list[dict[str, Any]] = []
    for name in all_dim_names:
        val = radar_latest.get(name)
        if val is None:
            radar_dimensions.append({"name": name, "value": None, "state": "missing"})
        else:
            if not (ax_min <= float(val) <= ax_max):
                findings.append(
                    _finding(
                        "ATLAS-PROJ-BOUNDS",
                        f"radar dimension {name!r} value {val} outside [{ax_min}, {ax_max}]",
                        f"/radar/{name}",
                    )
                )
            radar_dimensions.append({"name": name, "value": val, "state": "observed"})

    participants = [
        {"id": pid, "role": participants_map[pid]} for pid in sorted(participants_map)
    ]

    view: dict[str, Any] = {
        "schema": VIEW_SCHEMA,
        "viewId": view_id,
        "layout": layout,
        "timeline": {
            "linearUrt": True,
            "scale": scale,
            "rangeStart": _utc_iso(range_start_dt),
            "rangeEnd": _utc_iso(range_end_dt),
            "playback": {
                "playing": False,
                "sliderMs": slider_ms,
                "minSliderMs": 200,
            },
        },
        "axes": {
            "fixed": True,
            "min": axes["min"],
            "max": axes["max"],
            "unit": axes["unit"],
        },
        "legend": [dict(item) for item in DEFAULT_LEGEND],
        "participants": participants,
        "series": series,
        "events": view_events,
        "radar": {
            "fixedScale": True,
            "dimensions": radar_dimensions,
        },
        "isEvidence": False,
        "executionAuthorized": False,
    }

    view_findings = validate_view(view, schema_path=schema_path)
    findings.extend(view_findings)
    view_valid = not view_findings
    view_sha256 = _sha256(view)
    prefix_events_sha256 = _sha256([ev for ev, _, _ in unique_events])
    parity_ok = (
        view_valid
        and len(view["events"]) == len(unique_events)
        and len(view["series"]) == len(unique_events)
        and len(view["participants"]) == len(participants_map)
    )
    export_allowed = export_authorized and not findings
    exported_sha256 = view_sha256 if export_allowed else None
    status = "READY" if not findings else "HOLD"
    resume_checkpoint = {
        "lastSeq": unique_events[-1][0]["seq"],
        "sourceSha256": source_sha256,
        "prefixEventsSha256": prefix_events_sha256,
        "viewSha256": view_sha256,
        "eventCount": len(unique_events),
    }
    report = _base_report(
        status=status,
        findings=findings,
        journal_id=journal_id,
        view_id=view_id,
        export_allowed=export_allowed,
        source_sha256=source_sha256,
        view_sha256=view_sha256,
        exported_sha256=exported_sha256,
        deduped_event_count=deduped_event_count,
        stopped=stopped,
        stop_event_id=stop_event_id,
        active_decisions=active_decisions,
        superseded_decisions=superseded_decisions,
        blocked_decisions=blocked_decisions,
        stale_revision_events=stale_revision_events,
        results=results,
        gaps=gaps,
        unknowns=unknowns,
        proposal_links=proposal_links,
        resume_checkpoint=resume_checkpoint,
        parity={
            "viewEventCount": len(view["events"]),
            "projectedUniqueEventCount": len(unique_events),
            "viewParticipantCount": len(view["participants"]),
            "viewSeriesCount": len(view["series"]),
            "viewValid": view_valid,
            "parityOk": parity_ok,
        },
    )
    return view, report


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--journal", type=Path, required=True)
    parser.add_argument("--checkpoint", type=Path)
    parser.add_argument("--view-out", type=Path)
    parser.add_argument("--report-out", type=Path)
    parser.add_argument(
        "--allow-export",
        action="store_true",
        help="Explicitly authorize writing report output when exportAllowed is false",
    )
    args = parser.parse_args(argv)
    try:
        journal = load_strict_json(args.journal)
        checkpoint = load_strict_json(args.checkpoint) if args.checkpoint is not None else None
    except (OSError, UnicodeDecodeError, ValueError) as exc:
        report = _base_report(
            status="HOLD",
            findings=[_finding("ATLAS-PROJ-IO", str(exc))],
        )
        print(json.dumps(report, indent=2, ensure_ascii=False))
        return 1

    view, report = project_journal(journal, previous_checkpoint=checkpoint)
    if args.view_out is not None:
        if view is None or not report["exportAllowed"]:
            report["findings"].append(
                _finding("ATLAS-PROJ-AUTH", "refusing to write --view-out without exportAllowed")
            )
            report["status"] = "HOLD"
            if args.report_out is not None and args.allow_export:
                args.report_out.write_text(
                    json.dumps(report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
                )
            print(json.dumps(report, indent=2, ensure_ascii=False))
            return 1
        args.view_out.write_text(
            json.dumps(view, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
        )
    if args.report_out is not None:
        if not report["exportAllowed"] and not args.allow_export:
            report["findings"].append(
                _finding(
                    "ATLAS-PROJ-AUTH",
                    "refusing to write --report-out without exportAllowed or --allow-export",
                )
            )
            report["status"] = "HOLD"
            print(json.dumps(report, indent=2, ensure_ascii=False))
            return 1
        args.report_out.write_text(
            json.dumps(report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
        )
    print(json.dumps(report, indent=2, ensure_ascii=False))
    return 0 if report["status"] == "READY" else 1


if __name__ == "__main__":
    raise SystemExit(main())
