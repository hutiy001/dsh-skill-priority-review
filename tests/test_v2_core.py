"""Dependency-free tests for v2 governance, evidence, arbitration and gates."""
import json
from pathlib import Path
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
import sys
sys.path.insert(0, str(ROOT / "assets/priority-review"))

from core.contracts import canonical_hash
from core.state_machine import CaseWorkflow, InvalidTransition
from core.version_manager import VersionManager
from engines.arbitration_engine import arbitrate
from governance.rule_registry import RuleRegistry, RuleRegistryError
from governance.data_registry import DataRegistry
from quality.quality_gate import evaluate_gates
from storage.json_repository import JsonRepository, RepositoryError


class V2CoreTests(unittest.TestCase):
    def test_canonical_hash_ignores_key_order(self):
        self.assertEqual(canonical_hash({"a": 1, "b": 2}), canonical_hash({"b": 2, "a": 1}))

    def test_rule_registry_refuses_unverified_rules(self):
        path = ROOT / "assets/priority-review/data/legal/registry.json"
        registry = RuleRegistry(str(path))
        with self.assertRaises(RuleRegistryError):
            registry.select("2026-10-01", "invention")

    def test_rule_registry_rejects_invalid_date(self):
        registry = RuleRegistry(str(ROOT / "assets/priority-review/data/legal/registry.json"))
        with self.assertRaises(RuleRegistryError):
            registry.select("2026-02-31", "invention")

    def test_dataset_manifest_matches_bundled_counts(self):
        manifest = ROOT / "assets/priority-review/data/source-manifest.json"
        result = DataRegistry(str(manifest)).validate()
        self.assertEqual([x["entry_count"] for x in result["datasets"]], [201, 388, 584])
        self.assertEqual(result["source_verification"], "unverified")

    def test_arbitration_surfaces_conflict(self):
        result = arbitrate([
            {"engine": "legal", "findings": [{"claim_id": "R1", "status": "PASS"}]},
            {"engine": "ai", "findings": [{"claim_id": "R1", "status": "FAIL"}]},
        ])
        self.assertEqual(result["status"], "NEEDS_HUMAN_REVIEW")
        self.assertEqual(result["conflicts"][0]["claim_id"], "R1")

    def test_ai_cannot_claim_to_mutate_rules(self):
        result = arbitrate([{"engine": "ai", "mutates_deterministic_result": True}])
        self.assertEqual(result["status"], "NEEDS_HUMAN_REVIEW")

    def test_missing_gate_is_not_pass(self):
        result = evaluate_gates({"G1_DOCUMENT": [{"status": "PASS"}]})
        self.assertEqual(result["status"], "BLOCKED")
        self.assertEqual(result["gates"][1]["status"], "UNKNOWN")

    def test_state_machine_rejects_skipping_fact_confirmation(self):
        workflow = CaseWorkflow("CASE-STATE")
        with self.assertRaises(InvalidTransition):
            workflow.transition("EVALUATION_FROZEN", "test", "skip gates")
        workflow.transition("DOCUMENT_INGESTION", "test", "start")
        self.assertEqual(workflow.state, "DOCUMENT_INGESTION")

    def test_versions_are_independent_and_ordered(self):
        versions = VersionManager()
        self.assertEqual(versions.new_case_version(), 1)
        self.assertEqual(versions.new_evaluation_version(), 1)
        self.assertEqual(versions.new_report_version(), 1)
        self.assertEqual(versions.new_case_version(), 2)
        self.assertEqual(versions.snapshot()["evaluation_version"], 1)

    def test_immutable_repository_and_path_validation(self):
        with tempfile.TemporaryDirectory() as temp:
            repo = JsonRepository(temp)
            repo.put_immutable("cases", "CASE-1", {"version": 1})
            with self.assertRaises(RepositoryError):
                repo.put_immutable("cases", "CASE-1", {"version": 2})
            with self.assertRaises(RepositoryError):
                repo.put_immutable("../outside", "CASE-2", {})


if __name__ == "__main__":
    unittest.main()
