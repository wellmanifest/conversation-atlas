# SPDX-License-Identifier: Apache-2.0
"""Check v1 field discovery against the local, pure InterSystem reader."""

from __future__ import annotations

import hashlib
import json
import unittest
from pathlib import Path

from jsonschema import Draft202012Validator

from src.intersystem_artifact_projection import project_intersystem_artifacts

MANIFEST = Path(__file__).with_name("dockuri.json")


class InterSystemContractTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        operations = json.loads(MANIFEST.read_bytes())["operations"]
        (cls.op,) = (
            op for op in operations if op["id"] == "project_intersystem_artifacts"
        )
        for key in ("inputSchema", "outputSchema"):
            Draft202012Validator.check_schema(cls.op[key])

    def check_payload(self, rows):
        request = {"projection_id": "item-contract", "approved_inputs": rows}
        Draft202012Validator(self.op["inputSchema"]).validate(request)
        result = project_intersystem_artifacts(**request)
        Draft202012Validator(self.op["outputSchema"]).validate(result)
        self.assertEqual(self.op["effects"], ["pure"])
        self.assertEqual(result["production_gate"], "HOLD")
        for flag in (
            "auto_import",
            "auto_publish",
            "grants_execution_authority",
            "acceptance_granted",
        ):
            self.assertIs(result[flag], False)
        return result

    def test_mapper_can_discover_all_native_fields(self) -> None:
        rows = []
        for repo in ("wellmanifest/webpage", "wellmanifest/registry"):
            text = f"# {repo}\n"
            digest = hashlib.sha256(text.encode()).hexdigest()
            rows.append(
                {
                    "repo": repo,
                    "rel_path": "README.md",
                    "artifact_id": "readme",
                    "approved": True,
                    "approval_ref": "local-test-only",
                    "content_text": text,
                    "content_sha256": digest,
                    "expected_sha256": digest,
                    "baseline_sha256": digest,
                    "source_label": "manual",
                    "license": "Apache-2.0",
                    "visibility": "public",
                }
            )
        result = self.check_payload(rows)
        self.assertTrue(result["valid"])
        for schema, name, actual in (
            ("inputSchema", "approved_inputs", rows),
            ("outputSchema", "artifacts", result["artifacts"]),
            (
                "outputSchema",
                "cross_repo_shared_paths",
                result["cross_repo_shared_paths"],
            ),
        ):
            with self.subTest(field=name):
                self.assertTrue(actual)
                item = self.op[schema]["properties"][name]["items"]
                properties = item.get("properties", {})
                for row in actual:
                    self.assertEqual(set(properties), set(row))
                # Annotation-only subschemas keep the v1 validator's value space.
                self.assertEqual(set(item), {"type", "properties"})
                self.assertEqual(item["type"], "object")
                for prop in properties.values():
                    self.assertEqual(set(prop), {"description"})

    def test_malformed_v1_items_still_reach_the_native_hold(self) -> None:
        result = self.check_payload([{"repo": None, "approved": "invalid"}])
        self.assertEqual(result["status"], "HOLD")
        self.assertIn("invalid_artifact_input", result["findings"])
        self.assertEqual(result["artifacts"], [])
