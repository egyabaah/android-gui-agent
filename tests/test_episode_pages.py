"""Episode pages for results/: one Markdown page per counted attempt (no emulator, no network)."""

import contextlib
import hashlib
import io
import json
import shutil
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(
    0, str(Path(__file__).resolve().parent)
)  # so "python -m unittest tests.<module>" finds support
from support import ROOT, TEST_TMP

sys.path.insert(0, str(ROOT / "scripts"))
import episode_pages  # noqa: E402

RELEASE = "https://example.invalid/releases/download/v1.0.0"


def step(number, action, seconds, *, elements=(), error=None, evidence=None, latency=2.0):
    usage = {"input_tokens": 1000, "output_tokens": 100, "output_tokens_details": {"thinking_tokens": 60}}
    model = {"usage": usage, "wall_seconds": latency}
    if evidence:
        model["evidence_state"] = evidence
    return {
        "step": number,
        "action": action,
        "wall_seconds": seconds,
        "screenshot": f"screen_{number:03d}.png",
        "observation": {"elements": list(elements)},
        "model": model,
        "result": {"error": error} if error else {"submitted_to_environment": True},
        "status": "rejected" if error else "executed",
    }


class EpisodePageTests(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(dir=TEST_TMP))
        self.addCleanup(shutil.rmtree, self.tmp)
        self.runs = self.tmp / "runs"
        self.attempt = self.runs / "col1" / "attempts" / "a1"
        self.attempt.mkdir(parents=True)
        for name in ("inputs.json", "results.json", "results.csv", "attempts.jsonl"):
            (self.runs / "col1" / name).write_text("{}\n", encoding="utf-8")
        (self.attempt / "result.json").write_text(
            json.dumps({"goal": "Create a note named x.md", "wall_seconds": 20.5}), encoding="utf-8"
        )
        (self.attempt / "recording.webm").write_bytes(b"video")
        (self.attempt / "screen_001.png").write_bytes(b"png")
        trace = [
            step(1, {"action_type": "open_app", "app_name": "Markor"}, 8.4, latency=1.0),
            step(
                2,
                {"action_type": "click", "index": 1},
                6.0,
                elements=[{"text": ""}, {"description": "Create a new file"}],
                error="The screen changed since this observation, so the action was not sent.",
            ),
            step(
                3,
                {"action_type": "status", "goal_status": "complete"},
                6.1,
                evidence={"reason": "Text is visible", "expected_postcondition": "Done"},
                latency=4.0,
            ),
        ]
        (self.attempt / "trace.jsonl").write_text(
            "".join(json.dumps(line) + "\n" for line in trace), encoding="utf-8"
        )
        self.row = {
            "collection": "col1",
            "attempt_id": "a1",
            "phase": "final",
            "task": "MarkorCreateNote",
            "seed": 201,
            "trial": 1,
            "variant": "evidence_state",
            "outcome": "FAIL",
            "verifier_score": 0.0,
            "agent_claimed_complete": True,
            "stop_reason": "agent_done",
            "steps": 3,
            "wall_seconds": 20.5,
            "tokens_in": 3000,
            "tokens_out": 300,
            "recording": "col1/attempts/a1/recording.webm",
        }

    def test_video_time_of_each_step_is_the_sum_of_the_earlier_steps(self):
        rows = episode_pages.step_rows(self.attempt)
        self.assertEqual([r["video"] for r in rows], ["00:00", "00:08", "00:14"])
        self.assertEqual(rows[1]["target"], "Create a new file")
        self.assertIn("not sent", rows[1]["outcome"])
        self.assertEqual(rows[2]["action"], "complete")

    def test_page_links_video_and_trace_and_shows_the_evidence_register(self):
        out = self.tmp / "results"
        page_path = out / "episodes" / "final" / "MarkorCreateNote-201-evidence_state.md"
        self.assertEqual(episode_pages.build([self.row], self.runs, out, RELEASE, sheets=False), [page_path])
        page = page_path.read_text(encoding="utf-8")
        self.assertIn("FAIL (0)", page)
        self.assertIn("Create a note named x.md", page)
        self.assertIn(f"{RELEASE}/final-MarkorCreateNote-201-evidence_state.webm", page)
        self.assertIn("../../raw/col1/attempts/a1/trace.jsonl", page)
        self.assertIn("Text is visible", page)
        raw = out / "raw" / "col1"
        self.assertTrue((raw / "attempts" / "a1" / "trace.jsonl").is_file())
        self.assertTrue((raw / "inputs.json").is_file())
        self.assertFalse((raw / "attempts" / "a1" / "recording.webm").exists())  # videos go to the release

    def test_the_evidence_register_is_shown_in_full(self):
        # The key sentence of a long register entry often comes last.
        reason = "The note editor is open. " * 10 + "The file name lacks the dot before txt."
        trace = [
            step(1, {"action_type": "status", "goal_status": "complete"}, 3.0, evidence={"reason": reason})
        ]
        (self.attempt / "trace.jsonl").write_text(json.dumps(trace[0]) + "\n", encoding="utf-8")
        out = self.tmp / "results"
        [page_path] = episode_pages.build([self.row], self.runs, out, RELEASE, sheets=False)
        self.assertIn("The file name lacks the dot before txt.", page_path.read_text(encoding="utf-8"))

    def test_a_pipe_in_a_step_is_escaped_once(self):
        # A Markdown table cell needs "\\|"; escaping twice would print a stray backslash.
        trace = [
            step(1, {"action_type": "status", "goal_status": "complete"}, 3.0, evidence={"reason": "a | b"})
        ]
        (self.attempt / "trace.jsonl").write_text(json.dumps(trace[0]) + "\n", encoding="utf-8")
        [page_path] = episode_pages.build([self.row], self.runs, self.tmp / "results", RELEASE, sheets=False)
        page = page_path.read_text(encoding="utf-8")
        self.assertIn("a \\| b", page)
        self.assertNotIn("\\\\|", page)

    def test_an_attempt_without_a_recording_links_no_video(self):
        # stage_release only copies recordings that exist, so a link would point at a missing asset.
        row = {**self.row, "recording": "missing"}
        [page_path] = episode_pages.build([row], self.runs, self.tmp / "results", RELEASE, sheets=False)
        page = page_path.read_text(encoding="utf-8")
        self.assertIn("no video (not recorded)", page)
        self.assertNotIn(".webm", page)

    def test_a_label_keeps_two_runs_of_the_same_case_apart(self):
        # Development runs of another model repeat the same task, seed and variant.
        labelled = dict(self.row, label="qwen-run4-")
        self.assertEqual(episode_pages.page_name(labelled), "qwen-run4-MarkorCreateNote-201-evidence_state")
        self.assertEqual(episode_pages.stem(labelled), "qwen-run4-final-MarkorCreateNote-201-evidence_state")

    def test_a_series_prefixes_release_assets_so_two_releases_never_collide(self):
        # Series 2 repeats the v1.0.0 final cases; its videos go to another release.
        row = dict(self.row, series="series2")
        self.assertEqual(episode_pages.stem(row), "series2-final-MarkorCreateNote-201-evidence_state")
        self.assertEqual(episode_pages.page_name(row), "MarkorCreateNote-201-evidence_state")
        dist = self.tmp / "dist"
        episode_pages.stage_release([row], self.runs, dist)
        self.assertTrue((dist / "series2-final-MarkorCreateNote-201-evidence_state.webm").is_file())

    def test_a_series_names_itself_on_its_pages(self):
        out = self.tmp / "results"
        [page_path] = episode_pages.build(
            [dict(self.row, series="series2")], self.runs, out, RELEASE, sheets=False
        )
        page = page_path.read_text(encoding="utf-8")
        self.assertIn(f"{RELEASE}/series2-final-MarkorCreateNote-201-evidence_state.webm", page)
        self.assertIn("series `series2`", page)
        index = (out / "episodes" / "README.md").read_text(encoding="utf-8")
        self.assertTrue(index.startswith("# Episodes · series2\n"))
        self.assertTrue(
            (out / "usage.md").read_text(encoding="utf-8").startswith("# Model usage and cost · series2\n")
        )

    def test_the_series_comes_from_the_command_line(self):
        report = self.tmp / "index.json"
        report.write_text(json.dumps({"rows": [self.row]}), encoding="utf-8")
        out = self.tmp / "results"
        argv = ["--report", str(report), "--runs", str(self.runs), "--out", str(out), "--release-url", RELEASE,
                "--no-sheets", "--series", "series2"]  # fmt: skip
        with contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(episode_pages.main(argv), 0)
        page = (out / "episodes" / "final" / "MarkorCreateNote-201-evidence_state.md").read_text(
            encoding="utf-8"
        )
        self.assertIn(f"{RELEASE}/series2-final-MarkorCreateNote-201-evidence_state.webm", page)

    def test_index_lists_final_runs_first_and_names_each_model(self):
        dev = dict(self.row, phase="development", seed=101, requested_model="qwen3.8-27b", label="qwen-run4-")
        final = dict(self.row, requested_model="claude-haiku-5-5")
        out = self.tmp / "results"
        episode_pages.build([dev, final], self.runs, out, RELEASE, sheets=False)
        index = (out / "episodes" / "README.md").read_text(encoding="utf-8")
        self.assertLess(
            index.index("## Final · claude-haiku-5-5"), index.index("## Development · qwen3.8-27b")
        )
        self.assertIn("(development/qwen-run4-MarkorCreateNote-101-evidence_state.md)", index)
        self.assertIn("| qwen-run4 |", index)

    def test_index_explains_the_scores_and_counts_each_group(self):
        passed = dict(self.row, attempt_id="a1", outcome="PASS", verifier_score=1.0, requested_model="m")
        partial = dict(self.row, task="MarkorCreateNoteAndSms", outcome="PARTIAL", verifier_score=0.5,
                       requested_model="m")  # fmt: skip
        out = self.tmp / "results"
        episode_pages.build([passed, partial], self.runs, out, RELEASE, sheets=False)
        index = (out / "episodes" / "README.md").read_text(encoding="utf-8")
        self.assertIn("## How to read the table", index)
        self.assertIn("note check and its SMS check", index)
        self.assertIn("1 PASS · 1 PARTIAL · 0 FAIL", index)

    def test_an_intro_file_goes_into_the_index(self):
        report = self.tmp / "index.json"
        report.write_text(json.dumps({"rows": [self.row]}), encoding="utf-8")
        intro = self.tmp / "intro.md"
        intro.write_text("Why these scores: see the failure analysis.\n", encoding="utf-8")
        out = self.tmp / "results"
        argv = ["--report", str(report), "--runs", str(self.runs), "--out", str(out), "--release-url", RELEASE,
                "--no-sheets", "--intro", str(intro)]  # fmt: skip
        with contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(episode_pages.main(argv), 0)
        index = (out / "episodes" / "README.md").read_text(encoding="utf-8")
        self.assertIn("Why these scores: see the failure analysis.", index)

    def test_a_page_that_did_not_pass_says_what_its_score_means(self):
        out = self.tmp / "results"
        [failed] = episode_pages.build([self.row], self.runs, out, RELEASE, sheets=False)
        self.assertIn("**What the score means:**", failed.read_text(encoding="utf-8"))
        self.assertIn("failure-analysis.md", failed.read_text(encoding="utf-8"))
        [passed] = episode_pages.build([dict(self.row, outcome="PASS", verifier_score=1.0)], self.runs, out,
                                       RELEASE, sheets=False)  # fmt: skip
        self.assertNotIn("**What the score means:**", passed.read_text(encoding="utf-8"))

    def test_usage_prices_only_known_models_and_reports_request_latency(self):
        haiku = dict(self.row, requested_model="claude-haiku-5-5", tokens_in=100_000, tokens_out=2_000)
        qwen = dict(self.row, phase="development", requested_model="qwen3.8-27b", label="qwen-run4-")
        table = episode_pages.usage([haiku, qwen], self.runs, {"claude-haiku-5-5": (0.10, 0.50)})
        self.assertIn("$0.0110", table)
        self.assertIn("| 2.0 | 4.0 |", table)  # median and slowest of the 1, 2 and 4 s requests
        self.assertIn("not priced", table)
        self.assertIn("| final | claude-haiku-5-5 | 1,000 | 1,000 | 60% |", table)  # tokens per request
        self.assertIn(
            "| **final total** | claude-haiku-5-5 |  | evidence_state | 1 | 3 |", table
        )  # per variant

    def test_per_request_tokens_read_openai_style_usage_too(self):
        # Local models served through OpenAI-compatible chat report prompt and completion tokens.
        usage = {
            "prompt_tokens": 3927,
            "completion_tokens": 38,
            "completion_tokens_details": {"reasoning_tokens": 0},
        }
        line = episode_pages._per_request(
            "development", "qwen3.8-27b", [{"usage": usage, "wall_seconds": 12.0}]
        )
        self.assertEqual(line, "| development | qwen3.8-27b | 3,927 | 3,927 | 0% |")

    def test_release_assets_are_renamed_and_checksummed(self):
        dist = self.tmp / "dist"
        episode_pages.stage_release([self.row], self.runs, dist)
        video = dist / "final-MarkorCreateNote-201-evidence_state.webm"
        self.assertEqual(video.read_bytes(), b"video")
        self.assertTrue((dist / "final-MarkorCreateNote-201-evidence_state-screens.zip").is_file())
        sums = (dist / "SHA256SUMS").read_text(encoding="utf-8")
        self.assertIn(f"{hashlib.sha256(b'video').hexdigest()}  {video.name}", sums)


if __name__ == "__main__":
    unittest.main()
