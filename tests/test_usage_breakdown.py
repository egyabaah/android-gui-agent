"""Cache-aware usage and gate counts from traces (scripts/usage_breakdown.py; no emulator, no network)."""

import json
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(
    0, str(Path(__file__).resolve().parent)
)  # so "python -m unittest tests.<module>" finds support
from support import ROOT, TEST_TMP

sys.path.insert(0, str(ROOT / "scripts"))
import usage_breakdown  # noqa: E402

PRICE = {"claude-haiku-5-5": (0.10, 0.50)}


def anthropic(fresh, writes, reads, output):
    return {
        "input_tokens": fresh,
        "cache_creation_input_tokens": writes,
        "cache_read_input_tokens": reads,
        "output_tokens": output,
    }


class UsageBreakdownTests(unittest.TestCase):
    def setUp(self):
        self.runs = Path(tempfile.mkdtemp(dir=TEST_TMP))
        self.rows = []

    def attempt(self, variant, usages, result):
        attempt_id = f"a{len(self.rows)}"
        folder = self.runs / "c1" / "attempts" / attempt_id
        folder.mkdir(parents=True)
        lines = [{"step": 1, "model": {}}]  # a step on which no request went out
        lines += [
            {"step": n + 2, "model": {"usage": usage, "wall_seconds": 1.0}} for n, usage in enumerate(usages)
        ]
        (folder / "trace.jsonl").write_text(
            "".join(json.dumps(line) + "\n" for line in lines), encoding="utf-8"
        )
        (folder / "result.json").write_text(json.dumps(result), encoding="utf-8")
        self.rows.append(
            {
                "phase": "final",
                "requested_model": "claude-haiku-5-5",
                "variant": variant,
                "collection": "c1",
                "attempt_id": attempt_id,
            }
        )

    def lines(self, text):
        return {line.split(" | ")[2].strip("* "): line.split(" | ") for line in text.splitlines()[2:]}

    def test_fresh_writes_and_reads_are_priced_apart_and_gate_decisions_counted(self):
        self.attempt(
            "evidence_state",
            [anthropic(1000, 2000, 0, 100), anthropic(500, 300, 2000, 50)],
            {"completion_gate": "overridden", "completion_refusals": 2},
        )
        self.attempt("evidence_state", [anthropic(1000, 0, 0, 10)], {"completion_gate": "passed"})
        self.rows.append({"phase": "final", "variant": "baseline", "collection": "c1", "attempt_id": ""})
        cells = self.lines(usage_breakdown.table(self.rows, [self.runs], PRICE))["evidence_state"]
        # Episodes, requests, fresh, writes, reads, split unknown, output.
        self.assertEqual(cells[3:10], ["2", "3", "2,500", "2,300", "2,000", "0", "160"])
        # List price: 6,800 input x $0.10/M + 160 output x $0.50/M.
        self.assertEqual(cells[10], "$0.0008")
        # Cache prices: (2,500 + 2,300 x 1.25 + 2,000 x 0.1) x $0.10/M + 160 x $0.50/M = $0.000638.
        self.assertEqual(cells[11], "$0.0006")
        self.assertEqual(cells[12:16], ["1", "1", "2", "0 |"])

    def test_usage_without_cache_counters_is_unknown_not_zero(self):
        self.attempt(
            "baseline", [anthropic(1000, 0, 0, 10), {"prompt_tokens": 700, "completion_tokens": 5}], {}
        )
        cells = self.lines(usage_breakdown.table(self.rows, [self.runs], PRICE))["baseline"]
        self.assertEqual(cells[5:10], ["1,000", "0", "0", "700", "15"])
        self.assertEqual(cells[11], "unknown")

    def test_a_request_without_usage_makes_the_estimates_lower_bounds(self):
        # A request that went out but returned no usage (a transport error, say) may still have been
        # billed: it is counted apart, and both estimates become lower bounds, never exact figures.
        self.attempt("baseline", [anthropic(1000, 0, 0, 10), None], {})
        cells = self.lines(usage_breakdown.table(self.rows, [self.runs], PRICE))["baseline"]
        self.assertEqual(cells[4], "2")
        self.assertEqual((cells[10], cells[11]), ("≥$0.0001", "≥$0.0001"))
        self.assertEqual(cells[-1], "1 |")

    def test_an_unpriced_model_is_not_priced(self):
        self.attempt("baseline", [anthropic(1000, 0, 0, 10)], {})
        cells = self.lines(usage_breakdown.table(self.rows, [self.runs], {}))["baseline"]
        self.assertEqual(cells[10:12], ["not priced", "not priced"])

    def test_the_command_line_writes_the_table(self):
        self.attempt("baseline", [anthropic(1000, 0, 0, 10)], {})
        report = self.runs / "index.json"
        report.write_text(json.dumps({"rows": self.rows}), encoding="utf-8")
        out = self.runs / "usage-cache.md"
        code = usage_breakdown.main(
            [
                "--report",
                str(report),
                "--runs",
                str(self.runs),
                "--price",
                "claude-haiku-5-5",
                "0.10",
                "0.50",
                "--out",
                str(out),
            ]
        )
        self.assertEqual(code, 0)
        self.assertIn(
            "| final | claude-haiku-5-5 | **all** | 1 | 1 | 1,000 |", out.read_text(encoding="utf-8")
        )


if __name__ == "__main__":
    unittest.main()
