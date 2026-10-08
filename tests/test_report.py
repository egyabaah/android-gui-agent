"""Report: course run log, task x variant table, CSV/JSON (synthetic collections, no emulator)."""

import csv
import json
import os
import shutil
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(
    0, str(Path(__file__).resolve().parent)
)  # so "python -m unittest tests.<module>" finds support
from support import ROOT, TEST_TMP

sys.path.insert(0, str(ROOT / "src"))
from gui_agent import cli, report

CONFIG = {"provider": "vllm", "model": "qwen3.8-27b", "max_steps": 80, "text_only": False}


def row(task, trial, variant, attempt_id=None, **values):
    base = {
        "case_id": f"final-{task}-{200 + trial}",
        "phase": "final",
        "task": task,
        "trial": trial,
        "seed": 200 + trial,
        "variant": variant,
        "status": "pending",
        "provider": "vllm",
        "requested_model": "qwen3.8-27b",
    }
    if attempt_id:
        base.update(
            attempt_id=attempt_id,
            run_directory=f"attempts/{attempt_id}",
            trace="trace.jsonl",
            status="evaluated",
            stop_reason="agent_done",
            steps=9,
            ui_actions=8,
            model_requests=9,
            wall_seconds=120.0,
            agent_claimed_complete=True,
            recording={"present": True, "file": "recording.webm"},
        )
    return base | values


def write_collection(path, rows, started, traces=None, code="c0de"):
    path.mkdir(parents=True)
    metadata = {"configuration": CONFIG, "code_sha256": code}
    (path / "results.json").write_text(json.dumps({"metadata": metadata, "rows": rows}))
    events = [{"event": "started", "attempt_id": attempt, "utc": utc} for attempt, utc in started]
    (path / "attempts.jsonl").write_text("".join(json.dumps(event) + "\n" for event in events))
    for attempt, steps in (traces or {}).items():
        (path / "attempts" / attempt).mkdir(parents=True)
        lines = [
            json.dumps({"step": index, "model": {"usage": usage, "actual_model": "qwen3.8-27b"}})
            for index, usage in enumerate(steps, 1)
        ]
        (path / "attempts" / attempt / "trace.jsonl").write_text("\n".join(lines) + "\n")


def setUpModule():
    # cli.main loads ./.env, and the parser reads GUI_AGENT_* defaults from the environment.
    # Keep a developer's real .env (keys, provider) and shell settings out of these tests.
    clean = {key: value for key, value in os.environ.items() if not key.startswith("GUI_AGENT_")}
    for patcher in (
        patch.object(cli, "load_dotenv", return_value=[]),
        patch.dict(os.environ, clean, clear=True),
    ):
        patcher.start()
        unittest.addModuleCleanup(patcher.stop)


class ReportTests(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(dir=TEST_TMP))
        self.addCleanup(shutil.rmtree, self.tmp)
        self.first, self.rerun = self.tmp / "first", self.tmp / "rerun"
        usage = [{"prompt_tokens": 100, "completion_tokens": 10}, {"input_tokens": 50, "output_tokens": 5}]
        write_collection(
            self.first,
            [
                row(
                    "ContactsAddContact",
                    1,
                    "baseline",
                    "a1",
                    verifier_score=1.0,
                    verifier_success=True,
                    success=True,
                ),
                row(
                    "ContactsAddContact",
                    1,
                    "evidence_state",
                    "a2",
                    verifier_score=0.0,
                    verifier_success=False,
                ),
                row(
                    "MarkorCreateNoteAndSms",
                    1,
                    "baseline",
                    "a3",
                    status="aborted",
                    recording={"present": False},
                ),
                row(
                    "MarkorCreateNoteAndSms",
                    1,
                    "evidence_state",
                    "a5",
                    verifier_score=0.5,
                    verifier_success=False,
                ),
                row("MarkorCreateNote", 1, "baseline"),
            ],
            [
                ("a1", "2026-10-08T10:00:00+00:00"),
                ("a2", "2026-10-08T10:05:00+00:00"),
                ("a3", "2026-10-08T10:10:00+00:00"),
                ("a5", "2026-10-08T10:12:00+00:00"),
            ],
            {"a1": usage},
        )
        write_collection(
            self.rerun,
            [row("MarkorCreateNoteAndSms", 1, "baseline", "a4", verifier_score=1.0, verifier_success=True)],
            [("a4", "2026-10-08T11:00:00+00:00")],
        )
        self.annotations = self.tmp / "annotations.csv"

    def build(self):
        return report.build([self.first, self.rerun], annotations=self.annotations)

    def test_first_started_attempt_counts_and_outcomes_stay_separate(self):
        result = self.build()
        outcomes = {(r["task"], r["variant"]): (r["attempt_id"], r["outcome"]) for r in result["rows"]}
        self.assertEqual(outcomes[("ContactsAddContact", "baseline")], ("a1", "PASS"))
        self.assertEqual(outcomes[("ContactsAddContact", "evidence_state")], ("a2", "FAIL"))
        self.assertEqual(outcomes[("MarkorCreateNoteAndSms", "baseline")], ("a3", "UNVERIFIED"))
        self.assertEqual(outcomes[("MarkorCreateNoteAndSms", "evidence_state")], ("a5", "PARTIAL"))
        self.assertEqual(outcomes[("MarkorCreateNote", "baseline")], (None, "NOT_RUN"))
        self.assertEqual([r["attempt_id"] for r in result["not_counted"]], ["a4"])
        first = result["rows"][0]
        self.assertEqual(
            (first["tokens_in"], first["tokens_out"], first["recording"]),
            (150, 15, "first/attempts/a1/recording.webm"),  # POSIX paths on every OS
        )
        aborted = outcomes[("MarkorCreateNoteAndSms", "baseline")]
        self.assertEqual(
            next(r for r in result["rows"] if r["attempt_id"] == aborted[0])["recording"], "missing"
        )

    def test_summary_counts_by_task_and_variant(self):
        summary = {(s["task"], s["variant"]): s for s in self.build()["summary"]}
        contacts = summary[("ContactsAddContact", "baseline")]
        self.assertEqual((contacts["runs"], contacts["verifier_pass"], contacts["agent_success"]), (1, 1, 1))
        self.assertEqual((contacts["median_steps"], contacts["tokens_in"]), (9, 150))
        sms = summary[("MarkorCreateNoteAndSms", "baseline")]
        self.assertEqual((sms["verifier_pass"], sms["unverified"], sms["missing_video"]), (0, 1, 1))
        self.assertEqual(summary[("MarkorCreateNoteAndSms", "evidence_state")]["partial"], 1)
        self.assertEqual(summary[("MarkorCreateNote", "baseline")]["not_run"], 1)

    def test_annotation_template_is_written_once_then_merged_and_validated(self):
        self.build()
        with self.annotations.open(newline="", encoding="utf-8") as handle:
            template = list(csv.DictReader(handle))
        self.assertEqual([line["attempt_id"] for line in template], ["a1", "a2", "a3", "a5"])
        template[1].update(
            failure_class="false_done", first_divergence_step="7", reviewer="A", note="saved nothing"
        )
        with self.annotations.open("w", newline="", encoding="utf-8") as handle:
            writer = csv.DictWriter(handle, fieldnames=list(template[0]))
            writer.writeheader()
            writer.writerows(template)
        rows = {r["attempt_id"]: r for r in self.build()["rows"] if r["attempt_id"]}
        self.assertEqual(
            (rows["a2"]["failure_class"], rows["a2"]["first_divergence_step"]), ("false_done", "7")
        )
        for bad in ({"failure_class": "typo"}, {"attempt_id": "unknown"}):
            with self.subTest(bad=bad):
                broken = [dict(template[1], **bad)]
                with self.annotations.open("w", newline="", encoding="utf-8") as handle:
                    writer = csv.DictWriter(handle, fieldnames=list(template[0]))
                    writer.writeheader()
                    writer.writerows(broken)
                with self.assertRaises(ValueError):
                    self.build()

    def test_run_number_counts_the_reported_runs(self):
        # A development collection that ran only trial 2 printed "2 of 1".
        lone = self.tmp / "lone"
        write_collection(
            lone,
            [row("MarkorCreateNote", 2, "baseline", "b1", verifier_score=0.0)],
            [("b1", "2026-10-08T12:00:00+00:00")],
        )
        log = report.run_log(report.build([lone], annotations=self.tmp / "lone.csv"))
        self.assertIn("| MarkorCreateNote | 1 of 1 | baseline |", log)

    def test_written_outputs_follow_the_course_run_log(self):
        out = self.tmp / "results"
        report.write(self.build(), out)
        self.assertEqual(
            sorted(path.name for path in out.iterdir()),
            ["index.csv", "index.json", "run-log.md", "summary.md"],
        )
        log = (out / "run-log.md").read_text(encoding="utf-8")
        for field in (
            "task",
            "run",
            "model",
            "observation",
            "grounding",
            "steps",
            "verifier",
            "failure_class",
            "recording",
            "note",
        ):
            self.assertIn(f" {field} |", log.splitlines()[2])
        self.assertIn("| ContactsAddContact | 1 of 1 | baseline | qwen3.8-27b (vllm) |", log)
        self.assertIn("9 (budget 80)", log)
        with (out / "index.csv").open(newline="", encoding="utf-8") as handle:
            self.assertEqual(len(list(csv.DictReader(handle))), 5)
        self.assertIn("a4", (out / "summary.md").read_text(encoding="utf-8"))

    def test_collections_from_different_code_or_configuration_are_flagged(self):
        self.assertEqual(self.build()["warnings"], [])
        changed = self.tmp / "changed"
        write_collection(changed, [row("MarkorCreateNote", 2, "baseline")], [], code="other")
        result = report.build([self.first, changed])
        self.assertEqual(len(result["warnings"]), 1)
        self.assertIn("code", result["warnings"][0])
        self.assertIn(result["warnings"][0], report.summary_markdown(result))

    def test_a_rerun_with_different_task_parameters_is_flagged(self):
        first, second = self.tmp / "params-1", self.tmp / "params-2"
        write_collection(first, [row("MarkorCreateNote", 2, "baseline", "p1", params_sha256="1111")], [])
        write_collection(second, [row("MarkorCreateNote", 2, "baseline", "p2", params_sha256="2222")], [])
        warnings = report.build([first, second])["warnings"]
        self.assertEqual(len(warnings), 1)
        self.assertIn("different task parameters", warnings[0])
        self.assertIn("final-MarkorCreateNote-202", warnings[0])

    def test_an_interrupted_last_line_is_skipped_with_a_warning(self):
        complete = self.build()["rows"][0]
        with (self.first / "attempts.jsonl").open("a") as handle:
            handle.write('{"event": "fini')
        with (self.first / "attempts" / "a1" / "trace.jsonl").open("a") as handle:
            handle.write('{"step": 3, "mod')
        result = self.build()
        self.assertEqual(result["rows"][0]["tokens_in"], complete["tokens_in"])
        self.assertEqual(len(result["warnings"]), 2)
        self.assertTrue(all("incomplete last line" in warning for warning in result["warnings"]))
        self.assertIn("first/attempts.jsonl", result["warnings"][0])

    def test_damage_before_the_last_line_is_an_error(self):
        path = self.first / "attempts.jsonl"
        path.write_text('{"broken\n' + path.read_text())
        with self.assertRaisesRegex(ValueError, "attempts.jsonl line 1 is damaged"):
            self.build()

    def test_rows_sort_by_every_phase_the_cli_accepts(self):
        self.assertEqual(report.PHASES, ("development", "final", "confirmation"))

    def test_cli_report_writes_the_results_directory(self):
        out = self.tmp / "results"
        argv = ["report", str(self.first), str(self.rerun), "--annotations", str(self.annotations)]
        self.assertEqual(cli.main([*argv, "--output-dir", str(out)]), 0)
        self.assertTrue((out / "run-log.md").is_file() and self.annotations.is_file())
        self.assertEqual(cli.main(["report", str(self.tmp / "absent"), "--output-dir", str(out)]), 1)

    def test_annotations_default_to_the_output_directory(self):
        out = self.tmp / "dev-report"
        self.assertEqual(cli.main(["report", str(self.first), "--output-dir", str(out)]), 0)
        self.assertTrue((out / "annotations.csv").is_file())


if __name__ == "__main__":
    unittest.main()
