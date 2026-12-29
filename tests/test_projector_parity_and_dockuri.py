"""DockURI catalog conformance and residual projector boundary pins (at-01, Atlas r6.49).

Complements tests/test_projector_parity.py (PR #10) without duplicating its scenarios:
- Validates operations/dockuri.json (PR #11) strict JSON, authority flags, pure effects,
  secret-freedom, machine-local path freedom, and callable runtimeRefs.
- Verifies symmetric secret/PII protection through shared standard/redaction_core.py,
  disjoint report schemas and digest normalization through standard/projection_core.py,
  and DockURI outputSchema conformance while pinning residual synthetic-gap injection
  between src/urtlog_projector.py (PR #8) and standard/journal_projection.py (PR #9).
"""

from __future__ import annotations

import importlib.util
import json
import re
import sys
import unittest
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "standard"))

import journal_projection
import jsonschema
import projection_core

import urtlog_projector

MANIFEST_PATH = ROOT / "operations" / "dockuri.json"
HEX64_RE = re.compile(r"\A[0-9a-f]{64}\Z")


def _load_strict(path: Path) -> dict[str, Any]:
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
        raise TypeError("manifest must be a JSON object")
    return data


def _load_callable(runtime_ref: str) -> Any:
    rel_path, attr_name = runtime_ref.split(":", 1)
    target = ROOT / rel_path
    spec = importlib.util.spec_from_file_location(f"ca_manifest_{target.stem}", target)
    if spec is None or spec.loader is None:
        raise RuntimeError(f"cannot load spec for {rel_path}")
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return getattr(module, attr_name)


def _pr9_single(summary: str, *, seq: int = 1, control: str = "NONE") -> dict[str, Any]:
    return {
        "schema": journal_projection.JOURNAL_SCHEMA,
        "journalId": "urtlog:boundary-pin",
        "viewId": "boundary-pin-view",
        "layout": "presentation_70_30",
        "scale": "hour",
        "readAuthorized": True,
        "exportAuthorized": True,
        "anonymized": True,
        "axes": {"min": 0, "max": 100, "unit": "%"},
        "events": [
            {
                "id": f"b-{seq:02d}",
                "seq": seq,
                "timestamp": f"2026-12-29T10:{seq:02d}:00Z",
                "topicId": "topic:pin",
                "topicRevision": 1,
                "kind": "history",
                "participantId": "human:owner",
                "participantRole": "owner",
                "summary": summary,
                "queue": "next",
                "consentState": "granted",
                "control": control,
                "metricValue": 50.0,
            }
        ],
    }


def _pr8_single(summary: str, *, seq: int = 1, action: str = "") -> dict[str, Any]:
    rec: dict[str, Any] = {
        "id": f"b-{seq:02d}",
        "seq": seq,
        "timestamp": f"2026-12-29T10:{seq:02d}:00Z",
        "kind": "history",
        "participantId": "human:owner",
        "role": "owner",
        "topicId": "topic:pin",
        "topicRevision": 1,
        "topicState": "next",
        "consent": "granted",
        "progress": 50.0,
        "summary": summary,
    }
    if action:
        rec["action"] = action
    return rec


class ConversationAtlasDockuriManifestTests(unittest.TestCase):
    def test_manifest_is_strict_read_only_and_secret_free(self) -> None:
        raw_text = MANIFEST_PATH.read_text(encoding="utf-8")
        self.assertNotIn("/home/", raw_text)
        self.assertNotIn("/Users/", raw_text)

        manifest = _load_strict(MANIFEST_PATH)
        findings: list[dict[str, str]] = []
        journal_projection._scan_sensitive(manifest, "", findings)
        self.assertEqual(findings, [])

        self.assertEqual(manifest["schema"], "wellmanifest.dockuri/manifest/v1")
        self.assertEqual(manifest["app"], "wellmanifest-conversation-atlas")
        self.assertEqual(manifest["authority"], "catalog_only_no_execution_grant")
        self.assertIs(manifest["grants_execution_authority"], False)

        ops = manifest["operations"]
        self.assertGreaterEqual(len(ops), 4)
        self.assertEqual(len({op["id"] for op in ops}), len(ops))
        self.assertEqual(len({op["uri"] for op in ops}), len(ops))

        for op in ops:
            self.assertTrue(op["uri"].startswith("proc://wellmanifest-conversation-atlas/"))
            self.assertTrue(op["effects"])
            self.assertTrue(set(op["effects"]).issubset({"read", "pure"}))
            self.assertNotIn("write", op["effects"])
            self.assertNotIn("exec", op["effects"])
            self.assertNotIn("network", op["effects"])
            self.assertIn("inputSchema", op)
            self.assertIn("outputSchema", op)
            self.assertTrue(callable(_load_callable(op["runtimeRef"])))

    def test_manifest_declares_all_four_expected_pure_operations(self) -> None:
        manifest = _load_strict(MANIFEST_PATH)
        expected = {
            "validate_view": "standard/atlas_view_check.py:validate_view",
            "project_journal": "standard/journal_projection.py:project_journal",
            "project_urtlog_records": "src/urtlog_projector.py:project_urtlog_records",
            "build_viewer_html": "src/viewer/build.py:build",
        }
        actual = {op["id"]: op["runtimeRef"] for op in manifest["operations"]}
        for op_id, runtime_ref in expected.items():
            self.assertEqual(actual.get(op_id), runtime_ref)

    def test_project_bottleneck_atlas_manifest_smoke(self) -> None:
        manifest = _load_strict(MANIFEST_PATH)
        entry = next(
            (op for op in manifest["operations"] if op["id"] == "project_bottleneck_atlas"),
            None,
        )
        if entry is None:
            return
        self.assertEqual(
            entry["uri"],
            "proc://wellmanifest-conversation-atlas/project-bottleneck-atlas/v1",
        )
        self.assertEqual(
            entry["runtimeRef"],
            "src/bottleneck_projection.py:project_bottleneck_atlas",
        )
        self.assertEqual(entry["effects"], ["pure"])
        self.assertIs(entry["inputSchema"]["additionalProperties"], False)
        self.assertIs(entry["outputSchema"]["additionalProperties"], False)
        out_props = entry["outputSchema"]["properties"]
        self.assertEqual(
            out_props["schema"],
            {"const": "wellmanifest.conversation-atlas/bottleneck-view/v1"},
        )
        self.assertEqual(out_props["authority"], {"const": "advisory_only"})
        self.assertEqual(out_props["grants_execution_authority"], {"const": False})
        self.assertEqual(out_props["auto_import"], {"const": False})
        self.assertEqual(out_props["acceptance_granted"], {"const": False})
        self.assertEqual(out_props["production_gate"], {"const": "HOLD"})

        sample_input = {
            "window_id": "w-smoke-r657",
            "scope_repos": ["wellmanifest/conversation-atlas"],
            "items": [
                {
                    "item_id": "b-smoke-1",
                    "repo": "wellmanifest/conversation-atlas",
                    "stage": "TESTED",
                    "impact": "delays evidence binding",
                    "evidence_refs": [{"ref": "uribus:evt-1", "sha256": "a" * 64}],
                    "blocker": "missing_evidence_ref",
                    "owner": "validator",
                    "proposal": "bind receipt digest",
                    "status": "CONFIRMED_SYMPTOM",
                }
            ],
        }
        jsonschema.validate(sample_input, entry["inputSchema"])
        fn = _load_callable(entry["runtimeRef"])
        result = fn(**sample_input)
        jsonschema.validate(result, entry["outputSchema"])
        self.assertTrue(result["valid"])
        self.assertEqual(result["authority"], "advisory_only")
        self.assertIs(result["grants_execution_authority"], False)
        self.assertIs(result["auto_import"], False)
        self.assertIs(result["acceptance_granted"], False)
        self.assertEqual(result["production_gate"], "HOLD")


class ProjectorBoundaryDivergencePins(unittest.TestCase):
    def test_shared_redaction_core_enforces_symmetric_secret_and_pii_protection(self) -> None:
        gh_pat = "github_pat_" + ("Z" * 24)
        bearer = "Bearer " + ("t" * 16)
        phone = "+48 501 234 567"

        # Both projectors share standard/redaction_core.py:
        # PR #9 rejects fail-closed and PR #8 masks into [REDACTED].
        for sensitive in (gh_pat, bearer, phone):
            pr9_view, pr9_report = journal_projection.project_journal(
                _pr9_single(f"Entry contains {sensitive}")
            )
            self.assertIsNone(pr9_view)
            self.assertEqual(pr9_report["status"], "HOLD")
            self.assertIn("ATLAS-PROJ-REDACTION", {f["code"] for f in pr9_report["findings"]})

            pr8 = urtlog_projector.project_urtlog_records(
                [_pr8_single(f"Entry contains {sensitive}")], view_id="boundary-pin-view"
            )
            self.assertNotIn(sensitive, pr8["view"]["events"][0]["summary"])
            self.assertIn("[REDACTED]", pr8["view"]["events"][0]["summary"])
            self.assertGreaterEqual(pr8["redactionCount"], 1)

        # ISO timestamps must not trigger phone-number false positives in either projector.
        iso_summary = "Synced snapshot at 2026-12-29T10:01:00Z cleanly"
        pr9_ok_view, pr9_ok_report = journal_projection.project_journal(_pr9_single(iso_summary))
        self.assertIsNotNone(pr9_ok_view)
        self.assertEqual(pr9_ok_report["status"], "READY")
        self.assertEqual(pr9_ok_view["events"][0]["summary"], iso_summary)

        pr8_ok = urtlog_projector.project_urtlog_records(
            [_pr8_single(iso_summary)], view_id="boundary-pin-view"
        )
        self.assertEqual(pr8_ok["view"]["events"][0]["summary"], iso_summary)
        self.assertEqual(pr8_ok["redactionCount"], 0)

    def test_sequence_gap_synthetic_injection_vs_no_synthetic_event(self) -> None:
        pr8_recs = [
            _pr8_single("First", seq=1),
            _pr8_single("Third after missing second", seq=3),
        ]
        pr8 = urtlog_projector.project_urtlog_records(pr8_recs, view_id="gap-pin")
        self.assertTrue(pr8["hold"])
        self.assertIn("ATLAS-SEQ-GAP", pr8["holdReasons"])
        pr8_event_ids = [ev["id"] for ev in pr8["view"]["events"]]
        self.assertEqual(pr8_event_ids, ["b-01", "gap-001", "b-03"])

        pr9_doc = _pr9_single("First", seq=1)
        pr9_doc["events"].append(_pr9_single("Third after missing second", seq=3)["events"][0])
        pr9_view, pr9_report = journal_projection.project_journal(pr9_doc)
        self.assertEqual(pr9_report["status"], "HOLD")
        self.assertIn("ATLAS-PROJ-SEQ-GAP", {f["code"] for f in pr9_report["findings"]})
        self.assertIsNotNone(pr9_view)
        self.assertEqual([ev["id"] for ev in pr9_view["events"]], ["b-01", "b-03"])

    def test_report_schemas_are_disjoint_and_digests_normalize_via_projection_core(self) -> None:
        self.assertNotEqual(
            urtlog_projector.REPORT_SCHEMA,
            journal_projection.REPORT_SCHEMA,
        )
        self.assertEqual(
            urtlog_projector.REPORT_SCHEMA,
            "wellmanifest.conversation-atlas/urtlog-parity-report/v1",
        )
        self.assertEqual(
            journal_projection.REPORT_SCHEMA,
            "wellmanifest.conversation-atlas/projection-report/v1",
        )

        pr8 = urtlog_projector.project_urtlog_records(
            [_pr8_single("Digest check", seq=1)], view_id="digest-pin"
        )
        pr8_report = urtlog_projector.build_view_report_parity(pr8)
        _, pr9_report = journal_projection.project_journal(
            _pr9_single("Digest check", seq=1)
        )

        self.assertEqual(
            pr8_report["schema"],
            "wellmanifest.conversation-atlas/urtlog-parity-report/v1",
        )
        self.assertEqual(
            pr9_report["schema"],
            "wellmanifest.conversation-atlas/projection-report/v1",
        )

        # PR #8 keeps bare 64-hex viewSha256 for compatibility and adds viewSha256Prefixed.
        self.assertRegex(pr8_report["viewSha256"], HEX64_RE)
        self.assertEqual(pr8_report["viewSha256Prefixed"], "sha256:" + pr8_report["viewSha256"])
        self.assertTrue(pr9_report["viewSha256"].startswith("sha256:"))
        self.assertRegex(pr9_report["viewSha256"].removeprefix("sha256:"), HEX64_RE)

        # Shared normalization handles both bare and prefixed digests and fails closed on invalid input.
        self.assertEqual(
            projection_core.normalize_sha256_hex(pr9_report["viewSha256"]),
            pr9_report["viewSha256"].removeprefix("sha256:"),
        )
        self.assertEqual(
            projection_core.format_sha256_prefixed(pr8_report["viewSha256"]),
            pr8_report["viewSha256Prefixed"],
        )
        self.assertEqual(
            projection_core.format_sha256_prefixed(pr9_report["viewSha256"]),
            pr9_report["viewSha256"],
        )
        with self.assertRaises(ValueError):
            projection_core.normalize_sha256_hex("sha256:not-hex")
        with self.assertRaises(ValueError):
            projection_core.format_sha256_prefixed("ABCDEF" + ("0" * 58))
        with self.assertRaises(TypeError):
            projection_core.normalize_sha256_hex(123)  # type: ignore[arg-type]

        # Ensure project_urtlog_records() remains strictly conformant with operations/dockuri.json.
        manifest = _load_strict(MANIFEST_PATH)
        op = next(item for item in manifest["operations"] if item["id"] == "project_urtlog_records")
        jsonschema.validate(pr8, op["outputSchema"])

        # Disjoint report schemas carry their own distinct top-level key sets.
        self.assertIn("eventCount", pr8_report)
        self.assertIn("holdReasons", pr8_report)
        self.assertNotIn("status", pr8_report)
        self.assertIn("status", pr9_report)
        self.assertIn("findings", pr9_report)
        self.assertNotIn("holdReasons", pr9_report)


if __name__ == "__main__":
    unittest.main()
