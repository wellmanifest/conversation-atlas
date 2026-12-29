"""Check historical wellmanifest/conversation-atlas/at-01 evidence against the exact source merge."""

import hashlib
import json
import os
import subprocess
import unittest
from pathlib import Path


class HistoricalEvidenceTests(unittest.TestCase):
    def test_pr9_evidence_matches_reviewed_merge(self):
        repo_root = Path(__file__).resolve().parents[1]

        def unique_keys(pairs):
            obj = dict(pairs)
            if len(obj) != len(pairs):
                raise ValueError("Duplicate JSON key")
            return obj

        raw = (repo_root / "docs/evidence/PR-9.json").read_text(encoding="utf-8")
        doc = json.loads(raw, object_pairs_hook=unique_keys)
        self.assertEqual(
            doc["schema"], "wellmanifest.urg/criterion-evidence-record/v1alpha1"
        )
        self.assertEqual(doc["repository"], "wellmanifest/conversation-atlas")
        self.assertEqual(doc["task_ref"], "wellmanifest/conversation-atlas/at-01")
        self.assertEqual(doc["pr_number"], 9)
        self.assertEqual(
            doc["pr_url"], "https://github.com/wellmanifest/conversation-atlas/pull/9"
        )
        self.assertEqual(doc["head_sha"], "1c5b6d8a811224dee1893d72a4cd2d38ce1c1eab")
        self.assertEqual(
            doc["merge_commit"], "8b081e2ff61ed6fb95753055d2630bf9d164393f"
        )
        self.assertEqual(doc["review_id"], "PRR_kwDOWgucZ88AAAABhgPN1Q")
        self.assertEqual(
            set(doc["fixture_files"]),
            {
                "src/viewer/build.py",
                "standard/journal_projection.py",
            },
        )
        for rel_path, expected_sha in doc["fixture_files"].items():
            # Read the file as merged, even if a later commit changed it.
            ref = doc["merge_commit"] + ":" + rel_path
            source = subprocess.check_output(
                ["git", "--no-replace-objects", "cat-file", "blob", ref],
                cwd=repo_root,
                env={**os.environ, "GIT_NO_LAZY_FETCH": "1"},
            )
            self.assertEqual(hashlib.sha256(source).hexdigest(), expected_sha, ref)

        records = doc["evidence_records"]
        self.assertEqual(len(records), 2)
        for record in records:
            self.assertEqual(record["criterion_version"], 1)
            self.assertTrue(
                record["criterion_sha256"].startswith(
                    record["criterion_id"].rsplit(":", 1)[1]
                )
            )
            self.assertNotEqual(record["actor"], record["verifier_actor"])
            self.assertIs(record["authority"], False)
            self.assertIs(record["acceptance_granted"], False)
            self.assertEqual(record["production_gate"], "HOLD")
