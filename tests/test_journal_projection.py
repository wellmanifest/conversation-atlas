"""Tests for deterministic URTLog journal-to-Conversation-Atlas projection (at-01)."""

from __future__ import annotations

import contextlib
import copy
import io
import json
import sys
import tempfile
import unittest
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "standard"))
sys.path.insert(0, str(ROOT / "src" / "viewer"))

import journal_projection
from atlas_view_check import load_strict_json, validate_view
from build import build as build_viewer_html


def _ev(
    ev_id: str,
    seq: int,
    ts: str,
    *,
    topic_id: str = "topic:atlas",
    topic_rev: int = 1,
    kind: str = "history",
    pid: str = "human:owner",
    role: str = "owner",
    summary: str = "Synthetic event",
    queue: str = "next",
    consent: str = "granted",
    control: str = "NONE",
    ticket_id: str | None = None,
    proposal_status: str | None = None,
    evidence_ref: str | None = None,
    metric: float | None = None,
    radar: dict[str, float | None] | None = None,
) -> dict[str, Any]:
    item: dict[str, Any] = {
        "id": ev_id,
        "seq": seq,
        "timestamp": ts,
        "topicId": topic_id,
        "topicRevision": topic_rev,
        "kind": kind,
        "participantId": pid,
        "participantRole": role,
        "summary": summary,
        "queue": queue,
        "consentState": consent,
        "control": control,
    }
    if ticket_id is not None:
        item["ticketId"] = ticket_id
    if proposal_status is not None:
        item["proposalStatus"] = proposal_status
    if evidence_ref is not None:
        item["evidenceRef"] = evidence_ref
    if metric is not None:
        item["metricValue"] = metric
    if radar is not None:
        item["radarScores"] = radar
    return item


def _base_journal(events: list[dict[str, Any]], **overrides: Any) -> dict[str, Any]:
    journal: dict[str, Any] = {
        "schema": journal_projection.JOURNAL_SCHEMA,
        "journalId": "urtlog:demo-r648",
        "viewId": "atlas-view-r648-01",
        "layout": "presentation_70_30",
        "scale": "hour",
        "readAuthorized": True,
        "exportAuthorized": True,
        "anonymized": True,
        "axes": {"min": 0, "max": 100, "unit": "percent"},
        "radarDimensions": ["scope", "coverage", "uncertainty"],
        "events": events,
    }
    journal.update(overrides)
    return journal


def _codes(report: dict[str, Any]) -> set[str]:
    return {item["code"] for item in report["findings"]}


class JournalProjectionTests(unittest.TestCase):
    def setUp(self) -> None:
        # 2 humans + 3 agents across next/active queues with proposal reconcile links.
        self.events = [
            _ev(
                "ev-01",
                1,
                "2026-12-29T09:00:00Z",
                kind="history",
                pid="human:owner",
                role="owner",
                summary="Scope opened for readback",
                queue="next",
                ticket_id="ticket-009",
                proposal_status="MATCHED",
                metric=25,
                radar={"scope": 60, "coverage": 40},
            ),
            _ev(
                "ev-02",
                2,
                "2026-12-29T09:15:00Z",
                kind="decision",
                pid="human:reviewer",
                role="reviewer",
                summary="Approve projection scope",
                queue="active",
                consent="granted",
                ticket_id="ticket-009",
                proposal_status="LOCAL_ADAPTATION",
                metric=50,
            ),
            _ev(
                "ev-03",
                3,
                "2026-12-29T09:30:00Z",
                kind="gap",
                pid="agent:planner",
                role="planner",
                summary="Missing runtime wheel binding",
                queue="active",
                proposal_status="UNKNOWN",
                metric=None,
                radar={"uncertainty": None},
            ),
            _ev(
                "ev-04",
                4,
                "2026-12-29T09:45:00Z",
                kind="result",
                pid="agent:builder",
                role="implementer",
                summary="Projection prototype built",
                queue="active",
                evidence_ref="repo://wellmanifest/conversation-atlas/standard/journal_projection.py",
                metric=75,
                radar={"coverage": 80},
            ),
            _ev(
                "ev-05",
                5,
                "2026-12-29T10:00:00Z",
                kind="result",
                pid="agent:validator",
                role="validator",
                summary="Deterministic checks recorded",
                queue="closed",
                evidence_ref="repo://wellmanifest/conversation-atlas/tests/test_journal_projection.py",
                metric=90,
            ),
        ]

    def test_synthetic_multi_actor_projection_and_viewer_build(self) -> None:
        journal = _base_journal(self.events)
        view, report = journal_projection.project_journal(journal)
        self.assertIsNotNone(view)
        assert view is not None
        self.assertEqual(report["status"], "READY", report["findings"])
        self.assertEqual(validate_view(view), [])
        self.assertTrue(report["parity"]["parityOk"])
        self.assertEqual(report["parity"]["viewEventCount"], 5)
        self.assertEqual(report["parity"]["viewParticipantCount"], 5)
        self.assertFalse(view["isEvidence"])
        self.assertFalse(view["executionAuthorized"])
        self.assertFalse(report["executionAuthorized"])
        self.assertTrue(report["exportAllowed"])
        self.assertNotEqual(report["sourceSha256"], report["viewSha256"])
        self.assertEqual(report["exportedSha256"], report["viewSha256"])

        # Missing series & radar values must stay None, never 0.
        self.assertIsNone(view["series"][2]["value"])
        self.assertEqual(view["series"][2]["state"], "missing")
        radar_by_name = {d["name"]: d for d in view["radar"]["dimensions"]}
        self.assertIsNone(radar_by_name["uncertainty"]["value"])
        self.assertEqual(radar_by_name["uncertainty"]["state"], "missing")
        self.assertEqual(radar_by_name["coverage"]["value"], 80)

        # Proposal links, gaps, unknowns, results preserved.
        self.assertEqual(len(report["activeDecisions"]), 1)
        self.assertEqual(len(report["results"]), 2)
        self.assertEqual(len(report["gaps"]), 1)
        self.assertEqual(len(report["unknowns"]), 1)
        self.assertEqual(len(report["proposalLinks"]), 3)

        # End-to-end offline viewer HTML build succeeds.
        html = build_viewer_html(view)
        self.assertIn("atlas-view-r648-01", html)

    def test_idempotent_duplicate_replay_does_not_alter_view(self) -> None:
        base_view, base_report = journal_projection.project_journal(_base_journal(self.events))
        replayed = copy.deepcopy(self.events) + [
            copy.deepcopy(self.events[1]),
            copy.deepcopy(self.events[3]),
        ]
        rep_view, rep_report = journal_projection.project_journal(_base_journal(replayed))
        self.assertEqual(rep_report["status"], "READY", rep_report["findings"])
        self.assertEqual(rep_report["dedupedEventCount"], 2)
        self.assertEqual(rep_view, base_view)
        self.assertEqual(rep_report["viewSha256"], base_report["viewSha256"])

    def test_conflicts_and_sequence_gaps_hold(self) -> None:
        # Same id with different summary.
        mutated = copy.deepcopy(self.events[1])
        mutated["summary"] = "Tampered summary"
        _, report = journal_projection.project_journal(_base_journal(self.events + [mutated]))
        self.assertEqual(report["status"], "HOLD")
        self.assertIn("ATLAS-PROJ-CONFLICT", _codes(report))

        # Same id with different seq.
        resequenced = copy.deepcopy(self.events[0])
        resequenced["seq"] = 6
        _, r_seq = journal_projection.project_journal(_base_journal(self.events + [resequenced]))
        self.assertEqual(r_seq["status"], "HOLD")
        self.assertIn("ATLAS-PROJ-CONFLICT", _codes(r_seq))

        # Same seq with different id.
        colliding = _ev("ev-99", 2, "2026-12-29T09:16:00Z", summary="Collision")
        _, r_col = journal_projection.project_journal(_base_journal(self.events + [colliding]))
        self.assertEqual(r_col["status"], "HOLD")
        self.assertIn("ATLAS-PROJ-CONFLICT", _codes(r_col))

        # Hole in sequence (1, 2, 4).
        gapped = [self.events[0], self.events[1], _ev("ev-04", 4, "2026-12-29T09:45:00Z")]
        _, r_gap = journal_projection.project_journal(_base_journal(gapped))
        self.assertEqual(r_gap["status"], "HOLD")
        self.assertIn("ATLAS-PROJ-SEQ-GAP", _codes(r_gap))

        # Starting at seq=2 without checkpoint.
        no_start = [_ev("ev-02", 2, "2026-12-29T09:15:00Z")]
        _, r_start = journal_projection.project_journal(_base_journal(no_start))
        self.assertEqual(r_start["status"], "HOLD")
        self.assertIn("ATLAS-PROJ-SEQ-GAP", _codes(r_start))

    def test_incremental_checkpoint_delta_and_tamper_detection(self) -> None:
        prefix = self.events[:3]
        _, p_report = journal_projection.project_journal(_base_journal(prefix))
        self.assertEqual(p_report["status"], "READY", p_report["findings"])
        cp = p_report["resumeCheckpoint"]
        self.assertEqual(cp["lastSeq"], 3)

        # Delta slice 4..5 advances cleanly.
        _, d_report = journal_projection.project_journal(
            _base_journal(self.events[3:]), previous_checkpoint=cp
        )
        self.assertEqual(d_report["status"], "READY", d_report["findings"])
        self.assertEqual(d_report["resumeCheckpoint"]["lastSeq"], 5)

        # Full replay 1..5 matches prefixEventsSha256.
        _, f_report = journal_projection.project_journal(
            _base_journal(self.events), previous_checkpoint=cp
        )
        self.assertEqual(f_report["status"], "READY", f_report["findings"])
        self.assertEqual(f_report["resumeCheckpoint"]["lastSeq"], 5)

        # Tampered prefix event fails with CURSOR-DRIFT.
        tampered = copy.deepcopy(self.events)
        tampered[1]["summary"] = "Rewritten history"
        _, t_report = journal_projection.project_journal(
            _base_journal(tampered), previous_checkpoint=cp
        )
        self.assertEqual(t_report["status"], "HOLD")
        self.assertIn("ATLAS-PROJ-CURSOR-DRIFT", _codes(t_report))

        # Gap after checkpoint (lastSeq=3, starts at 5).
        _, g_report = journal_projection.project_journal(
            _base_journal(self.events[4:]), previous_checkpoint=cp
        )
        self.assertEqual(g_report["status"], "HOLD")
        self.assertIn("ATLAS-PROJ-SEQ-GAP", _codes(g_report))

    def test_topic_revision_invalidation_and_stale_correction(self) -> None:
        events = [
            _ev(
                "ev-01",
                1,
                "2026-12-29T09:00:00Z",
                topic_id="topic:scope",
                topic_rev=1,
                kind="decision",
                consent="granted",
            ),
            _ev(
                "ev-02",
                2,
                "2026-12-29T09:10:00Z",
                topic_id="topic:scope",
                topic_rev=2,
                kind="decision",
                consent="granted",
            ),
            _ev(
                "ev-03",
                3,
                "2026-12-29T09:20:00Z",
                topic_id="topic:scope",
                topic_rev=1,
                kind="decision",
                consent="granted",
            ),
        ]
        _, report = journal_projection.project_journal(_base_journal(events))
        self.assertEqual(report["status"], "HOLD")
        self.assertIn("ATLAS-PROJ-STALE-REV", _codes(report))
        self.assertEqual([d["eventId"] for d in report["activeDecisions"]], ["ev-02"])
        self.assertEqual([d["eventId"] for d in report["supersededDecisions"]], ["ev-01"])
        self.assertEqual(report["staleRevisionEvents"], ["ev-03"])
        self.assertEqual(report["blockedDecisions"][0]["reason"], "stale_topic_revision")

    def test_consent_missing_refused_and_stop_control(self) -> None:
        events = [
            _ev("ev-01", 1, "2026-12-29T09:00:00Z", kind="decision", consent="missing"),
            _ev("ev-02", 2, "2026-12-29T09:05:00Z", kind="decision", consent="refused"),
            _ev("ev-03", 3, "2026-12-29T09:10:00Z", kind="history", control="STOP"),
            _ev("ev-04", 4, "2026-12-29T09:15:00Z", kind="decision", consent="granted"),
        ]
        _, report = journal_projection.project_journal(_base_journal(events))
        self.assertEqual(report["status"], "HOLD")
        self.assertTrue(report["stopped"])
        self.assertEqual(report["stopEventId"], "ev-03")
        self.assertIn("ATLAS-PROJ-STOP", _codes(report))
        self.assertEqual(report["activeDecisions"], [])
        reasons = [item["reason"] for item in report["blockedDecisions"]]
        self.assertEqual(reasons, ["consent_missing", "consent_refused", "halted_by_stop"])
        self.assertEqual(len(report["gaps"]), 2)

    def test_privacy_redaction_and_separate_permissions(self) -> None:
        # readAuthorized=False -> fail closed with view=None.
        v1, r1 = journal_projection.project_journal(
            _base_journal(self.events, readAuthorized=False)
        )
        self.assertIsNone(v1)
        self.assertEqual(r1["status"], "HOLD")
        self.assertIn("ATLAS-PROJ-AUTH", _codes(r1))

        # anonymized=False -> fail closed with view=None.
        v2, r2 = journal_projection.project_journal(_base_journal(self.events, anonymized=False))
        self.assertIsNone(v2)
        self.assertEqual(r2["status"], "HOLD")
        self.assertIn("ATLAS-PROJ-REDACTION", _codes(r2))

        # Denied key, email PII, and secret token -> fail closed with view=None.
        for bad_ev in (
            {**self.events[0], "rawTranscript": "private text"},
            {**self.events[0], "summary": "contact alice@example.com"},
            {**self.events[0], "summary": "leak ghp_" + "a" * 36},
        ):
            with self.subTest(bad_ev=bad_ev):
                vx, rx = journal_projection.project_journal(_base_journal([bad_ev]))
                self.assertIsNone(vx)
                self.assertEqual(rx["status"], "HOLD")
                self.assertIn("ATLAS-PROJ-REDACTION", _codes(rx))

        # readAuthorized=True, exportAuthorized=False -> READY view, no export.
        v3, r3 = journal_projection.project_journal(
            _base_journal(self.events, exportAuthorized=False)
        )
        self.assertIsNotNone(v3)
        self.assertEqual(r3["status"], "READY", r3["findings"])
        self.assertFalse(r3["exportAllowed"])
        self.assertIsNone(r3["exportedSha256"])

    def test_cli_projection_export_gate_and_strict_json(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            j_path = base / "journal.json"
            no_exp_path = base / "journal-no-export.json"
            view_out = base / "view.json"
            report_out = base / "report.json"
            dup_path = base / "dup.json"

            j_path.write_text(json.dumps(_base_journal(self.events)), encoding="utf-8")
            no_exp_path.write_text(
                json.dumps(_base_journal(self.events, exportAuthorized=False)),
                encoding="utf-8",
            )
            dup_path.write_text('{"schema":"a","schema":"b"}', encoding="utf-8")

            buf = io.StringIO()
            with contextlib.redirect_stdout(buf):
                code = journal_projection.main(
                    [
                        "--journal",
                        str(j_path),
                        "--view-out",
                        str(view_out),
                        "--report-out",
                        str(report_out),
                    ]
                )
            self.assertEqual(code, 0)
            self.assertEqual(validate_view(load_strict_json(view_out)), [])
            self.assertEqual(load_strict_json(report_out)["status"], "READY")

            # CLI refuses to write --view-out when exportAuthorized=False.
            blocked_view = base / "blocked-view.json"
            buf_no = io.StringIO()
            with contextlib.redirect_stdout(buf_no):
                code_no = journal_projection.main(
                    ["--journal", str(no_exp_path), "--view-out", str(blocked_view)]
                )
            self.assertEqual(code_no, 1)
            self.assertFalse(blocked_view.exists())
            self.assertIn("ATLAS-PROJ-AUTH", buf_no.getvalue())

            # CLI refuses to write --report-out when exportAuthorized=False without --allow-export.
            blocked_report = base / "blocked-report.json"
            buf_no_rpt = io.StringIO()
            with contextlib.redirect_stdout(buf_no_rpt):
                code_no_rpt = journal_projection.main(
                    ["--journal", str(no_exp_path), "--report-out", str(blocked_report)]
                )
            self.assertEqual(code_no_rpt, 1)
            self.assertFalse(blocked_report.exists())
            self.assertIn("ATLAS-PROJ-AUTH", buf_no_rpt.getvalue())
            self.assertIn('"HOLD"', buf_no_rpt.getvalue())

            # CLI allows writing --report-out when --allow-export is explicitly supplied.
            allowed_report = base / "allowed-report.json"
            buf_allow_rpt = io.StringIO()
            with contextlib.redirect_stdout(buf_allow_rpt):
                code_allow_rpt = journal_projection.main(
                    [
                        "--journal",
                        str(no_exp_path),
                        "--report-out",
                        str(allowed_report),
                        "--allow-export",
                    ]
                )
            self.assertEqual(code_allow_rpt, 0)
            self.assertTrue(allowed_report.exists())
            allow_data = load_strict_json(allowed_report)
            self.assertFalse(allow_data["exportAllowed"])
            self.assertIsNone(allow_data["exportedSha256"])

            # Duplicate JSON key rejected cleanly.
            buf_dup = io.StringIO()
            with contextlib.redirect_stdout(buf_dup):
                code_dup = journal_projection.main(["--journal", str(dup_path)])
            self.assertEqual(code_dup, 1)
            self.assertIn("duplicate JSON key", buf_dup.getvalue())


if __name__ == "__main__":
    unittest.main()
