#!/usr/bin/env python3
"""Browsable results: one Markdown page per counted episode, raw logs and release assets.

It only reformats what `gui-agent report` and the traces already hold. Outcomes, verifier scores,
agent claims and token totals are copied from the report rows; this script never decides one (the
index only tallies the outcomes per phase and model). What it derives itself is limited to timing and
usage figures from the traces (each step's video time, request latency, prompt sizes, thinking share)
and, with --price, the cost: the report's token totals times a list price.

Reads the counted rows of `gui-agent report` (index.json) and the collections they came from,
then writes under the output directory:

- episodes/<phase>/<task>-<seed>-<variant>.md: outcome, goal, links to the video and the logs,
  and for every step its video time, action, target element and outcome, plus the model's own
  evidence register on the evidence_state variant;
- episodes/<phase>/sheets/<task>-<seed>-<variant>.jpg: every screen the model saw, in order
  (needs ffmpeg; skipped with --no-sheets);
- episodes/README.md: one table linking every page, per phase and model;
- usage.md: model requests, tokens, cost and request latency per phase, model, task and variant;
- raw/<collection>/: the collection files plus each counted attempt's result.json and trace.jsonl.

--stage-release DIR copies each video and a zip of its full-size screenshots under release
names, with SHA256SUMS. Videos and full-size screenshots never go into git: a release holds them
(every page links its asset by URL), while git holds the small traces and results under raw/, so
each claim on a page can be checked from a clone. --series NAME marks a later series of runs (such
as series 2 after the v1.0.0 fixes): it names the series on every page and prefixes its release
asset names, so two releases never hold the same file name.

This script is outside src/gui_agent, so it does not change the source hash frozen into runs.
"""

import argparse
import hashlib
import json
import math
import os
import shutil
import statistics
import subprocess
import sys
import tempfile
import zipfile
from pathlib import Path

# What raw/ copies into git: small text files only. Videos and screenshots go to the release instead.
COLLECTION_FILES = ("inputs.json", "results.json", "results.csv", "attempts.jsonl")
ATTEMPT_FILES = ("result.json", "trace.jsonl")
SHEET_COLUMNS = 8
# Trace step status -> words for the Outcome column; any other status is shown as recorded.
STATUS_TEXT = {"executed": "done", "finished": "episode ends"}
ANALYSIS = Path(__file__).resolve().parents[1] / "docs" / "failure-analysis.md"
# The task with two checks: AndroidWorld scores it as their mean (note, SMS), hence PARTIAL (0.5).
COMPOSITE = "MarkorCreateNoteAndSms"


def stem(row):
    """Release asset name; an optional series and row label keep repeated runs of one case apart."""
    series = f"{row['series']}-" if row.get("series") else ""
    return f"{series}{row.get('label', '')}{row['phase']}-{row['task']}-{row['seed']}-{row['variant']}"


def page_name(row):
    """Page file name. The phase is the folder (episodes/<phase>/), so unlike stem() it is not repeated."""
    return f"{row.get('label', '')}{row['task']}-{row['seed']}-{row['variant']}"


def _series(rows):
    """Title suffix naming the series of these rows, if any."""
    names = sorted({row["series"] for row in rows if row.get("series")})
    return f" · {', '.join(names)}" if names else ""


def _attempt(row, runs):
    """The attempt folder of a row: the first --runs directory that holds <collection>/attempts/<id>.

    Raises FileNotFoundError when none does.
    """
    for root in [runs] if isinstance(runs, (str, Path)) else runs:
        candidate = Path(root) / row["collection"] / "attempts" / row["attempt_id"]
        if candidate.is_dir():
            return candidate
    raise FileNotFoundError(f"attempt {row['attempt_id']} of collection {row['collection']} not found")


def _clock(seconds):
    seconds = int(seconds)
    return f"{seconds // 60:02d}:{seconds % 60:02d}"


def _cell(value, limit=None):
    """Table cell text on one line, cut at ``limit`` characters with an ellipsis; ``|`` is escaped."""
    text = "" if value is None else " ".join(str(value).split())
    if limit and len(text) > limit:
        text = text[: limit - 1] + "…"
    return text.replace("|", "\\|")


def _action(action):
    """Action column text, such as ``click #3``, ``click (120, 80)`` or ``input_text #2 "note"``."""
    kind = action.get("action_type") or "?"
    if kind == "status":
        return action.get("goal_status") or "status"
    text = f"{kind} #{action['index']}" if isinstance(action.get("index"), int) else kind
    if kind == "click" and "x" in action and "index" not in action:
        text += f" ({action.get('x')}, {action.get('y')})"
    detail = {"open_app": action.get("app_name"), "scroll": action.get("direction")}.get(kind)
    if kind == "input_text" and action.get("text") is not None:
        detail = json.dumps(action["text"], ensure_ascii=False)
    return f"{text} {detail}" if detail else text


def step_rows(attempt):
    """Per step: video time (sum of the earlier step durations), action, target, outcome, evidence.

    Returns one dict per trace line with the keys step, video (mm:ss), action, target, outcome,
    evidence and screenshot.
    """
    # The trace holds each step's duration but no clock time, so a step's video time is the sum of the
    # durations before it. Time outside the steps (trace writes, start-up before step 1) is not counted,
    # hence the "about ±1 s" under every table.
    rows, elapsed = [], 0.0
    for line in (Path(attempt) / "trace.jsonl").read_text(encoding="utf-8").splitlines():
        if not line.strip():
            continue
        entry = json.loads(line)
        action = entry.get("action") or {}
        elements = (entry.get("observation") or {}).get("elements") or []
        index = action.get("index")
        element = elements[index] if isinstance(index, int) and 0 <= index < len(elements) else {}
        result = entry.get("result") if isinstance(entry.get("result"), dict) else {}
        evidence = (entry.get("model") or {}).get("evidence_state") or {}
        rows.append(
            {
                "step": entry.get("step"),
                "video": _clock(elapsed),
                "action": _action(action),
                "target": element.get("text") or element.get("description") or element.get("hint") or "",
                "outcome": f"rejected: {result['error']}"
                if result.get("error")
                else STATUS_TEXT.get(entry.get("status"), entry.get("status") or ""),
                "evidence": evidence.get("reason") or "",
                "screenshot": entry.get("screenshot"),
            }
        )
        elapsed += float(entry.get("wall_seconds") or 0)
    return rows


def _sheet(attempt, target):
    """One image with every screen the model saw (and the final screen), via ffmpeg."""
    shots = sorted(Path(attempt).glob("screen_*.png"))
    if (Path(attempt) / "terminal.png").is_file():
        shots.append(Path(attempt) / "terminal.png")
    if not shots or not shutil.which("ffmpeg"):
        return False
    columns = min(len(shots), SHEET_COLUMNS)
    rows = math.ceil(len(shots) / columns)
    target.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory() as tmp:
        # ffmpeg reads numbered files, but the screens are named screen_NNN.png (plus terminal.png), so
        # copy them in order to img_001.png, img_002.png, ...
        for number, shot in enumerate(shots, 1):
            shutil.copyfile(shot, Path(tmp) / f"img_{number:03d}.png")
        label = (
            "drawtext=text='%{eif\\:n+1\\:d}':x=10:y=10:fontsize=36:fontcolor=white:"
            "box=1:boxcolor=black@0.65:boxborderw=8,"
        )
        for drawn in (label, ""):  # drawtext needs a system font; fall back to unlabelled tiles
            command = [
                "ffmpeg", "-y", "-loglevel", "error", "-i", str(Path(tmp) / "img_%03d.png"),
                "-vf", f"scale=216:-1,{drawn}tile={columns}x{rows}:padding=6:color=white",
                "-frames:v", "1", "-q:v", "5", str(target),
            ]  # fmt: skip
            if subprocess.run(command, capture_output=True).returncode == 0:
                return True
    return False


def _cost(row, prices):
    """USD at the model's list price per million tokens, or None when the model has no price."""
    price = (prices or {}).get(row.get("requested_model"))
    if not price or row.get("tokens_in") is None:
        return None
    return (row["tokens_in"] * price[0] + (row.get("tokens_out") or 0) * price[1]) / 1e6


def _money(row, prices):
    cost = _cost(row, prices)
    return None if cost is None else f"${cost:.4f}"


def _requests(attempt):
    """The trace's record of every model request: wall seconds and token usage."""
    requests = []
    for line in (Path(attempt) / "trace.jsonl").read_text(encoding="utf-8").splitlines():
        if line.strip():
            model = json.loads(line).get("model") or {}
            if model.get("wall_seconds") is not None:
                requests.append(model)
    return requests


def _per_request(phase, model, requests):
    """Median and largest prompt, and the thinking share of the output tokens."""
    usages = [request.get("usage") or {} for request in requests]  # Anthropic or OpenAI-style keys
    # Prompt size = fresh input plus cached input (the sum report.py uses for tokens in). A request that
    # reported no input count is skipped rather than counted as an empty prompt.
    prompts = [
        (usage.get("input_tokens") or usage.get("prompt_tokens") or 0)
        + (usage.get("cache_read_input_tokens") or 0)
        + (usage.get("cache_creation_input_tokens") or 0)
        for usage in usages
        if usage.get("input_tokens") is not None or usage.get("prompt_tokens") is not None
    ]
    output = sum(usage.get("output_tokens") or usage.get("completion_tokens") or 0 for usage in usages)
    thinking = sum(
        (usage.get("output_tokens_details") or {}).get("thinking_tokens")
        or (usage.get("completion_tokens_details") or {}).get("reasoning_tokens")
        or 0
        for usage in usages
    )
    cells = [
        phase,
        model,
        f"{statistics.median(prompts):,.0f}" if prompts else "",
        f"{max(prompts):,}" if prompts else "",
        f"{thinking / output:.0%}" if output else "",
    ]
    return "| " + " | ".join(cells) + " |"


def usage(rows, runs, prices):
    """Markdown table of model requests, tokens, cost and request latency per phase, model, task, variant.

    One row per (phase, model, task, variant) group, then totals per phase, model and variant and per
    phase and model, then a per-request table (prompt size, thinking share) with one row per phase and
    model. Requests and their latency are read from each attempt's trace; tokens come from the report
    rows. ``prices`` maps a model to (USD per million input tokens, USD per million output tokens).
    """
    groups = {}
    for row in rows:
        key = (row["phase"], row.get("requested_model") or "unknown model", row["task"], row["variant"])
        groups.setdefault(key, []).append(row)
    columns = [
        "Phase", "Model", "Task", "Variant", "Episodes", "Model requests", "Tokens in", "Tokens out",
        "Cost (USD)", "Median request (s)", "Slowest request (s)",
    ]  # fmt: skip
    lines = [
        "| " + " | ".join(columns) + " |",
        "| " + " | ".join("---" for _ in columns) + " |",
    ]
    totals = {}  # per (phase, model, variant), and per (phase, model) under variant ""
    # Final phase first, then by model; the sort is stable, so the report's order is kept within a model.
    for key in sorted(groups, key=lambda key: (key[0] != "final", key[1])):
        group = groups[key]
        requests = [request for row in group for request in _requests(_attempt(row, runs))]
        costs = [_cost(row, prices) for row in group]
        for total_key in ((key[0], key[1], key[3]), (key[0], key[1], "")):
            total = totals.setdefault(total_key, {"rows": [], "requests": [], "costs": []})
            total["rows"] += group
            total["requests"] += requests
            total["costs"] += costs
        lines.append(_usage_line(key[0], key[1], f"`{key[2]}`", key[3], group, requests, costs))
    # Per variant first, then the all-variant total (variant "") of each phase and model.
    for phase, model, variant in sorted(totals, key=lambda key: (key[0] != "final", key[1], key[2] == "")):
        total = totals[(phase, model, variant)]
        lines.append(
            _usage_line(
                f"**{phase} total**", model, "", variant, total["rows"], total["requests"], total["costs"]
            )
        )
    lines += [
        "",
        "Per request:",
        "",
        "| Phase | Model | Median input tokens | Largest input tokens | Thinking share of output tokens |",
        "| --- | --- | --- | --- | --- |",
    ]
    lines += [
        _per_request(phase, model, total["requests"])
        for (phase, model, variant), total in totals.items()
        if not variant
    ]
    return "\n".join(lines) + "\n"


def _usage_line(phase, model, task, variant, group, requests, costs):
    tokens_in = sum(row.get("tokens_in") or 0 for row in group)
    tokens_out = sum(row.get("tokens_out") or 0 for row in group)
    # One unpriced episode makes the whole group "not priced": a partial sum would understate the cost.
    cost = "not priced" if any(cost is None for cost in costs) else f"${sum(costs):.4f}"
    ordered = sorted(float(request["wall_seconds"]) for request in requests)
    median = "" if not ordered else f"{statistics.median(ordered):.1f}"
    slowest = "" if not ordered else f"{ordered[-1]:.1f}"
    cells = [phase, model, task, variant, len(group), len(requests), f"{tokens_in:,}", f"{tokens_out:,}", cost,
             median, slowest]  # fmt: skip
    return "| " + " | ".join(str(cell) for cell in cells) + " |"


def _link(target, folder):
    """Relative Markdown link from folder to target, with forward slashes on every OS."""
    return os.path.relpath(target, Path(folder).resolve()).replace(os.sep, "/")


def _meaning(row, analysis):
    """One line for an episode that did not pass: what its verifier score means."""
    outcome = row["outcome"]
    if outcome == "PASS":
        return None
    if outcome == "PARTIAL" and row["task"] == COMPOSITE:
        text = ("PARTIAL (0.5): AndroidWorld scores this task as the mean of its note check and its SMS check, "
                "so one of the two passed.")  # fmt: skip
    elif outcome == "PARTIAL":
        text = "PARTIAL: AndroidWorld's check gave partial credit."
    elif outcome == "FAIL":
        text = "FAIL (0): AndroidWorld's check found the task not done."
    else:
        text = f"{outcome.replace('_', ' ')}: no verifier score."
    if row.get("agent_claimed_complete") and outcome in ("PARTIAL", "FAIL"):
        text += " The agent still reported the task as done."
    return f"**What the score means:** {text} Why: [failure analysis]({analysis})."


def _page(row, steps, *, release_url, raw, sheet, prices, analysis=None):
    """One episode's Markdown page: result table, links to the evidence, screens sheet and step table."""
    score = row.get("verifier_score")
    verifier = row["outcome"].replace("_", " ") + (f" ({score:g})" if score is not None else "")
    claimed = {True: "yes", False: "no"}.get(row.get("agent_claimed_complete"), "—")
    seconds = row.get("wall_seconds")
    tokens = f"{row.get('tokens_in') or 0:,} / {row.get('tokens_out') or 0:,}"
    header = ["Verifier", "Agent claimed done", "Stop", "Steps", "Wall time", "Tokens in / out"]
    values = [verifier, claimed, f"`{row.get('stop_reason')}`", row.get("steps"),
              "" if seconds is None else f"{round(seconds)} s", tokens]  # fmt: skip
    cost = _money(row, prices)
    if cost:
        header.append("Cost")
        values.append(cost)
    evidence = row["variant"] == "evidence_state"
    lines = [
        f"# {row['task']} · seed {row['seed']} · {row['variant']}",
        "",
        f"[← all episodes](../README.md) · phase `{row['phase']}` · "
        + (f"series `{row['series']}` · " if row.get("series") else "")
        + f"collection `{row['collection']}` · attempt `{row['attempt_id']}`",
        "",
        "| " + " | ".join(header) + " |",
        "| " + " | ".join("---" for _ in header) + " |",
        "| " + " | ".join(_cell(value) for value in values) + " |",
        "",
        *([_meaning(row, analysis), ""] if _meaning(row, analysis) else []),
        f"**Goal:** {_cell(row.get('goal'))}",
        "",
        # Video and screenshots live in the release (full URL); trace and result are the copies in git (raw).
        "**Evidence:** "
        + (
            "no video (not recorded) · "
            if row.get("recording") == "missing"
            else f"[video]({release_url}/{stem(row)}.webm) · "
        )
        + f"[screenshots (zip)]({release_url}/{stem(row)}-screens.zip) · "
        f"[trace]({raw}/trace.jsonl) · [result]({raw}/result.json)",
        "",
    ]
    if sheet:
        lines += [
            f"![Every screen the model saw, numbered by step; the last one is after the episode]({sheet})",
            "",
        ]
    columns = ["Step", "Video", "Action", "Target", "Outcome"] + (
        ["Model's evidence (its own claim)"] if evidence else []
    )
    lines += ["| " + " | ".join(columns) + " |", "| " + " | ".join("---" for _ in columns) + " |"]
    for step in steps:
        cells = [
            _cell(step["step"]),
            _cell(step["video"]),
            _cell(step["action"], 60),
            _cell(step["target"], 40),
            _cell(step["outcome"], 90),
        ]
        if evidence:
            cells.append(_cell(step["evidence"]))  # in full: the key sentence often comes last
        lines.append("| " + " | ".join(cells) + " |")  # each cell is escaped once, above
    lines += [
        "",
        "Video times are the sum of the earlier step durations (about ±1 s). "
        + ("The evidence register is the model's own assessment, never verification. " if evidence else "")
        + "The score comes from AndroidWorld's official verifier.",
        "",
    ]
    return "\n".join(lines)


def _copy_raw(row, attempt, out):
    """Copy the collection's files and this attempt's result.json and trace.jsonl under <out>/raw/.

    This is what git keeps of a run: the logs behind each page. Videos and screenshots stay out.
    """
    collection = Path(out) / "raw" / row["collection"]
    for name in COLLECTION_FILES:
        # attempt is <collection>/attempts/<id>, so parents[1] is the collection folder.
        source = attempt.parents[1] / name
        if source.is_file():
            collection.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(source, collection / name)
    target = collection / "attempts" / row["attempt_id"]
    target.mkdir(parents=True, exist_ok=True)
    for name in ATTEMPT_FILES:
        if (attempt / name).is_file():
            shutil.copyfile(attempt / name, target / name)


def _index(rows, out, intro=None):
    """Episode table per phase and model, final runs first, with a legend for the scores.

    Writes <out>/episodes/README.md. ``intro`` (Markdown text) goes below the legend.
    """
    analysis = _link(ANALYSIS, Path(out) / "episodes")
    lines = [
        f"# Episodes{_series(rows)}",
        "",
        "One page per counted episode: outcome, goal, video, every screen the model saw, and each step.",
        "",
        "## How to read the table",
        "",
        "- **Verifier** is AndroidWorld's official check of the task, run after the episode; the agent "
        "never sees it. PASS (1): the task is done. FAIL (0): it is not.",
        f"- **PARTIAL (0.5)** occurs only in `{COMPOSITE}`. AndroidWorld scores that task as the mean of its "
        "note check and its SMS check, so exactly one of the two passed.",
        "- **Agent claimed done** is what the agent reported at the end. `yes` next to PARTIAL or FAIL "
        "means it believed it had finished when it had not.",
        f"- The [failure analysis]({analysis}) explains every episode that did not pass.",
    ]
    if intro:
        lines += ["", intro.strip()]
    groups = {}
    for row in rows:
        groups.setdefault((row["phase"], row.get("requested_model") or "unknown model"), []).append(row)
    # Final phase first; the sort is stable, so the other phases keep the order of the rows.
    for phase, model in sorted(groups, key=lambda key: key[0] != "final"):
        group = groups[(phase, model)]
        labelled = any(row.get("label") for row in group)
        columns = (["Run"] if labelled else []) + [
            "Task", "Seed", "Variant", "Verifier", "Agent claimed done", "Steps", "Time", "Page",
        ]  # fmt: skip
        lines += [
            "",
            f"## {phase.capitalize()} · {model} ({len(group)} episodes)",
            "",
            _counts(group),
            "",
            "| " + " | ".join(columns) + " |",
            "| " + " | ".join("---" for _ in columns) + " |",
        ]
        for row in group:
            score = row.get("verifier_score")
            verifier = row["outcome"] + (f" ({score:g})" if score is not None else "")
            claimed = {True: "yes", False: "no"}.get(row.get("agent_claimed_complete"), "—")
            seconds = "" if row.get("wall_seconds") is None else f"{round(row['wall_seconds'])} s"
            cells = ([row.get("label", "").rstrip("-")] if labelled else []) + [
                f"`{row['task']}`", row["seed"], row["variant"], verifier, claimed, row.get("steps"), seconds,
                f"[open]({row['phase']}/{page_name(row)}.md)",
            ]  # fmt: skip
            lines.append("| " + " | ".join(str(cell) for cell in cells) + " |")
    (Path(out) / "episodes").mkdir(parents=True, exist_ok=True)
    (Path(out) / "episodes" / "README.md").write_text("\n".join(lines) + "\n", encoding="utf-8")


def _counts(group):
    """'12 PASS · 6 PARTIAL · 0 FAIL', plus any other outcome that occurs."""
    counts = {"PASS": 0, "PARTIAL": 0, "FAIL": 0}
    for row in group:
        counts[row["outcome"]] = counts.get(row["outcome"], 0) + 1
    return " · ".join(f"{count} {outcome.replace('_', ' ')}" for outcome, count in counts.items())


def build(rows, runs, out, release_url, *, sheets=True, prices=None, intro=None):
    """Write one page per row, the episode index and the raw logs; return the page paths.

    Also writes usage.md. A row without a ``goal`` gets it from its attempt's result.json, because the
    report rows do not carry it. ``sheets=False`` skips the ffmpeg screen sheets; ``intro`` goes to the
    index.
    """
    written = []
    for row in rows:
        attempt = _attempt(row, runs)
        row.setdefault("goal", json.loads((attempt / "result.json").read_text(encoding="utf-8")).get("goal"))
        folder = Path(out) / "episodes" / row["phase"]
        folder.mkdir(parents=True, exist_ok=True)
        sheet = None
        if sheets and _sheet(attempt, folder / "sheets" / f"{page_name(row)}.jpg"):
            sheet = f"sheets/{page_name(row)}.jpg"
        _copy_raw(row, attempt, out)
        raw = f"../../raw/{row['collection']}/attempts/{row['attempt_id']}"
        page = folder / f"{page_name(row)}.md"
        page.write_text(
            _page(
                row,
                step_rows(attempt),
                release_url=release_url.rstrip("/"),
                raw=raw,
                sheet=sheet,
                prices=prices,
                analysis=_link(ANALYSIS, folder),
            ),
            encoding="utf-8",
        )
        written.append(page)
    _index(rows, out, intro)
    priced = ", ".join(
        f"`{model}` ${price[0]:.2f} / ${price[1]:.2f}" for model, price in (prices or {}).items()
    )
    (Path(out) / "usage.md").write_text(
        f"# Model usage and cost{_series(rows)}\n\n"
        "Per counted episode group: model requests and their wall time come from each step of `trace.jsonl`; "
        "tokens come from `gui-agent report`. Cost is tokens × list price per million input / output tokens"
        + (f" ({priced})" if priced else "")
        + "; thinking tokens are billed as output. Local models are not priced.\n\n"
        + usage(rows, runs, prices),
        encoding="utf-8",
    )
    return written


def stage_release(rows, runs, dist):
    """Copy videos and zipped screenshots under release names, then write SHA256SUMS."""
    dist = Path(dist)
    dist.mkdir(parents=True, exist_ok=True)
    for row in rows:
        attempt = _attempt(row, runs)
        if (attempt / "recording.webm").is_file():
            shutil.copyfile(attempt / "recording.webm", dist / f"{stem(row)}.webm")
        shots = sorted(attempt.glob("screen_*.png")) + sorted(attempt.glob("terminal.png"))
        if shots:
            with zipfile.ZipFile(dist / f"{stem(row)}-screens.zip", "w", zipfile.ZIP_STORED) as archive:
                for shot in shots:
                    archive.write(shot, shot.name)
    sums = [
        f"{hashlib.sha256(path.read_bytes()).hexdigest()}  {path.name}"
        for path in sorted(dist.iterdir())
        if path.is_file() and path.name != "SHA256SUMS"
    ]
    (dist / "SHA256SUMS").write_text("\n".join(sums) + "\n", encoding="utf-8")


def main(argv=None):
    """Write the pages for the report rows that have an attempt, then stage a release if asked; return 0.

    A missing attempt folder or an unreadable report raises, so the success line is never printed.
    """
    parser = argparse.ArgumentParser(description="Browsable episode pages, raw logs and release assets.")
    parser.add_argument(
        "--report", nargs="+", required=True, help="index.json files written by gui-agent report"
    )
    parser.add_argument("--runs", nargs="+", required=True, help="directories that contain the collections")
    parser.add_argument("--out", default="results")
    parser.add_argument("--release-url", required=True, help="base URL of the release assets")
    parser.add_argument(
        "--price",
        nargs=3,
        action="append",
        metavar=("MODEL", "IN", "OUT"),
        default=[],
        help="list price of MODEL in USD per million input and output tokens (repeatable)",
    )
    parser.add_argument("--no-sheets", action="store_true", help="skip the screenshot sheets (no ffmpeg)")
    parser.add_argument("--series", help="name of a later series of runs, e.g. series2")
    parser.add_argument("--intro", help="Markdown file added to the episode index, below the legend")
    parser.add_argument(
        "--stage-release", metavar="DIR", help="also copy videos and screenshots for a release"
    )
    args = parser.parse_args(argv)
    rows = [row for path in args.report for row in json.loads(Path(path).read_text(encoding="utf-8"))["rows"]]
    rows = [row for row in rows if row.get("attempt_id")]  # NOT_RUN rows have no attempt: no trace, no page
    if args.series:
        for row in rows:
            row["series"] = args.series
    prices = {model: (float(price_in), float(price_out)) for model, price_in, price_out in args.price}
    intro = Path(args.intro).read_text(encoding="utf-8") if args.intro else None
    pages = build(
        rows, args.runs, args.out, args.release_url, sheets=not args.no_sheets, prices=prices, intro=intro
    )
    print(f"{len(pages)} episode pages written to {Path(args.out) / 'episodes'}")
    if args.stage_release:
        stage_release(rows, args.runs, args.stage_release)
        print(f"release assets staged in {args.stage_release}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
