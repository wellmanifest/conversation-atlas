"""Contract tests for wellmanifest/conversation-atlas (at-01)."""

from __future__ import annotations

import json
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "standard"))

from atlas_view_check import load_strict_json, validate_view


def _example() -> dict:
    return json.loads((ROOT / "examples/valid-view.json").read_text(encoding="utf-8"))


def _codes(view: dict) -> set[str]:
    return {item["code"] for item in validate_view(view)}


class AtlasViewTests(unittest.TestCase):
    def test_valid_presentation_and_side_by_side_layouts(self) -> None:
        self.assertEqual(validate_view(_example()), [])
        sbs = _example()
        sbs["layout"] = "side_by_side"
        for scale in ("hour", "day", "week", "month"):
            sbs["timeline"]["scale"] = scale
            self.assertEqual(validate_view(sbs), [])

    def test_missing_data_cannot_be_encoded_as_zero(self) -> None:
        bad_series = _example()
        bad_series["series"][1] = {
            "timestamp": "2026-12-25T11:00:00Z",
            "value": 0,
            "state": "missing",
        }
        self.assertIn("ATLAS-005", _codes(bad_series))

        bad_radar = _example()
        bad_radar["radar"]["dimensions"][1] = {
            "name": "uncertainty",
            "value": 0,
            "state": "missing",
        }
        self.assertIn("ATLAS-005", _codes(bad_radar))

    def test_enforces_linear_urt_fixed_axes_slider_and_non_evidence_flags(self) -> None:
        non_linear = _example()
        non_linear["timeline"]["linearUrt"] = False
        self.assertIn("ATLAS-001", _codes(non_linear))

        fast_slider = _example()
        fast_slider["timeline"]["playback"]["sliderMs"] = 50
        self.assertIn("ATLAS-001", _codes(fast_slider))

        unfixed = _example()
        unfixed["axes"]["fixed"] = False
        self.assertIn("ATLAS-001", _codes(unfixed))

        as_evidence = _example()
        as_evidence["isEvidence"] = True
        self.assertIn("ATLAS-001", _codes(as_evidence))

        bad_range = _example()
        bad_range["timeline"]["rangeStart"] = "2026-12-25T15:00:00Z"
        self.assertIn("ATLAS-002", _codes(bad_range))

        bad_axes = _example()
        bad_axes["axes"]["min"] = 100
        self.assertIn("ATLAS-003", _codes(bad_axes))

    def test_detects_unknown_participant_duplicate_legend_and_duplicate_json(self) -> None:
        bad_ev = _example()
        bad_ev["events"][0]["participantId"] = "ghost"
        self.assertIn("ATLAS-004", _codes(bad_ev))

        dup_leg = _example()
        dup_leg["legend"].append(dict(dup_leg["legend"][0]))
        self.assertIn("ATLAS-004", _codes(dup_leg))

        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp) / "dup.json"
            p.write_text('{"viewId":"a","viewId":"b"}', encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "duplicate JSON key"):
                load_strict_json(p)


if __name__ == "__main__":
    unittest.main()
