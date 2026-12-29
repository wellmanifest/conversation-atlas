# SPDX-License-Identifier: Apache-2.0
"""Tests for read-only Conversation Atlas bottleneck projection (Atlas r6.56)."""

from __future__ import annotations

import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SRC_DIR = ROOT / "src"
if str(SRC_DIR) not in sys.path:
    sys.path.insert(0, str(SRC_DIR))

from bottleneck_projection import (
    BOTTLENECK_ATLAS_SCHEMA,
    project_bottleneck_atlas,
    render_bottleneck_markdown,
)

SHA_A = "a" * 64
SHA_B = "b" * 64
SHA_C = "c" * 64


def _item(**overrides: object) -> dict[str, object]:
    base: dict[str, object] = {
        "item_id": "bn-001",
        "repo": "wellmanifest/urg",
        "stage": "EVIDENCE_BOUND",
        "impact": "89 priority criteria missing evidenceRef",
        "evidence_refs": [{"ref": "urg:audit/r656", "sha256": SHA_A}],
        "blocker": "missing_evidence_ref",
        "owner": "owner:wellmanifest",
        "proposal": "Attach versioned proof bytes for one P01 criterion first.",
        "status": "CONFIRMED_SYMPTOM",
    }
    base.update(overrides)
    return base


def _assert_hold(test: unittest.TestCase, proj: dict[str, object]) -> None:
    test.assertEqual(proj["schema"], BOTTLENECK_ATLAS_SCHEMA)
    test.assertEqual(proj["authority"], "advisory_only")
    test.assertIs(proj["grants_execution_authority"], False)
    test.assertIs(proj["auto_import"], False)
    test.assertIs(proj["acceptance_granted"], False)
    test.assertEqual(proj["production_gate"], "HOLD")


class BottleneckProjectionTests(unittest.TestCase):
    def test_valid_projection_separates_symptoms_hypotheses_and_renders_markdown(self) -> None:
        scope = ["wellmanifest/urg", "wellmanifest/report"]
        items = [
            _item(),
            _item(
                item_id="bn-002",
                repo="wellmanifest/report",
                stage="MERGED",
                impact="30 PR/h with 0 accepted criteria",
                evidence_refs=[],
                blocker="missing_independent_verifier",
                status="HYPOTHESIS",
            ),
            _item(
                item_id="bn-003",
                repo="wellmanifest/report",
                stage="UNKNOWN",
                impact="live bridge unavailable",
                evidence_refs=[],
                blocker="env_unreachable",
                status="HOLD",
            ),
        ]
        derivatives = [
            {
                "artifact_ref": "lane-b/pytest.log",
                "original_sha256": SHA_A,
                "redacted_derivative_sha256": SHA_B,
                "redaction_applied": True,
            }
        ]
        first = project_bottleneck_atlas(
            window_id="r6.56-w1",
            scope_repos=scope,
            items=items,
            derivative_checksums=derivatives,
            previous_window_digest=f"sha256:{SHA_C}",
        )
        second = project_bottleneck_atlas(
            window_id="r6.56-w1",
            scope_repos=list(reversed(scope)),
            items=items,
            derivative_checksums=derivatives,
            previous_window_digest=SHA_C,
        )
        self.assertIs(first["valid"], True)
        self.assertEqual(first["findings"], [])
        self.assertEqual(first["view_digest"], second["view_digest"])
        self.assertEqual(len(first["confirmed_symptoms"]), 1)
        self.assertEqual(len(first["causal_hypotheses"]), 1)
        self.assertEqual(len(first["unknown_or_hold"]), 1)
        self.assertEqual(first["by_stage"], {"EVIDENCE_BOUND": 1, "MERGED": 1, "UNKNOWN": 1})
        self.assertEqual(len(first["derivative_lineage"]), 1)
        _assert_hold(self, first)

        md = render_bottleneck_markdown(first)
        self.assertIn("production_gate: HOLD", md)
        self.assertIn("CONFIRMED_SYMPTOM", md)
        self.assertIn("HYPOTHESIS", md)
        self.assertIn("Redacted Derivative Lineage", md)
        self.assertIn(SHA_B, md)

    def test_confirmed_symptom_requires_evidence_ref(self) -> None:
        proj = project_bottleneck_atlas(
            window_id="r6.56-w2",
            scope_repos=["wellmanifest/urg"],
            items=[_item(evidence_refs=[])],
        )
        self.assertIs(proj["valid"], False)
        self.assertIn("confirmed_symptom_requires_evidence", proj["findings"])
        _assert_hold(self, proj)

    def test_out_of_scope_repo_rejected(self) -> None:
        proj = project_bottleneck_atlas(
            window_id="r6.56-w3",
            scope_repos=["wellmanifest/urg"],
            items=[_item(repo="other/repo")],
        )
        self.assertIs(proj["valid"], False)
        self.assertIn("out_of_scope_repo", proj["findings"])
        _assert_hold(self, proj)

    def test_idempotent_dedup_and_conflicting_duplicate_item(self) -> None:
        dup_ok = project_bottleneck_atlas(
            window_id="r6.56-w4",
            scope_repos=["wellmanifest/urg"],
            items=[_item(), _item()],
        )
        self.assertIs(dup_ok["valid"], True)
        self.assertEqual(dup_ok["deduplicated_count"], 1)
        self.assertEqual(len(dup_ok["confirmed_symptoms"]), 1)

        dup_bad = project_bottleneck_atlas(
            window_id="r6.56-w4",
            scope_repos=["wellmanifest/urg"],
            items=[_item(), _item(impact="conflicting impact statement")],
        )
        self.assertIs(dup_bad["valid"], False)
        self.assertIn("duplicate_item_conflict", dup_bad["findings"])

    def test_rejects_invalid_derivative_checksum_and_leakage(self) -> None:
        same_hash = project_bottleneck_atlas(
            window_id="r6.56-w5",
            scope_repos=["wellmanifest/urg"],
            items=[_item()],
            derivative_checksums=[
                {
                    "artifact_ref": "lane-b/pytest.log",
                    "original_sha256": SHA_A,
                    "redacted_derivative_sha256": SHA_A,
                    "redaction_applied": True,
                }
            ],
        )
        self.assertIs(same_hash["valid"], False)
        self.assertIn("invalid_derivative_checksum", same_hash["findings"])

        fake_secret = "gh" + "p_" + "Z" * 24
        fake_home = "/h" + "ome/" + "demo_user/file"
        leaked = project_bottleneck_atlas(
            window_id="r6.56-w5",
            scope_repos=["wellmanifest/urg"],
            items=[_item(proposal=f"{fake_secret} {fake_home}")],
        )
        self.assertIs(leaked["valid"], False)
        self.assertIn("secret_pattern_detected", leaked["findings"])
        self.assertIn("host_path_leak", leaked["findings"])
        _assert_hold(self, leaked)


if __name__ == "__main__":
    unittest.main()
