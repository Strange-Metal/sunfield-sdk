from __future__ import annotations

import copy
import json
import sys
import unittest
from pathlib import Path

SKILL_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(SKILL_DIR / "scripts"))

from check_ergonomics_and_sag import evaluate_spec


class ParametricDeskFitTests(unittest.TestCase):
    def test_default_walnut_desk_passes_all_checks(self) -> None:
        spec = json.loads((SKILL_DIR / "examples" / "walnut_desk.json").read_text(encoding="utf-8"))
        res = evaluate_spec(spec)
        self.assertTrue(res["all_passed"])
        self.assertEqual(res["underside_apron_mm"], 656)
        self.assertLess(res["midspan_sag_mm"], 2.5)

    def test_deep_apron_triggers_chair_arm_clearance_failure(self) -> None:
        spec = json.loads((SKILL_DIR / "examples" / "walnut_desk.json").read_text(encoding="utf-8"))
        bad = copy.deepcopy(spec)
        bad["dimensions_mm"]["apron_height"] = 110
        res = evaluate_spec(bad)
        self.assertFalse(res["all_passed"])
        arm_check = next(c for c in res["checks"] if "Chair arm" in c["name"])
        self.assertFalse(arm_check["pass"])


if __name__ == "__main__":
    unittest.main()
