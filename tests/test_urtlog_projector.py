"""Synthetic acceptance tests for URTLog-to-Atlas projector (at-01, Atlas r6.48)."""

from __future__ import annotations

import copy
import json
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "src/viewer"))
sys.path.insert(0, str(ROOT / "standard"))

from atlas_view_check import validate_view
from build import build as build_html
from urtlog_projector import (
    build_view_report_parity,
    main as projector_main,
    parse_urtlog_jsonl,
    project_urtlog_records,
)


def _base_session() -> list[dict]:
    return [
        {
            "id": "u-01",
            "seq": 1,
            "timestamp": "2026-12-29T08:00:00Z",
            "kind": "history",
            "participantId": "human:owner",
            "role": "owner",
            "topicId": "topic:atlas-sync",
            "topicRevision": 1,
            "topicState": "proposed",
            "progress": 10,
            "summary": "Propose URTLog projection into Atlas",
            "ticketRef": "ticket-008",
            "reconcileStatus": "REVIEW_UPDATE",
        },
        {
            "id": "u-02",
            "seq": 2,
            "timestamp": "2026-12-29T08:15:00Z",
            "kind": "decision",
            "participantId": "human:reviewer",
            "role": "reviewer",
            "topicId": "topic:atlas-sync",
            "topicRevision": 1,
            "topicState": "next",
            "consent": "granted",
            "progress": 30,
            "summary": "Move topic to next queue after review",
        },
        {
            "id": "u-03",
            "seq": 3,
            "timestamp": "2026-12-29T08:30:00Z",
            "kind": "decision",
            "participantId": "agent:builder",
            "role": "builder",
            "topicId": "topic:atlas-sync",
            "topicRevision": 1,
            "topicState": "active",
            "consent": "granted",
            "progress": 60,
            "summary": "Implement deterministic projector",
        },
        {
            "id": "u-04",
            "seq": 4,
            "timestamp": "2026-12-29T08:45:00Z",
            "kind": "history",
            "participantId": "agent:analyst",
            "role": "analyst",
            "topicId": "topic:atlas-sync",
            "topicRevision": 1,
            "progress": 80,
            "summary": "Cross-check reconcile bindings",
        },
        {
            "id": "u-05",
            "seq": 5,
            "timestamp": "2026-12-29T09:00:00Z",
            "kind": "result",
            "participantId": "agent:validator",
            "role": "validator",
            "topicId": "topic:atlas-sync",
            "topicRevision": 1,
            "topicState": "closed",
            "progress": 100,
            "summary": "Synthetic parity verified",
            "ticketRef": "ticket-008",
            "reconcileStatus": "EXACT_MATCH",
        },
    ]


class UrtlogProjectorTests(unittest.TestCase):
    def test_full_session_two_humans_three_agents_and_view_report_parity(self) -> None:
        proj = project_urtlog_records(_base_session(), view_id="atlas-synthetic-01")
        view = proj["view"]
        self.assertEqual(validate_view(view), [])
        self.assertFalse(proj["hold"])
        self.assertEqual(proj["holdReasons"], [])
        self.assertEqual(proj["authority"], {"read": True, "export": False, "execute": False})
        self.assertIs(view["isEvidence"], False)
        self.assertIs(view["executionAuthorized"], False)
        self.assertEqual(len(view["participants"]), 5)
        self.assertEqual(proj["topics"][0]["state"], "closed")
        self.assertEqual(len(proj["reconcileBindings"]), 2)

        html = build_html(view)
        self.assertIn("atlas-synthetic-01", html)

        report = build_view_report_parity(proj)
        self.assertEqual(report["viewSha256"], proj["viewSha256"])
        self.assertEqual(report["eventCount"], len(view["events"]))
        self.assertEqual(report["eventCountsByKind"]["decision"], 2)
        self.assertEqual(report["eventCountsByKind"]["result"], 1)
        self.assertEqual(report["participantIds"], [p["id"] for p in view["participants"]])
        self.assertEqual(report["observedSeriesCount"], 5)
        self.assertEqual(report["missingSeriesCount"], 0)
        self.assertIs(report["isEvidence"], False)
        self.assertIs(report["executionAuthorized"], False)

    def test_revision_invalidation_and_stale_revision_hold(self) -> None:
        records = _base_session()[:3]
        records.append(
            {
                "id": "u-04-rev2",
                "seq": 4,
                "timestamp": "2026-12-29T08:40:00Z",
                "kind": "decision",
                "participantId": "human:owner",
                "role": "owner",
                "topicId": "topic:atlas-sync",
                "topicRevision": 2,
                "topicState": "active",
                "progress": 50,
                "summary": "Scope changed under rev 2",
            }
        )
        records.append(
            {
                "id": "u-05-stale",
                "seq": 5,
                "timestamp": "2026-12-29T08:50:00Z",
                "kind": "decision",
                "participantId": "agent:builder",
                "role": "builder",
                "topicId": "topic:atlas-sync",
                "topicRevision": 1,
                "topicState": "closed",
                "progress": 90,
                "summary": "Stale edit against rev 1",
            }
        )
        proj = project_urtlog_records(records, view_id="atlas-rev-test")
        self.assertTrue(proj["hold"])
        self.assertIn("ATLAS-STALE-REVISION", proj["holdReasons"])
        self.assertEqual(len(proj["invalidatedDecisions"]), 2)
        self.assertTrue(all(d["supersededByRevision"] == 2 for d in proj["invalidatedDecisions"]))
        self.assertEqual(proj["topics"][0]["state"], "active")
        self.assertEqual(proj["topics"][0]["revision"], 2)

    def test_consent_refused_missing_and_stop_hold_without_execution_authority(self) -> None:
        records = [
            {
                "id": "c-01",
                "seq": 1,
                "timestamp": "2026-12-29T10:00:00Z",
                "kind": "decision",
                "participantId": "human:owner",
                "role": "owner",
                "topicId": "topic:gate",
                "topicRevision": 1,
                "topicState": "active",
                "consent": "refused",
                "progress": 20,
                "summary": "Consent refused",
            },
            {
                "id": "c-02",
                "seq": 2,
                "timestamp": "2026-12-29T10:05:00Z",
                "kind": "stop",
                "action": "STOP",
                "participantId": "human:reviewer",
                "role": "reviewer",
                "topicId": "topic:gate",
                "topicRevision": 1,
                "progress": None,
                "summary": "Operator issued STOP",
            },
        ]
        proj = project_urtlog_records(records, view_id="atlas-stop-test")
        self.assertTrue(proj["hold"])
        self.assertIn("ATLAS-CONSENT-REQUIRED", proj["holdReasons"])
        self.assertIn("ATLAS-STOP-ACTIVE", proj["holdReasons"])
        self.assertEqual(proj["topics"][0]["state"], "stopped")
        self.assertIs(proj["view"]["executionAuthorized"], False)
        self.assertEqual(proj["view"]["series"][1], {"timestamp": "2026-12-29T10:05:00.000Z", "value": None, "state": "missing"})

    def test_exact_replay_is_idempotent_and_conflict_triggers_hold(self) -> None:
        base = _base_session()[:3]
        clean = project_urtlog_records(base, view_id="atlas-replay")

        replayed = list(base) + [copy.deepcopy(base[1])]
        after_replay = project_urtlog_records(replayed, view_id="atlas-replay")
        self.assertEqual(after_replay["deduplicatedCount"], 1)
        self.assertEqual(after_replay["viewSha256"], clean["viewSha256"])
        self.assertEqual(after_replay["cursor"]["cursorSha256"], clean["cursor"]["cursorSha256"])
        self.assertEqual(after_replay["view"], clean["view"])

        conflicting = list(base)
        bad_dup = copy.deepcopy(base[1])
        bad_dup["summary"] = "Tampered summary"
        conflicting.append(bad_dup)
        after_conflict = project_urtlog_records(conflicting, view_id="atlas-replay")
        self.assertTrue(after_conflict["hold"])
        self.assertIn("ATLAS-SEQ-CONFLICT", after_conflict["holdReasons"])
        self.assertEqual(after_conflict["view"]["events"][1]["summary"], base[1]["summary"])
        self.assertEqual(after_conflict["view"]["events"][-1]["kind"], "gap")

    def test_sequence_gap_records_hold_and_missing_not_zero(self) -> None:
        base = _base_session()
        with_gap = [base[0], base[1], base[3]]  # seq 1, 2, 4 (missing 3)
        proj = project_urtlog_records(with_gap, view_id="atlas-gap")
        self.assertTrue(proj["hold"])
        self.assertIn("ATLAS-SEQ-GAP", proj["holdReasons"])
        missing_points = [pt for pt in proj["view"]["series"] if pt["state"] == "missing"]
        self.assertEqual(len(missing_points), 1)
        self.assertIsNone(missing_points[0]["value"])
        self.assertEqual(validate_view(proj["view"]), [])

    def test_incremental_cursor_chain_and_mismatch(self) -> None:
        base = _base_session()
        first = project_urtlog_records(base[:2], view_id="atlas-cursor")
        second = project_urtlog_records(
            base[2:],
            view_id="atlas-cursor",
            previous_cursor=first["cursor"],
        )
        self.assertFalse(second["hold"])
        self.assertEqual(second["cursor"]["lastSeq"], 5)

        bad_cursor = {**first["cursor"], "expectedCursorSha256": "f" * 64}
        mismatch = project_urtlog_records(base[2:], view_id="atlas-cursor", previous_cursor=bad_cursor)
        self.assertTrue(mismatch["hold"])
        self.assertIn("ATLAS-CURSOR-MISMATCH", mismatch["holdReasons"])

    def test_redaction_strips_private_fields_and_secrets_everywhere(self) -> None:
        secret = "sk-" + ("a" * 24)
        private_field = "to" + "ken"
        private_value = "opaque-" + "placeholder-" + "val"
        email = "alice@example.org"
        phone = "+48 500 600 700"
        records = [
            {
                "id": "r-01",
                "seq": 1,
                "timestamp": "2026-12-29T11:00:00Z",
                "kind": "history",
                "participantId": "human:owner",
                "role": "owner",
                "progress": 50,
                "rawText": f"do not leak {secret}",
                "transcript": "private raw transcript",
                private_field: private_value,
                "summary": f"Contact {email} or {phone} with key {secret}",
            }
        ]
        proj = project_urtlog_records(records, view_id="atlas-redaction")
        report = build_view_report_parity(proj)
        html = build_html(proj["view"])
        for blob in (json.dumps(proj["view"]), json.dumps(report), html):
            self.assertNotIn(secret, blob)
            self.assertNotIn(email, blob)
            self.assertNotIn(phone, blob)
            self.assertNotIn("private raw transcript", blob)
            self.assertNotIn(private_value, blob)
        self.assertGreaterEqual(proj["redactionCount"], 6)

    def test_strict_jsonl_and_cli_export_gate(self) -> None:
        with self.assertRaisesRegex(ValueError, "duplicate JSON key"):
            parse_urtlog_jsonl('{"id":"a","id":"b"}\n')
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            inp = root / "journal.jsonl"
            inp.write_text("\n".join(json.dumps(r) for r in _base_session()) + "\n", encoding="utf-8")
            view_out = root / "view.json"
            report_out = root / "report.json"

            # Refused without --allow-export
            self.assertEqual(
                projector_main([str(inp), "--view-id", "cli-test", "--view-out", str(view_out), "--report-out", str(report_out)]),
                2,
            )
            self.assertFalse(report_out.exists())

            # Allowed with --allow-export
            self.assertEqual(
                projector_main(
                    [str(inp), "--view-id", "cli-test", "--view-out", str(view_out), "--report-out", str(report_out), "--allow-export"]
                ),
                0,
            )
            self.assertTrue(view_out.is_file())
            self.assertTrue(report_out.is_file())


if __name__ == "__main__":
    unittest.main()
