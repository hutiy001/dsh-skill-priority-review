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

    def test_invention_stage_must_be_independently_confirmed(self):
        unknown_rows = module._strict_check_case({"type": "发明", "first_action": "no",
                                                   "pre_review": "no", "bilateral": "no",
                                                   "request_date": "2026-10-01"})
        stage = next(x for x in unknown_rows if x["item"].startswith("第四条第（一）项：实质审查阶段"))
        self.assertEqual(stage["status"], "unknown")
        fail_rows = module._strict_check_case({"type": "发明", "first_action": "no",
                                                "substantive_exam": False, "pre_review": "no",
                                                "bilateral": "no", "request_date": "2026-10-01"})
        stage_fail = next(x for x in fail_rows if x["item"].startswith("第四条第（一）项：实质审查阶段"))
        self.assertEqual(stage_fail["status"], "fail")

    def test_narrative_is_not_evidence(self):
        result = module._strict_judge({"grounds": [3], "request_date": "2026-10-01",
                                       "evidence": "已产业化实施"}, [], [], "技术方案")
        self.assertEqual(result["grounds"][3][0], "needs_material")
        self.assertEqual(result["level"], "MAYBE")

    def test_invalid_date_is_unknown_not_old_law(self):
        result = module._strict_judge({"grounds": [1], "request_date": "2026-02-31",
                                       "type": "实用新型", "applicants_count": 1,
                                       "pre_review": "no", "bilateral": "no"}, [], [], "")
        self.assertEqual(result["level"], "MAYBE")
        date_row = next(x for x in result["formal"] if x.get("item") == "施行日期")
        self.assertEqual(date_row["status"], "unknown")

    def test_old_law_does_not_fall_through_to_new_law(self):
        result = module._strict_judge({"grounds": [1], "request_date": "2026-08-01",
                                       "type": "实用新型"}, [], [], "")
        self.assertEqual(result["level"], "UNKNOWN")


if __name__ == "__main__":
    unittest.main()
