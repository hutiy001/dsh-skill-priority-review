"""Regression tests for known unsafe legacy verdict shortcuts."""
import importlib.util
from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[1]
MODULE_PATH = ROOT / "assets/priority-review/adapters/strict_legacy_cli.py"
spec = importlib.util.spec_from_file_location("strict_legacy_cli", MODULE_PATH)
module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(module)


class LegacyGuardTests(unittest.TestCase):
    def test_missing_applicant_count_is_unknown(self):
        rows = module._strict_check_case({"type": "实用新型", "grounds": [], "request_date": "2026-10-01"})
        item = next(x for x in rows if x["item"].startswith("第九条"))
        self.assertEqual(item["status"], "unknown")

    def test_article_eight_general_rule_is_not_absolute_fail(self):
        rows = module._strict_check_case({"type": "实用新型", "divisional": "yes",
                                         "same_day_utility": "no", "already_accelerated": "no",
                                         "applicants_count": 1, "electronic": "yes",
                                         "recommended": "yes", "request_date": "2026-10-01"})
        item = next(x for x in rows if x["item"].startswith("第八条第（一）项"))
        self.assertEqual(item["status"], "unknown")

    def test_narrative_is_not_evidence(self):
        result = module._strict_judge({"grounds": [3], "request_date": "2026-10-01",
                                       "evidence": "已产业化实施"}, [], [], "技术方案")
        self.assertEqual(result["grounds"][3][0], "needs_material")
        self.assertEqual(result["level"], "MAYBE")

    def test_old_law_does_not_fall_through_to_new_law(self):
        result = module._strict_judge({"grounds": [1], "request_date": "2026-08-01",
                                       "type": "实用新型"}, [], [], "")
        self.assertEqual(result["level"], "UNKNOWN")


if __name__ == "__main__":
    unittest.main()
