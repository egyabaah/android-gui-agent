#!/usr/bin/env python3
"""Cache-aware token usage, a cost estimate and the completion gate's decisions, per variant.

Reads the counted rows of `gui-agent report` (index.json) and, for each row, the attempt's trace.jsonl
and result.json under --runs. Writes one Markdown table, one line per (phase, model, variant) and a total
per (phase, model):

- fresh input: Anthropic's `input_tokens`, which excludes everything read from or written to the cache;
- cache writes (`cache_creation_input_tokens`) and cache reads (`cache_read_input_tokens`);
- output tokens;
- requests whose usage names no Anthropic cache counter. Their input is counted under "input, split
  unknown", never as fresh, cached or zero, and the cache-priced estimate of their group is "unknown";
- requests that went out but recorded no usage at all (a transport error, say). They may still have
  been billed, so they are counted apart and both estimates of their group become lower bounds ("≥");
- the estimate: (fresh + writes x --cache-write + reads x --cache-read) x input price + output x output
  price, next to the list-price figure that prices every input token in full (as usage.md does);
- the gate's verdict on the final claim (passed or overridden) and how many claims it refused before.

Prices come from --price MODEL IN OUT (USD per million tokens). The multipliers default to Anthropic's
5-minute cache: writes cost 1.25 times the input price, reads 0.1 times.

This script is outside src/gui_agent, so it does not change the source hash frozen into runs.
"""

import argparse
import json
import sys
from pathlib import Path

COLUMNS = [
    "Phase", "Model", "Variant", "Episodes", "Requests", "Fresh input", "Cache writes", "Cache reads",
    "Input, split unknown", "Output", "Cost, all input at list price", "Cost with cache prices",
    "Gate passed", "Gate overridden", "Claims refused", "Requests without usage",
]  # fmt: skip


def _attempt(row, runs):
    """The attempt folder of a row: the first --runs directory that holds <collection>/attempts/<id>."""
    for root in runs:
        candidate = Path(root) / row["collection"] / "attempts" / row["attempt_id"]
        if candidate.is_dir():
            return candidate
    raise FileNotFoundError(f"attempt {row['attempt_id']} of collection {row['collection']} not found")


def _empty():
    return dict.fromkeys(
        (
            "episodes",
            "requests",
            "fresh",
            "writes",
            "reads",
            "unknown",
            "output",
            "passed",
            "overridden",
            "refused",
            "no_usage",
        ),
        0,
    )


def tally(attempt):
    """One attempt's usage and gate counts, read from its trace.jsonl and result.json."""
    counts = _empty()
    counts["episodes"] = 1
    for line in (Path(attempt) / "trace.jsonl").read_text(encoding="utf-8").splitlines():
        if not line.strip():
            continue
        model = json.loads(line).get("model") or {}
        if model.get("wall_seconds") is None:
            continue  # no request went out on this step
        counts["requests"] += 1
        usage = model.get("usage")
        if not isinstance(usage, dict) or not usage:
            counts["no_usage"] += 1
            continue
        counts["output"] += usage.get("output_tokens") or usage.get("completion_tokens") or 0
        if "cache_read_input_tokens" in usage or "cache_creation_input_tokens" in usage:
            counts["fresh"] += usage.get("input_tokens") or 0
            counts["writes"] += usage.get("cache_creation_input_tokens") or 0
            counts["reads"] += usage.get("cache_read_input_tokens") or 0
        else:
            counts["unknown"] += usage.get("input_tokens") or usage.get("prompt_tokens") or 0
    result_path = Path(attempt) / "result.json"
    result = json.loads(result_path.read_text(encoding="utf-8")) if result_path.is_file() else {}
    if result.get("completion_gate") in ("passed", "overridden"):
        counts[result["completion_gate"]] += 1
    counts["refused"] += result.get("completion_refusals") or 0
    return counts


def _costs(counts, price, cache_write, cache_read):
    """(list-price cost, cache-priced cost) in USD; None where the price or the cache split is unknown."""
    if not price:
        return None, None
    rate_in, rate_out = price[0] / 1e6, price[1] / 1e6
    all_input = counts["fresh"] + counts["writes"] + counts["reads"] + counts["unknown"]
    listed = all_input * rate_in + counts["output"] * rate_out
    if counts["unknown"]:
        return listed, None
    cached = (counts["fresh"] + counts["writes"] * cache_write + counts["reads"] * cache_read) * rate_in
    return listed, cached + counts["output"] * rate_out


def table(rows, runs, prices, *, cache_write=1.25, cache_read=0.1):
    """The Markdown table for the report rows (one line per phase, model and variant, then totals)."""
    groups = {}
    for row in rows:
        if not row.get("attempt_id"):
            continue  # a case that never started has no trace
        model = row.get("requested_model") or "unknown model"
        counts = tally(_attempt(row, runs))
        for key in ((row["phase"], model, row["variant"]), (row["phase"], model, "all")):
            total = groups.setdefault(key, _empty())
            for name, value in counts.items():
                total[name] += value
    lines = ["| " + " | ".join(COLUMNS) + " |", "| " + " | ".join("---" for _ in COLUMNS) + " |"]
    for (phase, model, variant), counts in sorted(
        groups.items(), key=lambda item: (item[0][:2], item[0][2] == "all")
    ):
        listed, cached = _costs(counts, prices.get(model), cache_write, cache_read)
        bound = "≥" if counts["no_usage"] else ""  # a request without usage may have been billed too
        cells = [phase, model, f"**{variant}**" if variant == "all" else variant]
        cells += [
            f"{counts[name]:,}"
            for name in ("episodes", "requests", "fresh", "writes", "reads", "unknown", "output")
        ]
        cells += ["not priced" if listed is None else f"{bound}${listed:.4f}"]
        cells += [
            "not priced"
            if not prices.get(model)
            else "unknown"
            if cached is None
            else f"{bound}${cached:.4f}"
        ]
        cells += [str(counts[name]) for name in ("passed", "overridden", "refused", "no_usage")]
        lines.append("| " + " | ".join(cells) + " |")
    return "\n".join(lines) + "\n"


def main(argv=None):
    """Print (or write with --out) the table for the counted rows of the given reports; return 0."""
    parser = argparse.ArgumentParser(description="Cache-aware usage, cost estimate and gate decisions.")
    parser.add_argument(
        "--report", nargs="+", required=True, help="index.json files written by gui-agent report"
    )
    parser.add_argument("--runs", nargs="+", required=True, help="directories that contain the collections")
    parser.add_argument(
        "--price",
        nargs=3,
        action="append",
        metavar=("MODEL", "IN", "OUT"),
        default=[],
        help="list price of MODEL in USD per million input and output tokens (repeatable)",
    )
    parser.add_argument("--cache-write", type=float, default=1.25, help="cache-write price / input price")
    parser.add_argument("--cache-read", type=float, default=0.1, help="cache-read price / input price")
    parser.add_argument("--out", help="write the table to this file instead of printing it")
    args = parser.parse_args(argv)
    rows = [row for path in args.report for row in json.loads(Path(path).read_text(encoding="utf-8"))["rows"]]
    prices = {model: (float(rate_in), float(rate_out)) for model, rate_in, rate_out in args.price}
    text = table(rows, args.runs, prices, cache_write=args.cache_write, cache_read=args.cache_read)
    if args.out:
        Path(args.out).write_text(text, encoding="utf-8")
    else:
        sys.stdout.write(text)
    return 0


if __name__ == "__main__":
    sys.exit(main())
