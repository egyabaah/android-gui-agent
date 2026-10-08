"""Turn recorded collections into the course run log, a task x variant table and CSV/JSON.

Called by cli.py (`gui-agent report`). It reads what runner.py wrote: results.json, attempts.jsonl and
each attempt's trace.jsonl. The first started attempt of each case counts; later attempts are listed
but never replace it. Verified, partial, unverified and not-run outcomes stay separate. Failure
classes come only from human review (annotations CSV), never from the agent.
"""

import csv
import json
import statistics
from pathlib import Path

from .supervisor import atomic_json, write_csv
from .tasks import PHASE_SEEDS, TASKS, VARIANTS

FAILURE_CLASSES = ("grounding", "too_early", "lost_value", "wrong_app", "false_done")
REVIEW_FIELDS = ("failure_class", "first_divergence_step", "video_timestamp", "reviewer", "note")
TEMPLATE_FIELDS = ("attempt_id", "task", "variant", "trial", "outcome", *REVIEW_FIELDS)
PHASES = tuple(PHASE_SEEDS)  # development, final, confirmation: the order rows sort in


def _order(row):
    rank = lambda values, value: values.index(value) if value in values else len(values)  # noqa: E731
    return (
        rank(PHASES, row["phase"]),
        rank(TASKS, row["task"]),
        row["trial"],
        rank(VARIANTS, row["variant"]),
    )


def _jsonl(path, label, warnings):
    """Records of an append-only JSONL file.

    A crash during an append can leave the last line incomplete. That line is skipped with a
    warning, so earlier evidence still reports. A bad line anywhere else means real damage: stop.
    """
    lines = [line for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]
    records = []
    for number, line in enumerate(lines, 1):
        try:
            records.append(json.loads(line))
        except json.JSONDecodeError:
            if number < len(lines):
                raise ValueError(f"{label} line {number} is damaged (not valid JSON).") from None
            warnings.append(f"{label} has an incomplete last line (interrupted write); it was skipped.")
    return records


def _load(collection, warnings):
    collection = Path(collection)
    document = json.loads((collection / "results.json").read_text(encoding="utf-8"))
    started = {}
    events = collection / "attempts.jsonl"
    if events.is_file():
        for event in _jsonl(events, f"{collection.name}/attempts.jsonl", warnings):
            if event.get("event") == "started":
                started[event["attempt_id"]] = event["utc"]
    return document["metadata"], document["rows"], started


def _outcome(row):
    """PASS (score 1), PARTIAL (0 < score < 1), FAIL (score 0), UNVERIFIED (no usable score) or NOT_RUN.

    NOT_RUN means the case never started (no attempt id). Only the official verifier's score counts,
    never the agent's own claim. A started attempt without a score is UNVERIFIED, not FAIL.
    """
    if not row.get("attempt_id"):
        return "NOT_RUN"
    score = row.get("verifier_score")
    if row.get("status") != "evaluated" or score is None:
        return "UNVERIFIED"
    return "PASS" if score >= 1 else "PARTIAL" if score > 0 else "FAIL"


def _trace_facts(collection, row, warnings):
    """Token totals across provider usage formats, and the first returned model ID."""
    tokens_in = tokens_out = 0
    returned = None
    name = row.get("trace") or "trace.jsonl"
    trace = collection / row["run_directory"] / name
    if trace.is_file():
        for step in _jsonl(trace, f"{collection.name}/{row['run_directory']}/{name}", warnings):
            model = step.get("model") or {}
            usage = model.get("usage") or {}
            # Anthropic's input_tokens excludes cache reads and writes, so both are added. OpenAI-style
            # prompt_tokens already includes cached tokens, and those APIs have no cache_* fields.
            tokens_in += (usage.get("input_tokens") or usage.get("prompt_tokens") or 0) + (
                (usage.get("cache_read_input_tokens") or 0) + (usage.get("cache_creation_input_tokens") or 0)
            )
            tokens_out += usage.get("output_tokens") or usage.get("completion_tokens") or 0
            returned = returned or model.get("actual_model")
    return tokens_in, tokens_out, returned


def _entry(collection, metadata, row, warnings):
    """Flatten one row into a report record: identity, outcome, budgets used, tokens and the video path.

    max_steps and screenshots come from the collection's frozen configuration. `agent_success` needs both
    the agent's claim and a verifier PASS. `recording` starts at the collection folder name (POSIX style
    on every OS) or is "missing". The review fields start empty; _annotations fills them from the CSV.
    A case that never started (NOT_RUN) keeps zero tokens and no recording.
    """
    config = metadata.get("configuration") or {}
    entry = {
        "phase": row["phase"],
        "task": row["task"],
        "trial": row["trial"],
        "seed": row.get("seed"),
        "variant": row["variant"],
        "case_id": row["case_id"],
        "attempt_id": row.get("attempt_id"),
        "collection": collection.name,
        "outcome": _outcome(row),
        "verifier_score": row.get("verifier_score"),
        "agent_claimed_complete": row.get("agent_claimed_complete"),
        "agent_success": row.get("success") is True,
        "stop_reason": row.get("stop_reason") or row.get("infrastructure_error"),
        "steps": row.get("steps"),
        "max_steps": config.get("max_steps"),
        "ui_actions": row.get("ui_actions"),
        "model_requests": row.get("model_requests"),
        "wall_seconds": row.get("wall_seconds"),
        "tokens_in": 0,
        "tokens_out": 0,
        "provider": row.get("provider") or config.get("provider"),
        "requested_model": row.get("requested_model") or config.get("model"),
        "returned_model": None,
        "screenshots": not config.get("text_only", False),
        "recording": None,
        **dict.fromkeys(REVIEW_FIELDS, ""),
    }
    if entry["attempt_id"]:
        entry["tokens_in"], entry["tokens_out"], entry["returned_model"] = _trace_facts(
            collection, row, warnings
        )
        recording = row.get("recording") or {}
        entry["recording"] = (
            (Path(collection.name) / row["run_directory"] / recording["file"]).as_posix()
            if recording.get("present") and recording.get("file")
            else "missing"
        )
    return entry


def _annotations(path, rows):
    """Merge human review; write a template (never over an existing file) when there is none."""
    counted = {row["attempt_id"]: row for row in rows if row["attempt_id"]}
    path = Path(path)
    if not path.is_file():
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open("w", newline="", encoding="utf-8") as handle:
            writer = csv.DictWriter(handle, fieldnames=list(TEMPLATE_FIELDS))
            writer.writeheader()
            for row in counted.values():
                writer.writerow(
                    {key: row.get(key, "") for key in TEMPLATE_FIELDS} | dict.fromkeys(REVIEW_FIELDS, "")
                )
        return
    with path.open(newline="", encoding="utf-8") as handle:
        for number, line in enumerate(csv.DictReader(handle), 2):
            attempt = (line.get("attempt_id") or "").strip()
            if attempt not in counted:
                raise ValueError(f"{path}:{number}: attempt_id {attempt!r} is not a counted attempt.")
            failure_class = (line.get("failure_class") or "").strip()
            if failure_class and failure_class not in FAILURE_CLASSES:
                raise ValueError(
                    f"{path}:{number}: failure_class must be one of {', '.join(FAILURE_CLASSES)}."
                )
            step = (line.get("first_divergence_step") or "").strip()
            if step and not step.isdigit():
                raise ValueError(f"{path}:{number}: first_divergence_step must be a step number.")
            counted[attempt].update({key: (line.get(key) or "").strip() for key in REVIEW_FIELDS})


def _median(values):
    values = [value for value in values if value is not None]
    return statistics.median(values) if values else None


def _summary(rows):
    """The task x variant table: outcome counts, medians and token totals per (phase, task, variant).

    `runs` counts every planned case; medians and token totals use only the attempts that started.
    """
    groups = {}
    for row in rows:
        groups.setdefault((row["phase"], row["task"], row["variant"]), []).append(row)
    summary = []
    for (phase, task, variant), members in groups.items():
        ran = [row for row in members if row["attempt_id"]]
        outcomes = [row["outcome"] for row in members]
        summary.append(
            {
                "phase": phase,
                "task": task,
                "variant": variant,
                "runs": len(members),
                "verifier_pass": outcomes.count("PASS"),
                "partial": outcomes.count("PARTIAL"),
                "fail": outcomes.count("FAIL"),
                "unverified": outcomes.count("UNVERIFIED"),
                "not_run": outcomes.count("NOT_RUN"),
                "agent_success": sum(row["agent_success"] for row in members),
                "missing_video": sum(row["recording"] == "missing" for row in ran),
                "median_steps": _median(row["steps"] for row in ran),
                "median_wall_seconds": _median(row["wall_seconds"] for row in ran),
                "median_model_requests": _median(row["model_requests"] for row in ran),
                "tokens_in": sum(row["tokens_in"] for row in ran),
                "tokens_out": sum(row["tokens_out"] for row in ran),
            }
        )
    return summary


def build(collections, *, annotations=None):
    """Combine collection directories into one report dict: rows, summary, later attempts and warnings.

    One counted row per case and variant: its first started attempt, ordered by the "started" event
    time in attempts.jsonl. Later attempts, also from other collections, go to `not_counted`. A planned
    case that never started is a NOT_RUN row. Warnings cover skipped damaged log lines, reruns with
    different task parameters, and collections of mixed provenance (code, configuration, AndroidWorld
    revision) that must not be pooled. With `annotations`, the human review is merged into the rows.
    """
    planned, attempts, provenance, warnings = {}, {}, [], []
    for collection in map(Path, collections):
        metadata, rows, started = _load(collection, warnings)
        provenance.append(
            {
                "collection": collection.name,
                "code_sha256": metadata.get("code_sha256"),
                "androidworld_revision": metadata.get("androidworld_revision"),
                "inputs_sha256": metadata.get("inputs_sha256"),
                "configuration": metadata.get("configuration"),
            }
        )
        for row in rows:
            key = (row["case_id"], row["variant"])
            planned.setdefault(key, (collection, metadata, row))
            if row.get("attempt_id"):
                # "~" sorts after every ISO timestamp: an attempt with no started event counts last.
                attempts.setdefault(key, []).append(
                    (started.get(row["attempt_id"], "~"), collection, metadata, row)
                )
    counted, not_counted = [], []
    for key, plan in planned.items():
        ordered = sorted(attempts.get(key, []), key=lambda item: item[0])
        # A rerun only counts as the same case if it ran the same task parameters.
        if len({item[3].get("params_sha256") for item in ordered}) > 1:
            warnings.append(
                f"{key[0]} ({key[1]}) ran with different task parameters in different collections;"
                " these are not reruns of one case."
            )
        # [1:] drops the start timestamp used for ordering; _entry takes (collection, metadata, row).
        first = ordered[0][1:] if ordered else plan
        counted.append(_entry(*first, warnings))
        not_counted += [_entry(*later[1:], warnings) for later in ordered[1:]]
    counted.sort(key=_order)
    not_counted.sort(key=_order)
    if annotations:
        _annotations(annotations, counted)
    warnings += [
        f"Mixed provenance: the collections ran different {label}; do not pool them as one experiment."
        for field, label in (
            ("code_sha256", "code"),
            ("configuration", "configuration"),
            ("androidworld_revision", "AndroidWorld revisions"),
        )
        if len({json.dumps(item[field], sort_keys=True) for item in provenance}) > 1
    ]
    return {
        "collections": provenance,
        "warnings": warnings,
        "rows": counted,
        "summary": _summary(counted),
        "not_counted": not_counted,
    }


def _cell(value):
    return "" if value is None else str(value).replace("|", "\\|").replace("\n", " ")


def _table(header, lines):
    rows = [header, ["---"] * len(header), *lines]
    return "\n".join("| " + " | ".join(_cell(value) for value in row) + " |" for row in rows)


def run_log(result):
    """One row per run, with the fields of the course run log (D1 p.49).

    "Run k of N" counts the reported runs of a task and variant in trial order, so a
    collection that ran only trial 2 reads "1 of 1".
    """
    trials = {}
    for row in result["rows"]:
        trials.setdefault((row["phase"], row["task"], row["variant"]), []).append(row["trial"])
    lines = []
    for row in result["rows"]:
        group = sorted(trials[(row["phase"], row["task"], row["variant"])])
        model = f"{row['requested_model']} ({row['provider']})"
        if row["returned_model"] and row["returned_model"] != row["requested_model"]:
            model += f" -> {row['returned_model']}"
        score = row["verifier_score"]
        verifier = row["outcome"].replace("_", " ") + (f" ({score:g})" if score is not None else "")
        failure = row["failure_class"] or ("—" if row["outcome"] == "PASS" else "pending review")
        lines.append(
            [
                row["task"],
                f"{group.index(row['trial']) + 1} of {len(group)}",
                row["variant"],
                model,
                "accessibility tree + screenshot" if row["screenshots"] else "accessibility tree",
                "by index (x/y fallback)",
                "" if row["steps"] is None else f"{row['steps']} (budget {row['max_steps']})",
                row["stop_reason"],
                verifier,
                failure,
                row["recording"],
                row["note"],
            ]
        )
    header = ["task", "run", "variant", "model", "observation", "grounding", "steps", "stop", "verifier",
              "failure_class", "recording", "note"]  # fmt: skip
    return (
        "# Run log\n\n" + _table(header, lines) + "\n\nGenerated by `gui-agent report`; failure classes and "
        "notes come from human review (annotations CSV).\n"
    )


def summary_markdown(result):
    """summary.md: the task x variant table, the warnings, and the later attempts that were not counted."""
    header = ["phase", "task", "variant", "runs", "verifier PASS", "partial", "fail", "unverified", "not run",
              "agent success", "missing video", "median steps", "median wall s", "median model requests",
              "tokens in", "tokens out"]  # fmt: skip
    lines = [
        [
            *(s[key] for key in ("phase", "task", "variant", "runs", "verifier_pass", "partial", "fail")),
            *(s[key] for key in ("unverified", "not_run", "agent_success", "missing_video", "median_steps")),
            None if s["median_wall_seconds"] is None else round(s["median_wall_seconds"]),
            s["median_model_requests"],
            s["tokens_in"],
            s["tokens_out"],
        ]
        for s in result["summary"]
    ]
    text = (
        "# Results summary\n\nGenerated by `gui-agent report` from: "
        + ", ".join(item["collection"] for item in result["collections"])
        + ".\nThe first started attempt of each case counts. Agent success means the agent claimed "
        "completion and the official verifier passed.\n\n"
        + "".join(f"> **Warning:** {warning}\n\n" for warning in result["warnings"])
        + _table(header, lines)
        + "\n"
    )
    if result["not_counted"]:
        text += "\n## Later attempts (not counted)\n\n" + "\n".join(
            f"- {row['attempt_id']} ({row['task']} trial {row['trial']} {row['variant']}, {row['collection']}): "
            f"{row['outcome']}"
            for row in result["not_counted"]
        )
        text += "\n"
    return text


def write(result, output_dir):
    """Write index.json, index.csv, run-log.md and summary.md to `output_dir` and return it.

    The CSV and the run log hold the counted rows only; the later attempts appear in index.json and
    summary.md.
    """
    output_dir = Path(output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)
    atomic_json(output_dir / "index.json", result)
    write_csv(output_dir / "index.csv", result["rows"])
    (output_dir / "run-log.md").write_text(run_log(result), encoding="utf-8")
    (output_dir / "summary.md").write_text(summary_markdown(result), encoding="utf-8")
    return output_dir
