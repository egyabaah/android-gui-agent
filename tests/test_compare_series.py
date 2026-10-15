"""Prove that historical comparisons use frozen inputs and the first actual attempt."""

import copy
import hashlib
import json
import shutil
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from support import ROOT, TEST_TMP, symlink_or_skip

sys.path.insert(0, str(ROOT / "scripts"))
import compare_series  # noqa: E402

from gui_agent import report  # noqa: E402
from gui_agent.runner import canonical_hash  # noqa: E402
from gui_agent.tasks import ALL_TASKS, make_plan  # noqa: E402


def write_json(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, sort_keys=True) + "\n", encoding="utf-8")


class ComparisonTests(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(dir=TEST_TMP))
        self.addCleanup(shutil.rmtree, self.tmp)
        self.config = {"provider": "anthropic", "model": "fixture-model", "max_steps": 80}
        self.manifest = self.freeze("candidate", "c" * 64)
        self.collection = self.attempt(self.manifest, "first", "2026-10-15T10:00:00+00:00")
        self.index = self.publish([self.collection], "candidate-report")

    def freeze(self, name, source, task="MarkorCreateNote", params=None, config=None):
        params = params or {"note": "synthetic"}
        row = {
            "case_id": f"final-{task}-201",
            "phase": "final",
            "task": task,
            "trial": 1,
            "seed": 201,
            "variant": "baseline",
            "pair_order": 1,
            "provider": "anthropic",
            "requested_model": "fixture-model",
            "params": params,
            "params_sha256": canonical_hash(params),
            "status": "pending",
        }
        document = {
            "format": "GUI_EXPERIMENT_V1",
            "state": "frozen_inputs_not_results",
            "source_sha256": source,
            "androidworld_revision": "a" * 40,
            "configuration": config or self.config,
            "rows": [row],
        }
        path = self.tmp / f"{name}.json"
        write_json(path, document)
        Path(str(path) + ".sha256").write_text(hashlib.sha256(path.read_bytes()).hexdigest())
        return path

    def attempt(self, manifest, name, utc, score=1.0):
        frozen = json.loads(manifest.read_text())
        digest = hashlib.sha256(manifest.read_bytes()).hexdigest()
        inputs = copy.deepcopy(frozen)
        inputs["rows"][0]["source_manifest_sha256"] = digest
        row = {
            **inputs["rows"][0],
            "attempt_id": name,
            "run_directory": f"attempts/{name}",
            "status": "evaluated" if score is not None else "aborted",
            "verifier_score": score,
            "verifier_success": score == 1,
            "agent_claimed_complete": True,
            "success": score == 1,
            "recording": {"present": True, "file": "recording.webm"},
        }
        metadata = {
            "code_sha256": frozen["source_sha256"],
            "androidworld_revision": frozen["androidworld_revision"],
            "configuration": frozen["configuration"],
            "source_manifest_sha256": digest,
            "inputs_sha256": canonical_hash(inputs),
        }
        root = self.tmp / "collections" / name
        write_json(root / "inputs.json", inputs)
        write_json(root / "results.json", {"metadata": metadata, "rows": [row]})
        write_json(root / row["run_directory"] / "result.json", row)
        (root / row["run_directory"] / "trace.jsonl").write_text("")
        (root / row["run_directory"] / "recording.webm").write_bytes(b"fixture video")
        (root / "attempts.jsonl").write_text(
            json.dumps(
                {
                    "event": "started",
                    "attempt_id": name,
                    "case_id": row["case_id"],
                    "variant": row["variant"],
                    "utc": utc,
                }
            )
            + "\n"
        )
        return root

    def publish(self, collections, name):
        path = self.tmp / name / "index.json"
        write_json(path, report.build(collections))
        return path

    def audit(self, manifests=None, roots=None, indexes=None):
        return compare_series.audit(
            manifests or [self.manifest], roots or [self.tmp / "collections"], indexes or [self.index]
        )

    def test_audited_result_binds_actual_attempt_to_the_frozen_manifest(self):
        audited = self.audit()
        self.assertEqual(len(audited["rows"]), 1)
        self.assertEqual(audited["rows"][0]["outcome"], "PASS")
        self.assertEqual(audited["rows"][0]["attempt_id"], "first")
        self.assertEqual(audited["rows"][0]["source_sha256"], "c" * 64)

    def test_parameter_tampering_in_actual_attempt_is_refused(self):
        path = self.collection / "attempts/first/result.json"
        row = json.loads(path.read_text())
        row["params"] = {"note": "different actual input"}
        write_json(path, row)
        with self.assertRaisesRegex(ValueError, "params|attempt"):
            self.audit()

    def test_collection_cannot_claim_a_different_freeze(self):
        path = self.collection / "results.json"
        document = json.loads(path.read_text())
        document["metadata"]["source_manifest_sha256"] = "0" * 64
        write_json(path, document)
        with self.assertRaisesRegex(ValueError, "manifest"):
            self.audit()

    def test_the_first_failure_is_counted_even_when_a_later_attempt_passes(self):
        path = self.collection / "results.json"
        doc = json.loads(path.read_text())
        doc["rows"][0].update(verifier_score=0.0, verifier_success=False, success=False)
        write_json(path, doc)
        write_json(self.collection / "attempts/first/result.json", doc["rows"][0])
        later = self.attempt(self.manifest, "later", "2026-10-15T11:00:00+00:00")
        index = self.publish([later, self.collection], "both")
        audited = self.audit(indexes=[index])
        self.assertEqual(audited["rows"][0]["attempt_id"], "first")
        self.assertEqual(audited["rows"][0]["outcome"], "FAIL")
        self.assertEqual(audited["not_counted_attempts"], ["later"])

    def test_omitting_an_earlier_failed_collection_is_refused(self):
        later = self.attempt(self.manifest, "later", "2026-10-15T11:00:00+00:00")
        index = self.publish([later], "omitted-first")
        with self.assertRaisesRegex(ValueError, "collection|first"):
            self.audit(indexes=[index])

    def test_a_started_attempt_without_a_result_is_not_silently_dropped(self):
        with (self.collection / "attempts.jsonl").open("a") as handle:
            handle.write(
                json.dumps(
                    {
                        "event": "started",
                        "attempt_id": "orphan",
                        "case_id": "final-MarkorCreateNote-201",
                        "variant": "baseline",
                        "utc": "2026-10-15T09:00:00+00:00",
                    }
                )
                + "\n"
            )
        with self.assertRaisesRegex(ValueError, "orphan|result"):
            self.audit()

    def test_duplicate_published_rows_are_refused(self):
        index = json.loads(self.index.read_text())
        index["rows"].append(copy.deepcopy(index["rows"][0]))
        write_json(self.index, index)
        with self.assertRaisesRegex(ValueError, "duplicate|Duplicate"):
            self.audit()

    def test_missing_verifier_score_stays_unverified(self):
        row = json.loads((self.collection / "attempts/first/result.json").read_text())
        row.update(status="aborted", verifier_score=None, verifier_success=None)
        write_json(self.collection / "attempts/first/result.json", row)
        path = self.collection / "results.json"
        doc = json.loads(path.read_text())
        doc["rows"] = [row]
        write_json(path, doc)
        index = self.publish([self.collection], "unverified")
        audited = self.audit(indexes=[index])
        self.assertEqual(audited["rows"][0]["outcome"], "UNVERIFIED")
        self.assertIsNone(audited["rows"][0]["verifier_score"])

    def reference(self, params=None, config=None):
        manifest = self.freeze("reference", "r" * 64, params=params, config=config)
        root = self.attempt(manifest, "reference", "2026-10-08T10:00:00+00:00")
        index = self.publish([root], "reference-report")
        return self.audit([manifest], [root], [index])

    def test_matching_historical_inputs_allow_a_different_runtime_source(self):
        candidate = self.audit()
        comparison = compare_series.compare(self.reference(), candidate)
        self.assertEqual(comparison["matched_count"], 1)
        self.assertEqual(comparison["new_count"], 0)
        self.assertEqual(comparison["matched"][0]["transition"], "PASS → PASS")

    def test_same_case_name_with_changed_parameters_is_not_a_matched_comparison(self):
        candidate = self.audit()
        with self.assertRaisesRegex(ValueError, "params"):
            compare_series.compare(self.reference(params={"note": "different"}), candidate)

    def test_a_changed_historical_budget_is_not_a_matched_comparison(self):
        candidate = self.audit()
        with self.assertRaisesRegex(ValueError, "configuration"):
            compare_series.compare(self.reference(config={**self.config, "max_steps": 81}), candidate)

    def test_new_tasks_are_separate_from_the_historical_matched_rows(self):
        extra = self.freeze("new-task", "c" * 64, task="ExpenseAddMultipleFromMarkor")
        root = self.attempt(extra, "expense", "2026-10-15T12:00:00+00:00")
        index = self.publish([root], "expense-report")
        candidate = self.audit([self.manifest, extra], indexes=[self.index, index])
        comparison = compare_series.compare(self.reference(), candidate)
        self.assertEqual(comparison["matched_count"], 1)
        self.assertEqual(comparison["new_count"], 1)
        self.assertEqual(comparison["new"][0]["task"], "ExpenseAddMultipleFromMarkor")

    def test_an_absolute_trace_outside_the_raw_collection_is_refused(self):
        external = self.tmp / "external-trace.jsonl"
        external.write_text("{}\n")
        path = self.collection / "results.json"
        doc = json.loads(path.read_text())
        doc["rows"][0]["trace"] = str(external)
        write_json(path, doc)
        write_json(self.collection / "attempts/first/result.json", doc["rows"][0])
        index = self.publish([self.collection], "external-trace-report")
        with self.assertRaisesRegex(ValueError, "path|escape|trace"):
            self.audit(indexes=[index])

    def test_a_trace_symlink_outside_the_raw_collection_is_refused(self):
        external = self.tmp / "external-trace.jsonl"
        external.write_text("{}\n")
        trace = self.collection / "attempts/first/trace.jsonl"
        trace.unlink()
        symlink_or_skip(self, trace, external)
        index = self.publish([self.collection], "symlink-trace-report")
        with self.assertRaisesRegex(ValueError, "path|escape|trace"):
            self.audit(indexes=[index])

    def test_duplicate_raw_results_cannot_masquerade_as_a_later_attempt(self):
        path = self.collection / "results.json"
        doc = json.loads(path.read_text())
        doc["rows"].append(copy.deepcopy(doc["rows"][0]))
        write_json(path, doc)
        index = self.publish([self.collection], "duplicated-raw-report")
        with self.assertRaisesRegex(ValueError, "[Dd]uplicate"):
            self.audit(indexes=[index])

    def test_extra_historical_seed_is_not_labelled_a_new_task(self):
        candidate = self.audit()
        extra = copy.deepcopy(candidate["rows"][0])
        extra.update(seed=202, trial=2, case_id="final-MarkorCreateNote-202")
        candidate["rows"].append(extra)
        with self.assertRaisesRegex(ValueError, "new.task|historical task"):
            compare_series.compare(self.reference(), candidate)

    def protocol_comparison(self):
        standard = {
            "max_steps": 80,
            "max_model_requests": 80,
            "max_ui_actions": 60,
            "policy_seconds": 900,
            "attempt_seconds": 1500,
        }
        osmand = {
            "max_steps": 160,
            "max_model_requests": 160,
            "max_ui_actions": 120,
            "policy_seconds": 2400,
            "attempt_seconds": 3000,
        }
        rows = make_plan("claude-haiku-5-5", tasks=ALL_TASKS) + make_plan(
            "claude-haiku-5-5", tasks=["MarkorCreateNoteAndSms"], phase="confirmation"
        )
        for row in rows:
            row.update(
                configuration=osmand if row["task"] == "OsmAndTrack" else standard,
                params_sha256="fixture-hash",
                androidworld_revision="a" * 40,
                outcome="PASS",
                attempt_id=row["case_id"] + row["variant"],
            )
        reference = [copy.deepcopy(r) for r in rows if r["task"] not in ALL_TASKS[3:]]
        return compare_series.compare({"rows": reference}, {"rows": rows})

    def test_declared_series4_cohorts_and_budgets_validate(self):
        compare_series.validate_series4(self.protocol_comparison())

    def test_series4_cannot_replace_osmand_with_more_historical_cases(self):
        comparison = self.protocol_comparison()
        for row in comparison["candidate"]["rows"]:
            if row["task"] == "OsmAndTrack":
                row["task"] = "MarkorCreateNote"
                row["seed"] += 20
        with self.assertRaisesRegex(ValueError, "cohort|identit"):
            compare_series.validate_series4(comparison)

    def test_series4_osmand_budget_cannot_silently_change(self):
        comparison = self.protocol_comparison()
        row = next(r for r in comparison["candidate"]["rows"] if r["task"] == "OsmAndTrack")
        row["configuration"] = {**row["configuration"], "max_steps": 80}
        with self.assertRaisesRegex(ValueError, "budget|configuration"):
            compare_series.validate_series4(comparison)
