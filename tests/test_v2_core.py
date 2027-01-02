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
from core.case_manager import CaseManager
from engines.evidence_engine import assess_ground
from engines.legal_engine import evaluate as evaluate_legal
from engines.ipc_engine import validate_ipc, match_code, map_ipc_codes
from engines.document_engine import parse_document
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

    def test_legal_engine_uses_source_verified_preview_but_blocks_final_verdict(self):
        registry = ROOT / "assets/priority-review/data/legal/registry.json"
        facts = {
            "case_type": {"value": "invention", "verification_status": "user_confirmed"},
            "claimed_grounds": {"value": ["A5_1"], "verification_status": "user_confirmed"},
            "substantive_exam": {"value": True, "verification_status": "user_confirmed"},
            "first_action_issued": {"value": False, "verification_status": "user_confirmed"},
            "pre_review_fast_track": {"value": False, "verification_status": "user_confirmed"},
            "bilateral_multilateral_track": {"value": False, "verification_status": "user_confirmed"},
        }
        result = evaluate_legal("2026-10-01", "invention", facts, str(registry))
        self.assertEqual(result["rule_set_id"], "CN-PRIORITY-2026-85")
        self.assertTrue(result["status"].startswith("PROVISIONAL_"))
        self.assertFalse(result["final_legal_conclusion_allowed"])

    def test_100_synthetic_variants_never_claim_final_legal_conclusion(self):
        registry = ROOT / "assets/priority-review/data/legal/registry.json"
        case_types = ["invention", "utility_model", "design", "reexamination", "invalidation"]
        dates = ["2026-08-31", "2026-09-01"]
        for index in range(100):
            case_type = case_types[index % len(case_types)]
            request_date = dates[(index // len(case_types)) % len(dates)]
            grounds = (["A6_1"] if case_type == "invalidation" and request_date == "2026-09-01"
                       else (["A4_1"] if case_type == "invalidation" else
                             (["A3_1"] if request_date == "2026-08-31" else ["A5_1"])))
            facts = {"case_type": {"value": case_type, "verification_status": "user_confirmed"},
                     "claimed_grounds": {"value": grounds, "verification_status": "user_confirmed"}}
            result = evaluate_legal(request_date, case_type, facts, str(registry))
            self.assertFalse(result["final_legal_conclusion_allowed"], msg=f"variant {index}")
            self.assertTrue(result["status"].startswith("PROVISIONAL_"), msg=f"variant {index}")

    def test_transition_selects_2017_for_pre_cutover_requests(self):
        registry = ROOT / "assets/priority-review/data/legal/registry.json"
        facts = {"case_type": {"value": "utility_model", "verification_status": "user_confirmed"},
                 "claimed_grounds": {"value": ["A3_1"], "verification_status": "user_confirmed"}}
        result = evaluate_legal("2026-08-31", "utility_model", facts, str(registry))
        self.assertEqual(result["rule_set_id"], "CN-PRIORITY-2017-76")
        self.assertFalse(result["final_legal_conclusion_allowed"])

    def test_new_rule_scope_exclusion_is_not_misreported_as_merits_failure(self):
        registry = ROOT / "assets/priority-review/data/legal/registry.json"
        facts = {"case_type": {"value": "utility_model", "verification_status": "user_confirmed"},
                 "claimed_grounds": {"value": ["A5_1"], "verification_status": "user_confirmed"},
                 "pre_review_fast_track": {"value": True, "verification_status": "user_confirmed"}}
        result = evaluate_legal("2026-10-01", "utility_model", facts, str(registry))
        finding = next(x for x in result["findings"] if x["rule_id"] == "2026-A4-EXCLUSION-PRE")
        self.assertEqual(finding["status"], "NOT_APPLICABLE")
        self.assertEqual(result["preliminary_status"], "NOT_APPLICABLE")

    def test_article_five_ground_does_not_apply_to_invalidation(self):
        registry = ROOT / "assets/priority-review/data/legal/registry.json"
        facts = {"case_type": {"value": "invalidation", "verification_status": "user_confirmed"},
                 "claimed_grounds": {"value": ["A5_1"], "verification_status": "user_confirmed"}}
        result = evaluate_legal("2026-10-01", "invalidation", facts, str(registry))
        finding = next(x for x in result["findings"] if x["rule_id"] == "2026-A5-1")
        self.assertEqual(finding["status"], "NOT_APPLICABLE")

    def test_article_nine_consent_is_limited_to_relevant_grounds(self):
        registry = ROOT / "assets/priority-review/data/legal/registry.json"
        facts = {"case_type": {"value": "invalidation", "verification_status": "user_confirmed"},
                 "claimed_grounds": {"value": ["A6_3"], "verification_status": "user_confirmed"},
                 "relevant_party_count": {"value": 3, "verification_status": "user_confirmed"}}
        result = evaluate_legal("2026-10-01", "invalidation", facts, str(registry))
        finding = next(x for x in result["findings"] if x["rule_id"] == "2026-A9-CONSENT")
        self.assertEqual(finding["status"], "NOT_APPLICABLE")

    def test_2017_invalidation_consent_accepts_either_all_requesters_or_all_patentees(self):
        registry = ROOT / "assets/priority-review/data/legal/registry.json"
        facts = {"case_type": {"value": "invalidation", "verification_status": "user_confirmed"},
                 "claimed_grounds": {"value": ["A4_1"], "verification_status": "user_confirmed"},
                 "requester_role": {"value": "party", "verification_status": "user_confirmed"},
                 "all_invalidation_requesters_consented": {"value": True, "verification_status": "user_confirmed"}}
        result = evaluate_legal("2026-08-31", "invalidation", facts, str(registry))
        finding = next(x for x in result["findings"] if x["rule_id"] == "2017-A5-CONSENT-INVALIDATION")
        self.assertEqual(finding["status"], "PASS")

    def test_third_party_invalidation_requester_must_match_article_six_ground(self):
        registry = ROOT / "assets/priority-review/data/legal/registry.json"
        base = {"case_type": {"value": "invalidation", "verification_status": "user_confirmed"},
                "claimed_grounds": {"value": ["A6_2"], "verification_status": "user_confirmed"},
                "requester_role": {"value": "local_ip_office", "verification_status": "user_confirmed"},
                "request_reason_provided": {"value": True, "verification_status": "user_confirmed"}}
        result = evaluate_legal("2026-10-01", "invalidation", base, str(registry))
        third_party = next(x for x in result["findings"] if x["rule_id"] == "2026-A11-THIRD-PARTY-REQUEST")
        self.assertEqual(third_party["status"], "FAIL")
        base["claimed_grounds"] = {"value": ["A6_1"], "verification_status": "user_confirmed"}
        result = evaluate_legal("2026-10-01", "invalidation", base, str(registry))
        third_party = next(x for x in result["findings"] if x["rule_id"] == "2026-A11-THIRD-PARTY-REQUEST")
        self.assertEqual(third_party["status"], "PASS")

    def test_false_materials_are_a_hard_block_and_recommendation_reason_is_checked(self):
        registry = ROOT / "assets/priority-review/data/legal/registry.json"
        facts = {"case_type": {"value": "utility_model", "verification_status": "user_confirmed"},
                 "claimed_grounds": {"value": ["A5_2"], "verification_status": "user_confirmed"},
                 "false_material_submitted": {"value": True, "verification_status": "reviewer_verified"},
                 "recommended": {"value": True, "verification_status": "user_confirmed"},
                 "recommendation_reason_provided": {"value": False, "verification_status": "user_confirmed"}}
        result = evaluate_legal("2026-10-01", "utility_model", facts, str(registry))
        false_material = next(x for x in result["findings"] if x["rule_id"] == "2026-A13-FALSE-MATERIAL")
        reason = next(x for x in result["findings"] if x["rule_id"] == "2026-A13-RECOMMENDATION-REASON")
        self.assertEqual(false_material["status"], "FAIL")
        self.assertEqual(reason["status"], "FAIL")

    def test_article_eight_is_a_risk_not_an_absolute_fail(self):
        registry = ROOT / "assets/priority-review/data/legal/registry.json"
        facts = {"case_type": {"value": "utility_model", "verification_status": "user_confirmed"},
                 "claimed_grounds": {"value": ["A5_1"], "verification_status": "user_confirmed"},
                 "divisional_parent_accelerated": {"value": True, "verification_status": "user_confirmed"}}
        result = evaluate_legal("2026-10-01", "utility_model", facts, str(registry))
        finding = next(x for x in result["findings"] if x["rule_id"] == "2026-A8-1")
        self.assertEqual(finding["status"], "RISK")

    def test_ipc_crosswalk_fails_closed_until_reviewed(self):
        crosswalk = ROOT / "assets/priority-review/data/ipc/crosswalk-2027.01.json"
        result = map_ipc_codes(["H04L9/40"], "IPC 2020.01", "IPC 2027.01", str(crosswalk))
        self.assertEqual(result["status"], "UNAVAILABLE")
        self.assertEqual(result["unmapped_codes"], ["H04L9/40"])

    def test_ipc_engine_validates_and_matches_hierarchy(self):
        self.assertTrue(validate_ipc("H04L9/40"))
        self.assertFalse(validate_ipc("Z99Z99/99"))
        self.assertTrue(match_code("H04L9*", "H04L9/40"))

    def test_evidence_passes_only_after_source_location_and_review(self):
        verified = {"evidence_id": "E2", "evidence_type": "implementation",
                    "source_document_id": "DOC2", "source_hash": "sha256:" + "b" * 64,
                    "source_location": {"page": 1}, "extraction_status": "extracted",
                    "authenticity_status": "verified", "relevance_status": "relevant",
                    "review_status": "accepted", "supports_ground_ids": ["A5_3"]}
        result = assess_ground("A5_3", ["implementation"], [verified])
        self.assertEqual(result["status"], "SUFFICIENT")

    def test_evidence_rule_requires_accepted_source_and_location(self):
        registry = ROOT / "assets/priority-review/data/legal/registry.json"
        facts = {"case_type": {"value": "utility_model", "verification_status": "user_confirmed"},
                 "claimed_grounds": {"value": ["A5_2"], "verification_status": "user_confirmed"}}
        pending = [{"evidence_id": "P1", "evidence_type": "priority_request_form",
                    "source_document_id": "D1", "source_hash": "sha256:" + "c" * 64,
                    "source_location": {"page": 1}, "extraction_status": "extracted",
                    "authenticity_status": "unknown", "relevance_status": "relevant",
                    "review_status": "pending"},
                   {"evidence_id": "P2", "evidence_type": "ground_supporting_material",
                    "source_document_id": "D2", "source_hash": "sha256:" + "d" * 64,
                    "source_location": {"page": 2}, "extraction_status": "extracted",
                    "authenticity_status": "verified", "relevance_status": "relevant",
                    "review_status": "accepted"}]
        result = evaluate_legal("2026-10-01", "utility_model", facts, str(registry), pending)
        finding = next(x for x in result["findings"] if x["rule_id"] == "2026-A11-APPLICATION-DOCS")
        self.assertEqual(finding["status"], "UNKNOWN")

    def test_evidence_requires_real_verified_source(self):
        pending = {"evidence_id": "E1", "evidence_type": "implementation",
                   "source_document_id": "DOC1", "source_hash": "sha256:" + "a" * 64,
                   "source_location": {"page": 2}, "extraction_status": "extracted",
                   "authenticity_status": "unknown", "relevance_status": "relevant",
                   "review_status": "pending", "supports_ground_ids": ["A5_3"]}
        result = assess_ground("A5_3", ["implementation"], [pending])
        self.assertEqual(result["status"], "UNKNOWN")

    def test_case_manager_freezes_baseline_and_creates_immutable_revision(self):
        with tempfile.TemporaryDirectory() as temp:
            manager = CaseManager(JsonRepository(temp))
            case = manager.create_case("CASE-MGR", "invention", "2026-10-01")
            case["facts"] = [{"fact_id": "F1", "fact_key": "substantive_exam",
                              "value": True, "verification_status": "user_confirmed"}]
            case["claimed_grounds"] = ["A5_1"]
            case["evidence"] = [{"evidence_id": "EV1"}]
            baseline = manager.freeze_baseline(case)
            self.assertEqual(baseline["case_version"], 1)
            self.assertTrue(baseline["snapshot_hash"].startswith("sha256:"))
            self.assertEqual(baseline["snapshot"]["claimed_grounds"], ["A5_1"])
            self.assertEqual(len(baseline["snapshot"]["evidence"]), 1)
            revised = manager.revise_case(case, {"ipc_codes": ["H04L9/40"]})
            self.assertEqual(revised["case_version"], 2)
            stored = manager.repository.get("cases", "CASE-MGR-v1")
            self.assertEqual(stored["case_version"], 1)
            with self.assertRaises(ValueError):
                manager.revise_case(case, {"case_id": "OTHER"})

    def test_document_engine_hashes_local_text(self):
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "application.txt"
            path.write_text("IPC: H04L9/40", encoding="utf-8")
            result = parse_document(str(path))
            self.assertEqual(result["media_type"], "txt")
            self.assertTrue(result["source_hash"].startswith("sha256:"))

    def test_docx_table_content_is_preserved_in_extracted_text(self):
        try:
            from docx import Document
        except ImportError:
            self.skipTest("optional python-docx dependency not installed")
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "application.docx"
            document = Document()
            document.add_paragraph("说明书正文")
            table = document.add_table(rows=1, cols=2)
            table.cell(0, 0).text = "权利要求参数"
            table.cell(0, 1).text = "0.5-2.0mm"
            document.save(str(path))
            result = parse_document(str(path))
            self.assertIn("说明书正文", result["text"])
            self.assertIn("权利要求参数", result["text"])
            self.assertIn("0.5-2.0mm", result["text"])
            self.assertEqual(result["pages"][0]["tables"][0]["table"], 1)

    def test_evaluation_service_produces_provisional_snapshot_and_gates(self):
        from engines.evaluation_service import evaluate_case
        case = {"case_id": "E2E-1", "case_version": 1, "case_type": "utility_model",
                "request_date": "2026-10-01", "claimed_grounds": ["A5_1"],
                "ipc_codes": ["H04L9/40"], "documents": [], "facts": {}}
        registry = ROOT / "assets/priority-review/data/legal/registry.json"
        manifest = ROOT / "assets/priority-review/data/source-manifest.json"
        with tempfile.TemporaryDirectory() as temp:
            repository = JsonRepository(temp)
            result = evaluate_case(case, str(registry), str(manifest), [], repository)
            stored = repository.get("evaluations", result["evaluation_id"])
            self.assertEqual(stored["evaluation_id"], result["evaluation_id"])
        self.assertFalse(result["final_legal_conclusion_allowed"])
        self.assertNotEqual(result["quality_gate"]["status"], "PASS")
        self.assertTrue(result["evaluation_id"])

    def test_evaluation_rejects_baseline_tampering(self):
        from engines.evaluation_service import evaluate_case
        case = {"case_id": "TAMPER-1", "case_version": 1, "case_type": "utility_model",
                "request_date": "2026-10-01", "claimed_grounds": ["A5_1"],
                "ipc_codes": [], "documents": [], "facts": {},
                "input_baseline_id": "0" * 64}
        registry = ROOT / "assets/priority-review/data/legal/registry.json"
        manifest = ROOT / "assets/priority-review/data/source-manifest.json"
        with self.assertRaises(ValueError):
            evaluate_case(case, str(registry), str(manifest), [])

    def test_evaluation_id_is_stable_for_same_frozen_inputs(self):
        from engines.evaluation_service import evaluate_case
        case = {"case_id": "STABLE-1", "case_version": 1, "case_type": "utility_model",
                "request_date": "2026-10-01", "claimed_grounds": ["A5_1"],
                "ipc_codes": ["H04L9/40"], "documents": [], "facts": {}}
        registry = ROOT / "assets/priority-review/data/legal/registry.json"
        manifest = ROOT / "assets/priority-review/data/source-manifest.json"
        first = evaluate_case(case, str(registry), str(manifest), [])
        second = evaluate_case(case, str(registry), str(manifest), [])
        self.assertEqual(first["evaluation_id"], second["evaluation_id"])

    def test_repeated_evaluation_with_repository_is_idempotent(self):
        from engines.evaluation_service import evaluate_case
        case = {"case_id": "IDEMPOTENT-1", "case_version": 1, "case_type": "utility_model",
                "request_date": "2026-10-01", "claimed_grounds": ["A5_1"],
                "ipc_codes": ["H04L9/40"], "documents": [], "facts": {}}
        registry = ROOT / "assets/priority-review/data/legal/registry.json"
        manifest = ROOT / "assets/priority-review/data/source-manifest.json"
        with tempfile.TemporaryDirectory() as temp:
            repository = JsonRepository(temp)
            first = evaluate_case(case, str(registry), str(manifest), [], repository)
            second = evaluate_case(case, str(registry), str(manifest), [], repository)
            self.assertEqual(second, first)
            self.assertEqual(second["created_at"], first["created_at"])
            self.assertEqual(len(list((Path(temp) / "evaluations").glob("*.json"))), 1)

    def test_markdown_report_is_traceable_to_rules_baseline_and_escapes_pipes(self):
        from engines.evaluation_service import evaluate_case
        from engines.report_engine import render_json, render_markdown
        case = {"case_id": "REPORT-1", "case_version": 1, "case_type": "utility_model",
                "request_date": "2026-10-01", "claimed_grounds": ["A5_1"],
                "ipc_codes": ["H04L9/40"], "documents": [], "facts": {}}
        registry = ROOT / "assets/priority-review/data/legal/registry.json"
        manifest = ROOT / "assets/priority-review/data/source-manifest.json"
        with tempfile.TemporaryDirectory() as temp:
            repository = JsonRepository(temp)
            snapshot = evaluate_case(case, str(registry), str(manifest), [], repository)
        report = render_markdown(snapshot)
        self.assertIn("规则ID | 条款", report)
        self.assertIn("输入基线ID", report)
        self.assertIn(snapshot["legal"]["rule_set_id"], report)
        for finding in snapshot["legal"]["findings"]:
            self.assertIn(finding["rule_id"], report)
        self.assertEqual(json.loads(render_json(snapshot)), snapshot)
        escaped = render_markdown({"case_id": "A|B", "legal": {"findings": [],
                                   "rule_set_id": "R|1"}, "evidence": [], "quality_gate": {"gates": []}})
        self.assertIn("R\\|1", escaped)

    def test_classification_does_not_cross_match_historical_ipc_editions(self):
        from engines.classification_engine import evaluate as evaluate_classification
        manifest = ROOT / "assets/priority-review/data/source-manifest.json"
        current = evaluate_classification(["H04L9/40"], "", str(manifest), "IPC 2027.01")
        self.assertEqual(current["status"], "PROVISIONAL_MATCHES")
        self.assertEqual(set(current["version_mismatches"]), {"green", "strategic", "digital"})
        green = evaluate_classification(["H04L9/40"], "", str(manifest), "IPC 2023")
        self.assertNotIn("green", green["version_mismatches"])
        self.assertIn("strategic", green["version_mismatches"])
        self.assertIn("digital", green["version_mismatches"])
        strategic = evaluate_classification(["H04L9/40"], "", str(manifest), "IPC 2020.01")
        self.assertNotIn("strategic", strategic["version_mismatches"])
        self.assertNotIn("strategic", strategic["baseline_conflicts"])

    def test_classification_reconciliation_script_exact_fixture(self):
        import subprocess
        local = json.loads((ROOT / "assets/priority-review/data/green.json").read_text(encoding="utf-8"))
        official_fixture = Path(tempfile.gettempdir()) / "priority-review-official-fixture.json"
        output = Path(tempfile.gettempdir()) / "priority-review-reconciliation-fixture.json"
        official_fixture.write_text(json.dumps(local["entries"], ensure_ascii=False), encoding="utf-8")
        try:
            result = subprocess.run([
                sys.executable, str(ROOT / "scripts/reconcile-classification.py"),
                "--table", "green", "--official", str(official_fixture),
                "--out", str(output)
            ], cwd=str(ROOT), capture_output=True, text=True, check=True)
            report = json.loads(output.read_text(encoding="utf-8"))
            self.assertTrue(report["exact_row_reconciliation"])
            self.assertEqual(report["matched_exact_rows"], len(local["entries"]))
            self.assertEqual(report["review_status"], "pending_independent_human_review")
        finally:
            official_fixture.unlink(missing_ok=True)
            output.unlink(missing_ok=True)

    def test_dataset_manifest_matches_bundled_counts(self):
        manifest = ROOT / "assets/priority-review/data/source-manifest.json"
        result = DataRegistry(str(manifest)).validate()
        self.assertEqual([x["entry_count"] for x in result["datasets"]], [201, 388, 584])
        self.assertEqual(result["source_verification"], "verified")
        self.assertFalse(result["reconciliation_complete"])
        strategic = next(x for x in result["datasets"] if x["dataset_id"] == "CN-STRATEGIC-EMERGING-2021")
        self.assertEqual(strategic["ipc_base"], "IPC 2020.01")
        self.assertEqual(strategic["ipc_base_verification"], "verified")
        self.assertEqual(result["datasets"][2]["official_statistics"]["technology_branches"], 585)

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

    def test_state_machine_persists_append_only_events(self):
        with tempfile.TemporaryDirectory() as temp:
            repository = JsonRepository(temp)
            workflow = CaseWorkflow("CASE-EVENT", repository=repository)
            workflow.transition("DOCUMENT_INGESTION", "test", "ingest")
            stored = repository.get("workflow-events", "CASE-EVENT-000001")
            self.assertEqual(stored["to_state"], "DOCUMENT_INGESTION")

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

    def test_unicode_and_space_object_ids_are_safe_and_reversible(self):
        with tempfile.TemporaryDirectory() as temp:
            repo = JsonRepository(temp)
            case_id = "中国 专利案件 2027 / A"
            # Path separators must be rejected rather than encoded.
            with self.assertRaises(RepositoryError):
                repo.put_immutable("cases", case_id, {"case_id": case_id})
            safe_case_id = "中国 专利案件 2027 A"
            repo.put_immutable("cases", safe_case_id, {"case_id": safe_case_id})
            self.assertEqual(repo.get("cases", safe_case_id)["case_id"], safe_case_id)
            wf1 = CaseWorkflow(safe_case_id, repository=repo)
            wf1.transition("DOCUMENT_INGESTION", "tester", "开始导入")
            # A newly instantiated workflow on the same case must not collide.
            wf2 = CaseWorkflow(safe_case_id, repository=repo)
            wf2.transition("DOCUMENT_INGESTION", "tester", "重新导入")
            self.assertEqual(repo.count_objects("workflow-events"), 2)

    def test_workflow_event_metadata_is_bounded_and_single_line(self):
        with tempfile.TemporaryDirectory() as temp:
            repo = JsonRepository(temp)
            wf = CaseWorkflow("LOG-BOUND", repository=repo)
            long_reason = "未公开权利要求全文：" + "A" * 1000 + "\nsecret-line"
            event = wf.transition("DOCUMENT_INGESTION", "actor", long_reason)
            self.assertLessEqual(len(event["reason"]), 200)
            self.assertNotIn("\n", event["reason"])


if __name__ == "__main__":
    unittest.main()
