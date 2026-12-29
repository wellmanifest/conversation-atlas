# SPDX-License-Identifier: Apache-2.0
"""Tests for src/intersystem_artifact_projection.py (Atlas r6.59 item 5)."""

from __future__ import annotations

import hashlib
import sys
import unittest
from itertools import permutations
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SRC_DIR = ROOT / "src"
if str(SRC_DIR) not in sys.path:
    sys.path.insert(0, str(SRC_DIR))

from intersystem_artifact_projection import (
    INTERSYSTEM_ARTIFACT_PROJECTION_SCHEMA,
    project_intersystem_artifacts,
)


def _sha(text: str) -> str:
    return "sha256:" + hashlib.sha256(text.encode("utf-8")).hexdigest()


def _input_item(
    *,
    repo: str = "wellmanifest/urg",
    rel_path: str = "docs/README.md",
    artifact_id: str = "readme-doc",
    content_text: str = "# URG Docs\n",
    approved: bool = True,
    approval_ref: str = "approval://owner/r659",
    **extra: object,
) -> dict[str, object]:
    item: dict[str, object] = {
        "repo": repo,
        "rel_path": rel_path,
        "artifact_id": artifact_id,
        "content_text": content_text,
        "approved": approved,
        "approval_ref": approval_ref,
    }
    item.update(extra)
    return item


class IntersystemArtifactProjectionTests(unittest.TestCase):
    def test_two_repos_same_path_distinct_bytes_qualify_without_collision(self) -> None:
        item_a = _input_item(
            repo="wellmanifest/urg",
            rel_path="docs/README.md",
            artifact_id="readme-doc",
            content_text="# URG README\n",
        )
        item_b = _input_item(
            repo="wellmanifest/scope",
            rel_path="docs/README.md",
            artifact_id="readme-doc",
            content_text="# Scope README\n",
        )
        res = project_intersystem_artifacts(
            projection_id="atlas-r659-demo",
            approved_inputs=[item_a, item_b],
        )
        self.assertEqual(res["schema"], INTERSYSTEM_ARTIFACT_PROJECTION_SCHEMA)
        self.assertTrue(res["valid"])
        self.assertEqual(res["status"], "QUALIFIED")
        self.assertEqual(res["findings"], [])
        self.assertEqual(res["artifact_count"], 2)
        self.assertEqual(res["distinct_repo_count"], 2)
        self.assertEqual(res["deduplicated_count"], 0)
        self.assertTrue(res["deterministic_render"])
        self.assertEqual(
            res["cross_repo_shared_paths"],
            [
                {
                    "rel_path": "docs/README.md",
                    "repos": ["wellmanifest/scope", "wellmanifest/urg"],
                    "distinct_byte_digests": 2,
                    "status": "QUALIFIED_DISTINCT_REPOS",
                }
            ],
        )
        self.assertIn("<!-- GENERATED: read-only intersystem projection -->", res["rendered_markdown"])
        self.assertRegex(res["rendered_markdown_sha256"], r"^sha256:[0-9a-f]{64}$")
        self.assertRegex(res["report_digest"], r"^sha256:[0-9a-f]{64}$")
        self.assertEqual(res["authority"], "advisory_only")
        self.assertIs(res["grants_execution_authority"], False)
        self.assertIs(res["auto_publish"], False)
        self.assertIs(res["auto_import"], False)
        self.assertIs(res["acceptance_granted"], False)
        self.assertEqual(res["production_gate"], "HOLD")

    def test_input_order_permutation_invariance(self) -> None:
        item_a = _input_item(repo="wellmanifest/urg", rel_path="docs/README.md", content_text="A\n")
        item_b = _input_item(repo="wellmanifest/scope", rel_path="docs/README.md", content_text="B\n")
        res_ab = project_intersystem_artifacts(
            projection_id="perm-check",
            approved_inputs=[item_a, item_b],
        )
        res_ba = project_intersystem_artifacts(
            projection_id="perm-check",
            approved_inputs=[item_b, item_a],
        )
        self.assertEqual(res_ab["rendered_markdown"], res_ba["rendered_markdown"])
        self.assertEqual(res_ab["rendered_markdown_sha256"], res_ba["rendered_markdown_sha256"])
        self.assertEqual(res_ab["report_digest"], res_ba["report_digest"])

    def test_exact_duplicate_within_same_repo_deduplicates(self) -> None:
        item = _input_item()
        res = project_intersystem_artifacts(
            projection_id="dedupe-check",
            approved_inputs=[item, dict(item)],
        )
        self.assertTrue(res["valid"])
        self.assertEqual(res["artifact_count"], 1)
        self.assertEqual(res["deduplicated_count"], 1)

    def test_conflicting_provenance_never_selects_the_first_copy(self) -> None:
        original = _input_item(
            source_label="guide", license="Apache-2.0", visibility="public",
            baseline_sha256=_sha("previous"),
        )
        other_repo = _input_item(repo="wellmanifest/scope")
        for field, value in (
            ("visibility", "private"),
            ("license", "UNKNOWN"),
            ("source_label", "manual"),
            ("approval_ref", "alternative"),
            ("baseline_sha256", _sha("another previous version")),
            ("baseline_sha256", None),
        ):
            with self.subTest(field=field, value=value):
                changed = dict(original, **{field: value})
                reports = []
                for position in range(3):
                    batch = [original, original, other_repo]
                    batch.insert(position, changed)
                    result = project_intersystem_artifacts(
                        projection_id="conflict", approved_inputs=batch,
                    )
                    self.assertFalse(result["valid"])
                    self.assertEqual(result["status"], "HOLD")
                    self.assertEqual(result["findings"], ["same_repo_metadata_conflict"])
                    self.assertEqual(result["deduplicated_count"], 0)
                    self.assertEqual(result["artifact_count"], 1)
                    self.assertEqual(result["artifacts"][0]["repo"], other_repo["repo"])
                    self.assertNotIn(original["repo"], result["rendered_markdown"])
                    self.assertFalse(result["acceptance_granted"])
                    reports.append(result)
                self.assertEqual(reports[0], reports[1])
                self.assertEqual(reports[0], reports[2])

    def test_conflicting_path_or_id_leaves_no_arbitrary_winner(self) -> None:
        original = _input_item()
        for changed, expected in (
            (_input_item(content_text="changed"), "same_repo_path_byte_conflict"),
            (_input_item(artifact_id="different"), "same_repo_path_id_conflict"),
            (_input_item(rel_path="README.md"), "same_repo_artifact_id_collision"),
        ):
            with self.subTest(expected=expected):
                reports = [
                    project_intersystem_artifacts(projection_id="disputed", approved_inputs=batch)
                    for batch in ([original, changed], [changed, original])
                ]
                self.assertEqual(reports[0], reports[1])
                self.assertEqual(reports[0]["findings"], [expected])
                self.assertEqual(reports[0]["status"], "HOLD")
                self.assertEqual(reports[0]["artifacts"], [])

    def test_overlapping_id_and_path_conflicts_quarantine_every_disputed_row(self) -> None:
        entries = [
            _input_item(rel_path="README.md", artifact_id="a"),
            _input_item(rel_path="guide.md", artifact_id="a"),
            _input_item(rel_path="guide.md", artifact_id="b"),
            _input_item(rel_path="guide.md", artifact_id="b", visibility="private"),
        ]
        reports = [
            project_intersystem_artifacts(projection_id="chain", approved_inputs=batch)
            for batch in permutations(entries)
        ]
        self.assertTrue(all(report == reports[0] for report in reports))
        self.assertCountEqual(
            reports[0]["findings"],
            [
                "same_repo_artifact_id_collision",
                "same_repo_path_id_conflict",
                "same_repo_metadata_conflict",
            ],
        )
        self.assertEqual(reports[0]["artifacts"], [])
        self.assertEqual(reports[0]["deduplicated_count"], 0)

    def test_equivalent_provenance_still_deduplicates(self) -> None:
        original = _input_item(visibility="public", baseline_sha256=_sha("previous"))
        alias = dict(
            original,
            visibility=" PUBLIC ",
            source_label="wellmanifest/urg:docs/README.md",
            license="UNSPECIFIED",
            baseline_sha256=_sha("previous").removeprefix("sha256:"),
        )
        reports = [
            project_intersystem_artifacts(projection_id="aliases", approved_inputs=batch)
            for batch in ([original, alias], [alias, original])
        ]
        self.assertEqual(reports[0], reports[1])
        self.assertTrue(reports[0]["valid"])
        self.assertEqual(reports[0]["deduplicated_count"], 1)
        self.assertEqual(reports[0]["artifact_count"], 1)

    def test_same_repo_same_path_distinct_bytes_fails_closed(self) -> None:
        res = project_intersystem_artifacts(
            projection_id="conflict-check",
            approved_inputs=[
                _input_item(content_text="v1\n"),
                _input_item(content_text="v2\n"),
            ],
        )
        self.assertFalse(res["valid"])
        self.assertEqual(res["status"], "HOLD")
        self.assertIn("same_repo_path_byte_conflict", res["findings"])

    def test_same_repo_duplicate_artifact_id_on_distinct_paths_fails_closed(self) -> None:
        res = project_intersystem_artifacts(
            projection_id="id-collision",
            approved_inputs=[
                _input_item(rel_path="docs/a.md", artifact_id="dup"),
                _input_item(rel_path="docs/b.md", artifact_id="dup"),
            ],
        )
        self.assertFalse(res["valid"])
        self.assertIn("same_repo_artifact_id_collision", res["findings"])

    def test_rejects_unapproved_input_and_digest_mismatch(self) -> None:
        res = project_intersystem_artifacts(
            projection_id="approval-check",
            approved_inputs=[
                _input_item(approved=False),
                _input_item(rel_path="docs/missing-ref.md", artifact_id="a2", approval_ref=""),
                _input_item(
                    rel_path="docs/bad-sha.md",
                    artifact_id="a3",
                    content_text="real\n",
                    expected_sha256=_sha("other\n"),
                ),
            ],
        )
        self.assertFalse(res["valid"])
        self.assertIn("unapproved_static_input", res["findings"])
        self.assertIn("input_digest_mismatch", res["findings"])

    def test_rejects_path_traversal(self) -> None:
        res = project_intersystem_artifacts(
            projection_id="traversal-check",
            approved_inputs=[
                _input_item(rel_path="../escape.md", artifact_id="a1"),
                _input_item(rel_path="/etc/passwd", artifact_id="a2"),
            ],
        )
        self.assertFalse(res["valid"])
        self.assertIn("artifact_path_traversal_forbidden", res["findings"])

    def test_rejects_secret_host_path_and_luhn_pan_allows_non_luhn_id(self) -> None:
        fake_tok = "gh" + "p_" + ("A1b2" * 6)
        fake_host = "/h" + "ome/alice/project/file.md"
        luhn_pan = "4111" + (" 1111" * 3)
        bad = project_intersystem_artifacts(
            projection_id="leak-check",
            approved_inputs=[
                _input_item(content_text=f"{fake_tok}\n{fake_host}\n{luhn_pan}\n"),
            ],
        )
        self.assertFalse(bad["valid"])
        self.assertIn("secret_pattern_detected", bad["findings"])
        self.assertIn("host_path_leak", bad["findings"])
        self.assertIn("payment_card_pan_forbidden", bad["findings"])

        ok = project_intersystem_artifacts(
            projection_id="2026-1229-1506-57",
            approved_inputs=[_input_item(content_text="safe 2026-1229-1506-57\n")],
        )
        self.assertTrue(ok["valid"], ok["findings"])

    def test_source_label_license_visibility_and_drift_tracking(self) -> None:
        item_a = _input_item(
            repo="uritime/urireactor",
            rel_path="docs/README.md",
            artifact_id="urireactor:docs-readme",
            content_text="# Reactor\n",
            source_label="uritime/urireactor@39d5116",
            license="Apache-2.0",
            visibility="public",
            baseline_sha256=_sha("# Reactor\n"),
        )
        item_b = _input_item(
            repo="wellmanifest/scope",
            rel_path="docs/README.md",
            artifact_id="scope:docs-readme",
            content_text="# Scope v2\n",
            source_label="wellmanifest/scope@fdf2631",
            license="Apache-2.0",
            visibility="public",
            baseline_sha256=_sha("# Scope v1\n"),
        )
        res_ab = project_intersystem_artifacts(
            projection_id="r660-labels-drift",
            approved_inputs=[item_a, item_b],
        )
        res_ba = project_intersystem_artifacts(
            projection_id="r660-labels-drift",
            approved_inputs=[item_b, item_a],
        )
        self.assertTrue(res_ab["valid"], res_ab["findings"])
        self.assertEqual(res_ab["drift_summary"], {"match": 1, "drifted": 1, "untracked": 0})
        self.assertEqual(res_ab["visibility_scope"], ["public"])
        self.assertEqual(res_ab["license_scope"], ["Apache-2.0"])
        self.assertIs(res_ab["non_executable_markdown"], True)
        self.assertEqual(res_ab["rendered_markdown"], res_ba["rendered_markdown"])
        self.assertIn("| Source Label | License | Visibility | Drift |", res_ab["rendered_markdown"])
        self.assertIn("`uritime/urireactor@39d5116`", res_ab["rendered_markdown"])
        self.assertIn("`MATCH`", res_ab["rendered_markdown"])
        self.assertIn("`DRIFTED`", res_ab["rendered_markdown"])

    def test_rejects_invalid_visibility_and_bad_baseline_digest(self) -> None:
        res = project_intersystem_artifacts(
            projection_id="r660-bad-meta",
            approved_inputs=[
                _input_item(artifact_id="a1", visibility="world-writable"),
                _input_item(artifact_id="a2", rel_path="docs/b.md", baseline_sha256="not-a-sha256"),
            ],
        )
        self.assertFalse(res["valid"])
        self.assertEqual(res["status"], "HOLD")
        self.assertIn("invalid_artifact_visibility", res["findings"])
        self.assertIn("invalid_baseline_digest", res["findings"])

    def test_rejects_executable_markdown_while_allowing_fenced_code(self) -> None:
        bad = project_intersystem_artifacts(
            projection_id="r660-exec-md",
            approved_inputs=[
                _input_item(
                    artifact_id="a1",
                    content_text="Hello <script>alert(1)</script> [click](javascript:alert(1))\n",
                ),
            ],
        )
        self.assertFalse(bad["valid"])
        self.assertEqual(bad["status"], "HOLD")
        self.assertIs(bad["non_executable_markdown"], False)
        self.assertIn("executable_markdown_forbidden", bad["findings"])

        safe = project_intersystem_artifacts(
            projection_id="r660-fenced-md",
            approved_inputs=[
                _input_item(
                    artifact_id="a2",
                    content_text="Docs example:\n```html\n<script>demo()</script>\n```\n",
                ),
            ],
        )
        self.assertTrue(safe["valid"], safe["findings"])
        self.assertIs(safe["non_executable_markdown"], True)


if __name__ == "__main__":
    unittest.main()
