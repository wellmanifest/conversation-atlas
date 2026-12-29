"""Cross-projector parity and boundary tests comparing PR #8 and PR #9 (at-01, Atlas r6.49)."""

from __future__ import annotations

import copy
import json
import sys
import unittest
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "src" / "viewer"))
sys.path.insert(0, str(ROOT / "standard"))

from atlas_view_check import validate_view
from build import build as build_viewer_html
from journal_projection import JOURNAL_SCHEMA, project_journal
from urtlog_projector import build_view_report_parity, project_urtlog_records


def _happy_specs() -> list[dict[str, Any]]:
    return [
        {
            "id": "ev-01",
            "seq": 1,
            "timestamp": "2026-12-29T09:00:00Z",
            "topicId": "topic:parity",
            "topicRevision": 1,
            "kind": "history",
            "participantId": "human:owner",
            "role": "owner",
            "queue": "proposed",
            "consent": "granted",
            "control": "NONE",
            "progress": 10.0,
            "summary": "Open parity scenario",
            "ticketRef": "ticket-010",
            "reconcileStatus": "REVIEW_UPDATE",
        },
        {
            "id": "ev-02",
            "seq": 2,
            "timestamp": "2026-12-29T09:15:00Z",
            "topicId": "topic:parity",
            "topicRevision": 1,
            "kind": "decision",
            "participantId": "human:reviewer",
            "role": "reviewer",
            "queue": "next",
            "consent": "granted",
            "control": "NONE",
            "progress": 30.0,
            "summary": "Queue for next slice",
        },
        {
            "id": "ev-03",
            "seq": 3,
            "timestamp": "2026-12-29T09:30:00Z",
            "topicId": "topic:parity",
            "topicRevision": 1,
            "kind": "decision",
            "participantId": "agent:builder",
            "role": "builder",
            "queue": "active",
            "consent": "granted",
            "control": "NONE",
            "progress": 60.0,
            "summary": "Compare both projectors",
        },
        {
            "id": "ev-04",
            "seq": 4,
            "timestamp": "2026-12-29T09:45:00Z",
            "topicId": "topic:parity",
            "topicRevision": 1,
            "kind": "history",
            "participantId": "agent:analyst",
            "role": "analyst",
            "queue": "active",
            "consent": "granted",
            "control": "NONE",
            "progress": 80.0,
            "summary": "Inspect boundary differences",
        },
        {
            "id": "ev-05",
            "seq": 5,
            "timestamp": "2026-12-29T10:00:00Z",
            "topicId": "topic:parity",
            "topicRevision": 1,
            "kind": "result",
            "participantId": "agent:validator",
            "role": "validator",
            "queue": "closed",
            "consent": "granted",
            "control": "NONE",
            "progress": 100.0,
            "summary": "Parity check finished",
            "ticketRef": "ticket-010",
            "reconcileStatus": "EXACT_MATCH",
        },
    ]


def _to_pr8_records(specs: list[dict[str, Any]]) -> list[dict[str, Any]]:
    records: list[dict[str, Any]] = []
    for item in specs:
        rec: dict[str, Any] = {
            "id": item["id"],
            "seq": item["seq"],
            "timestamp": item["timestamp"],
            "kind": item["kind"],
            "participantId": item["participantId"],
            "role": item["role"],
            "topicId": item["topicId"],
            "topicRevision": item["topicRevision"],
            "topicState": item["queue"],
            "consent": item["consent"],
            "progress": item["progress"],
            "summary": item["summary"],
        }
        if item["control"] == "STOP":
            rec["action"] = "STOP"
        if "ticketRef" in item:
            rec["ticketRef"] = item["ticketRef"]
        if "reconcileStatus" in item:
            rec["reconcileStatus"] = item["reconcileStatus"]
        if "rawText" in item:
            rec["rawText"] = item["rawText"]
        records.append(rec)
    return records


def _to_pr9_journal(specs: list[dict[str, Any]], *, view_id: str = "parity-view-01") -> dict[str, Any]:
    events: list[dict[str, Any]] = []
    for item in specs:
        ev: dict[str, Any] = {
            "id": item["id"],
            "seq": item["seq"],
            "timestamp": item["timestamp"],
            "topicId": item["topicId"],
            "topicRevision": item["topicRevision"],
            "kind": item["kind"],
            "participantId": item["participantId"],
            "participantRole": item["role"],
            "summary": item["summary"],
            "queue": item["queue"],
            "consentState": item["consent"],
            "control": item["control"],
            "metricValue": item["progress"],
        }
        if "ticketRef" in item:
            ev["ticketId"] = item["ticketRef"]
        if "reconcileStatus" in item:
            ev["proposalStatus"] = item["reconcileStatus"]
        if "rawText" in item:
            ev["rawText"] = item["rawText"]
        events.append(ev)
    return {
        "schema": JOURNAL_SCHEMA,
        "journalId": "urtlog:parity-r649",
        "viewId": view_id,
        "layout": "presentation_70_30",
        "scale": "hour",
        "readAuthorized": True,
        "exportAuthorized": True,
        "anonymized": True,
        "axes": {"min": 0, "max": 100, "unit": "%"},
        "radarDimensions": ["scope", "coverage", "uncertainty"],
        "events": events,
    }


class CrossProjectorParityTests(unittest.TestCase):
    def test_happy_path_parity_two_humans_three_agents(self) -> None:
        specs = _happy_specs()
        pr8 = project_urtlog_records(_to_pr8_records(specs), view_id="parity-view-01", scale="hour")
        pr8_report = build_view_report_parity(pr8)
        pr9_view, pr9_report = project_journal(_to_pr9_journal(specs))

        self.assertFalse(pr8["hold"])
        self.assertEqual(pr9_report["status"], "READY")
        self.assertIsNotNone(pr9_view)
        assert pr9_view is not None

        for view in (pr8["view"], pr9_view):
            self.assertEqual(validate_view(view), [])
            self.assertIs(view["isEvidence"], False)
            self.assertIs(view["executionAuthorized"], False)
            self.assertEqual(len(view["participants"]), 5)
            self.assertEqual(len(view["events"]), 5)
            html = build_viewer_html(view)
            self.assertIn("parity-view-01", html)

        self.assertEqual(pr8_report["eventCount"], pr9_report["parity"]["viewEventCount"])
        self.assertEqual(len(pr8_report["participantIds"]), pr9_report["parity"]["viewParticipantCount"])

    def test_exact_replay_idempotency_parity(self) -> None:
        specs = _happy_specs()[:3]
        pr8_clean = project_urtlog_records(_to_pr8_records(specs), view_id="parity-replay")
        pr9_clean_view, pr9_clean_report = project_journal(_to_pr9_journal(specs, view_id="parity-replay"))

        replayed_specs = list(specs) + [copy.deepcopy(specs[1])]
        pr8_replay = project_urtlog_records(_to_pr8_records(replayed_specs), view_id="parity-replay")
        pr9_replay_view, pr9_replay_report = project_journal(_to_pr9_journal(replayed_specs, view_id="parity-replay"))

        self.assertFalse(pr8_replay["hold"])
        self.assertEqual(pr8_replay["deduplicatedCount"], 1)
        self.assertEqual(pr8_replay["viewSha256"], pr8_clean["viewSha256"])

        self.assertEqual(pr9_replay_report["status"], "READY")
        self.assertEqual(pr9_replay_report["dedupedEventCount"], 1)
        self.assertEqual(pr9_replay_report["viewSha256"], pr9_clean_report["viewSha256"])
        self.assertEqual(pr9_replay_view, pr9_clean_view)

    def test_sequence_conflict_and_gap_hold_parity(self) -> None:
        specs = _happy_specs()[:3]
        conflicting = list(specs)
        bad_dup = copy.deepcopy(specs[1])
        bad_dup["summary"] = "Mutated duplicate payload"
        conflicting.append(bad_dup)

        pr8_conflict = project_urtlog_records(_to_pr8_records(conflicting), view_id="parity-conflict")
        _, pr9_conflict_report = project_journal(_to_pr9_journal(conflicting, view_id="parity-conflict"))
        self.assertTrue(pr8_conflict["hold"])
        self.assertIn("ATLAS-SEQ-CONFLICT", pr8_conflict["holdReasons"])
        self.assertEqual(pr9_conflict_report["status"], "HOLD")
        self.assertTrue(any("CONFLICT" in f["code"] for f in pr9_conflict_report["findings"]))

        full = _happy_specs()
        gapped = [full[0], full[1], full[3]]  # seq 1, 2, 4 (missing 3)
        pr8_gap = project_urtlog_records(_to_pr8_records(gapped), view_id="parity-gap")
        _, pr9_gap_report = project_journal(_to_pr9_journal(gapped, view_id="parity-gap"))
        self.assertTrue(pr8_gap["hold"])
        self.assertIn("ATLAS-SEQ-GAP", pr8_gap["holdReasons"])
        missing_pts = [pt for pt in pr8_gap["view"]["series"] if pt["state"] == "missing"]
        self.assertEqual(len(missing_pts), 1)
        self.assertIsNone(missing_pts[0]["value"])
        self.assertEqual(pr9_gap_report["status"], "HOLD")
        self.assertTrue(any(f["code"] == "ATLAS-PROJ-SEQ-GAP" for f in pr9_gap_report["findings"]))

    def test_revision_invalidation_and_stale_revision_hold_parity(self) -> None:
        specs = _happy_specs()[:3]
        specs.append(
            {
                **specs[2],
                "id": "ev-04-rev2",
                "seq": 4,
                "timestamp": "2026-12-29T09:40:00Z",
                "topicRevision": 2,
                "summary": "Supersede rev 1 scope",
            }
        )
        specs.append(
            {
                **specs[2],
                "id": "ev-05-stale",
                "seq": 5,
                "timestamp": "2026-12-29T09:50:00Z",
                "topicRevision": 1,
                "summary": "Stale edit against rev 1",
            }
        )
        pr8 = project_urtlog_records(_to_pr8_records(specs), view_id="parity-rev")
        _, pr9_report = project_journal(_to_pr9_journal(specs, view_id="parity-rev"))

        self.assertTrue(pr8["hold"])
        self.assertIn("ATLAS-STALE-REVISION", pr8["holdReasons"])
        self.assertEqual(len(pr8["invalidatedDecisions"]), 2)

        self.assertEqual(pr9_report["status"], "HOLD")
        self.assertTrue(any(f["code"] == "ATLAS-PROJ-STALE-REV" for f in pr9_report["findings"]))
        self.assertEqual(len(pr9_report["supersededDecisions"]), 2)

    def test_stop_and_consent_refusal_boundaries(self) -> None:
        stop_specs = [
            {
                **_happy_specs()[1],
                "id": "st-01",
                "seq": 1,
                "control": "STOP",
                "consent": "granted",
                "summary": "Operator issued STOP",
            }
        ]
        pr8_stop = project_urtlog_records(_to_pr8_records(stop_specs), view_id="parity-stop")
        pr9_stop_view, pr9_stop_report = project_journal(_to_pr9_journal(stop_specs, view_id="parity-stop"))
        self.assertTrue(pr8_stop["hold"])
        self.assertIn("ATLAS-STOP-ACTIVE", pr8_stop["holdReasons"])
        self.assertIs(pr8_stop["view"]["executionAuthorized"], False)
        self.assertEqual(pr9_stop_report["status"], "HOLD")
        self.assertTrue(pr9_stop_report["stopped"])
        self.assertIs(pr9_stop_view["executionAuthorized"], False)

        # Documented difference on refused consent:
        # PR #8 escalates consent refusal to top-level HOLD (ATLAS-CONSENT-REQUIRED);
        # PR #9 keeps status=READY while isolating the decision in blockedDecisions + gaps.
        consent_specs = [
            {
                **_happy_specs()[1],
                "id": "cs-01",
                "seq": 1,
                "consent": "refused",
                "queue": "active",
                "summary": "Consent refused by owner",
            }
        ]
        pr8_consent = project_urtlog_records(_to_pr8_records(consent_specs), view_id="parity-consent")
        _, pr9_consent_report = project_journal(_to_pr9_journal(consent_specs, view_id="parity-consent"))
        self.assertTrue(pr8_consent["hold"])
        self.assertIn("ATLAS-CONSENT-REQUIRED", pr8_consent["holdReasons"])
        self.assertEqual(len(pr9_consent_report["blockedDecisions"]), 1)
        self.assertEqual(pr9_consent_report["blockedDecisions"][0]["reason"], "consent_refused")
        self.assertEqual(len(pr9_consent_report["gaps"]), 1)

    def test_sensitive_data_boundary_redact_vs_fail_closed_hold(self) -> None:
        secret = "sk-" + ("a" * 24)
        email = "alice@example.org"
        raw_transcript = "private raw transcript text"
        specs = [
            {
                **_happy_specs()[0],
                "rawText": raw_transcript,
                "summary": f"Contact {email} with key {secret}",
            }
        ]
        # PR #8 strips private keys and redacts secrets/PII inline.
        pr8 = project_urtlog_records(_to_pr8_records(specs), view_id="parity-sensitive")
        pr8_blob = json.dumps(pr8["view"]) + json.dumps(build_view_report_parity(pr8)) + build_viewer_html(pr8["view"])
        for sensitive in (secret, email, raw_transcript):
            self.assertNotIn(sensitive, pr8_blob)
        self.assertGreaterEqual(pr8["redactionCount"], 3)

        # PR #9 fails closed without returning a view or leaking sensitive content.
        pr9_view, pr9_report = project_journal(_to_pr9_journal(specs, view_id="parity-sensitive"))
        self.assertIsNone(pr9_view)
        self.assertEqual(pr9_report["status"], "HOLD")
        pr9_blob = json.dumps(pr9_report)
        for sensitive in (secret, email, raw_transcript):
            self.assertNotIn(sensitive, pr9_blob)
        self.assertTrue(any(f["code"] == "ATLAS-PROJ-REDACTION" for f in pr9_report["findings"]))


if __name__ == "__main__":
    unittest.main()
