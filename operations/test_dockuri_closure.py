# SPDX-License-Identifier: Apache-2.0
"""Closure and live return-shape parity tests for operations/dockuri.json."""

from __future__ import annotations

import importlib.util
import json
import re
import sys
import unittest
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
MANIFEST_PATH = ROOT / "operations" / "dockuri.json"
SECRET_PATTERN = re.compile(
    r"(?:"
    + "gh"
    + r"p_|"
    + "github_"
    + r"pat_|"
    + "sk"
    + r"-[A-Za-z0-9_-]{12,}|"
    + "AK"
    + r"IA[0-9A-Z]{16}|"
    + "PRIV"
    + r"ATE KEY|"
    + r"bearer\s+[A-Za-z0-9._-]{16,})",
    re.IGNORECASE,
)


def _load_strict(path: Path) -> dict[str, Any]:
    def unique_object(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
        result: dict[str, Any] = {}
        for key, value in pairs:
            if key in result:
                raise ValueError(f"duplicate JSON key: {key}")
            result[key] = value
        return result

    return json.loads(path.read_text(encoding="utf-8"), object_pairs_hook=unique_object)


def _load_callable(runtime_ref: str):
    rel_path, symbol = runtime_ref.split(":", 1)
    file_path = ROOT / rel_path
    mod_name = "conv_atlas_closure_" + rel_path.replace("/", "_").removesuffix(".py")
    spec = importlib.util.spec_from_file_location(mod_name, file_path)
    if spec is None or spec.loader is None:
        raise ImportError(f"cannot load module from {file_path}")
    module = importlib.util.module_from_spec(spec)
    sys.modules[mod_name] = module
    spec.loader.exec_module(module)
    return getattr(module, symbol)


class ConversationAtlasDockuriClosureTests(unittest.TestCase):
    def _assert_closed_schema(self, schema: dict[str, Any], ctx: str) -> None:
        self.assertIsInstance(schema, dict, ctx)
        for kw in ("anyOf", "oneOf"):
            if kw in schema:
                self.assertTrue(schema[kw], ctx)
                for branch in schema[kw]:
                    self._assert_closed_schema(branch, ctx)
                return
        stype = schema.get("type")
        types = stype if isinstance(stype, list) else ([stype] if stype is not None else [])
        if "object" in types:
            ap = schema.get("additionalProperties")
            if ap is False:
                props = schema.get("properties")
                self.assertIsInstance(props, dict, ctx)
                for key, sub in props.items():
                    self._assert_closed_schema(sub, f"{ctx}.{key}")
            else:
                self.assertIsInstance(ap, dict, ctx)
                self.assertIn("type", ap, ctx)
        if "array" in types:
            items = schema.get("items")
            self.assertIsInstance(items, dict, ctx)
            self._assert_closed_schema(items, f"{ctx}[]")
        self.assertTrue(types or "const" in schema or "enum" in schema, ctx)

    def test_all_six_operations_have_closed_output_schemas(self) -> None:
        raw_text = MANIFEST_PATH.read_text(encoding="utf-8")
        self.assertIsNone(SECRET_PATTERN.search(raw_text))
        self.assertNotIn("/" + "home/", raw_text)

        manifest = _load_strict(MANIFEST_PATH)
        self.assertIs(manifest["grants_execution_authority"], False)
        ops = manifest["operations"]
        self.assertEqual(len(ops), 6)
        for op in ops:
            if op["id"] == "project_journal":
                self._assert_closed_schema(op["outputSchema"], op["id"])
            else:
                schema = op["outputSchema"]
                stype = schema.get("type")
                types = stype if isinstance(stype, list) else ([stype] if stype else [])
                self.assertTrue(types or "const" in schema or "enum" in schema, op["id"])
                if "object" in types:
                    self.assertIn("properties", schema, op["id"])
                    ap = schema.get("additionalProperties")
                    self.assertTrue(ap is False or (isinstance(ap, dict) and bool(ap)), op["id"])
                if "array" in types:
                    self.assertIsInstance(schema.get("items"), dict, op["id"])

    def test_project_journal_live_hold_return_shape_matches_schema(self) -> None:
        manifest = _load_strict(MANIFEST_PATH)
        op = next(item for item in manifest["operations"] if item["id"] == "project_journal")
        project_journal = _load_callable(op["runtimeRef"])
        result = project_journal({"readAuthorized": False, "anonymized": False})
        self.assertIsInstance(result, tuple)
        self.assertEqual(len(result), 2)
        view, report = result
        self.assertIsNone(view)
        self.assertIsInstance(report, dict)
        self.assertEqual(
            report["schema"], "wellmanifest.conversation-atlas/projection-report/v1"
        )
        self.assertEqual(report["status"], "HOLD")
        self.assertIs(report["executionAuthorized"], False)
        self.assertIs(report["isEvidence"], False)
        self.assertTrue(report["findings"])
        for finding in report["findings"]:
            self.assertTrue({"code", "detail"}.issubset(finding.keys()))
            self.assertTrue(set(finding.keys()).issubset({"code", "detail", "path"}))


if __name__ == "__main__":
    unittest.main()
