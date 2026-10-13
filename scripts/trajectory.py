"""Dump each episode of a run as a trajectory: every request the model got, and what came back.

For each attempt of a collection (`runs/<id>`), writes `<attempt_id>.json` and `<attempt_id>.md` into
the output directory (default `runs/trajectories/<collection-id>`, which git ignores, so a published
collection under `results/` is never written to):

- the episode: task, seed, variant, goal, model, score, the agent's claim, stop reason, gate verdict;
- the system prompt and the action schema, once;
- per step: the request as role-tagged messages (system, user, assistant; the screenshot as a file
  reference), the model's reply, the parsed action, the evidence register, the progress note, the
  result, the gate's verdict, tokens and time.

The requests are rebuilt from `trace.jsonl` with the same code the policy uses (transcript_history,
transcript_messages, the prompt and the schema), so nothing has to be logged at run time and the
source hash does not change. A rebuilt request is exact only for a run made with this code: when the
run's source hash differs, the requests are left out and the JSON says why. The model's own reasoning
is not in it: Claude Haiku 5.5 returns its thinking blocks empty by default, so they were never stored.

Usage:

    python scripts/trajectory.py runs/<collection> [runs/<collection> ...] [--out DIR] [--no-requests]
"""

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from gui_agent.agent import transcript_history  # noqa: E402
from gui_agent.policy import EVIDENCE_INSTRUCTION, SYSTEM, action_schema, transcript_messages  # noqa: E402
from gui_agent.runner import source_hash  # noqa: E402

FORMAT = "GUI_TRAJECTORY_V1"


def system_prompt(variant):
    """The system prompt the policy sends for `variant`."""
    return SYSTEM + ("\n" + EVIDENCE_INSTRUCTION if variant == "evidence_state" else "")


def rebuild_requests(trace, goal, variant, images=True):
    """The messages of every request in `trace`, as ModelPolicy.decide built them: {step: messages}.

    Mirrors decide(): the history is transcript_history over all earlier records, the status is the
    harness_status the agent recorded, previous_evidence is the latest earlier register the policy
    accepted (always None for baseline), and the current context has decide's keys in decide's order.
    The screenshot, sent as image data, is a file reference here (`attachments`). Steps that sent no
    request are left out: no `model` field, or `request_count` 0 (a missing key, say, stops the
    transport before it sends).
    """
    evidence_variant = variant == "evidence_state"
    system = system_prompt(variant)
    requests, previous_evidence = {}, None
    for position, record in enumerate(trace):
        model = record.get("model")
        if not isinstance(model, dict) or "observation" not in record or model.get("request_count") == 0:
            continue
        history = transcript_history(trace[:position])
        if not history:
            previous_evidence = None
        status = record.get("harness_status") or {}
        open_issues = (status.get("open_issues") or []) if evidence_variant else []
        context = {
            "goal": goal,
            "step": status.get("current_step"),
            "previous_action_result": history[-1]["result"] if history else None,
            "observation": record["observation"],
            "observation_id": record.get("observation_id"),
            "previous_evidence": previous_evidence,
            "harness_status": {
                "progress": status.get("progress") or [],
                "open_issues": open_issues,
                "alerts": status.get("alerts") or [],
            },
        }
        messages = transcript_messages(system, goal, history, json.dumps(context, ensure_ascii=False))
        if images and record.get("screenshot"):
            messages[-1] = {**messages[-1], "attachments": [{"type": "image", "file": record["screenshot"]}]}
        requests[record["step"]] = messages
        if evidence_variant and isinstance(model.get("evidence_state"), dict):
            previous_evidence = model["evidence_state"]
    return requests


def trajectory(collection, row, metadata, *, with_requests=True):
    """One attempt as a trajectory dict (see the module docstring)."""
    attempt_dir = Path(collection) / row["run_directory"]
    trace_path = attempt_dir / "trace.jsonl"
    lines = trace_path.read_text(encoding="utf-8").splitlines() if trace_path.exists() else []
    trace = [json.loads(line) for line in lines if line.strip()]
    variant, goal = row.get("variant"), row.get("goal") or (trace[0].get("goal") if trace else None)
    run_hash, current = metadata.get("code_sha256"), source_hash()
    exact = run_hash == current
    images = bool((metadata.get("preflight") or {}).get("image_input_enabled", True))
    requests = rebuild_requests(trace, goal, variant, images) if with_requests and exact and goal else {}
    if not with_requests:
        note = "requests left out (--no-requests)"
    elif not exact:
        note = "requests left out: the run's source hash differs from this code, so its prompts cannot be rebuilt"
    else:
        note = "requests rebuilt with the code that made the run"
    steps = []
    for record in trace:
        model = record.get("model") or {}
        steps.append(
            {
                "step": record.get("step"),
                "status": record.get("status"),
                "screenshot": record.get("screenshot"),
                "foreground_package": record.get("foreground_package"),
                "observation_id": record.get("observation_id"),
                "observation_text": record.get("observation_text"),
                "request": requests.get(record.get("step")),
                "response": {
                    "text": model.get("answer_text") or model.get("raw_output"),
                    "usage": model.get("usage"),
                    "cached_input_tokens": model.get("cached_input_tokens"),
                    "seconds": model.get("wall_seconds"),
                    "returned_model": model.get("actual_model"),
                },
                "action": record.get("action"),
                "evidence_state": model.get("evidence_state"),
                "progress_note": model.get("progress_note"),
                "result": record.get("result"),
                "step_seconds": record.get("wall_seconds"),
            }
        )
    return {
        "format": FORMAT,
        "attempt_id": row.get("attempt_id"),
        "case_id": row.get("case_id"),
        "task": row.get("task"),
        "seed": row.get("seed"),
        "variant": variant,
        "goal": goal,
        "model": row.get("requested_model"),
        "outcome": {
            key: row.get(key)
            for key in (
                "verifier_score",
                "agent_claimed_complete",
                "success",
                "stop_reason",
                "steps",
                "errors",
                "completion_gate",
                "completion_refusals",
                "infeasible_refusals",
                "status",
            )
        },
        "code": {"run_source_sha256": run_hash, "this_source_sha256": current, "requests": note},
        "system_prompt": system_prompt(variant) if exact else None,
        "action_schema": action_schema(evidence_state=variant == "evidence_state") if exact else None,
        "steps": steps,
    }


def markdown(data):
    """A readable view: the outcome, then every step's screen, reply, action and result."""
    outcome = data["outcome"]
    lines = [
        f"# {data['task']} · seed {data['seed']} · {data['variant']}",
        "",
        f"**Goal:** {data['goal']}",
        "",
        f"**Outcome:** verifier {outcome['verifier_score']}, agent claimed complete: "
        f"{outcome['agent_claimed_complete']}, stop: `{outcome['stop_reason']}`, steps: {outcome['steps']}, "
        f"gate: {outcome['completion_gate']} ({outcome['completion_refusals']} refusals)",
        "",
        f"**Requests:** {data['code']['requests']}.",
    ]
    for step in data["steps"]:
        lines += ["", f"## Step {step['step']} · {step['status']}", ""]
        if step["screenshot"]:
            lines.append(
                f"Screen: `{step['screenshot']}`"
                + (f", app `{step['foreground_package']}`" if step["foreground_package"] else "")
            )
        if step["observation_text"]:
            lines += ["", "Screen as text:", "", "```text", step["observation_text"][:3000], "```"]
        request = step["request"]
        if request:
            current = json.loads(request[-1]["content"].split("\n")[-1])
            # The full element list is in the JSON; here the rest of the context, which the screen text above
            # stands in for: goal, step, previous result, previous evidence, harness status.
            current.pop("observation", None)
            lines += [
                "",
                f"Request: {len(request)} messages (system, then {len(request) - 1} turns). Context:",
                "",
            ]
            lines += ["```json", json.dumps(current, ensure_ascii=False, indent=2), "```"]
        if step["response"]["text"]:
            lines += ["", "Model reply:", "", "```json", str(step["response"]["text"])[:4000], "```"]
        lines += ["", f"Action: `{json.dumps(step['action'], ensure_ascii=False)}`"]
        if step["evidence_state"]:
            lines += [
                "",
                "Evidence register:",
                "",
                "```json",
                json.dumps(step["evidence_state"], ensure_ascii=False, indent=2),
                "```",
            ]
        if step["progress_note"]:
            lines.append(f"Progress note: {step['progress_note']}")
        lines.append(f"Result: `{json.dumps(step['result'], ensure_ascii=False)[:600]}`")
    return "\n".join(lines) + "\n"


def dump(collection, out=None, *, with_requests=True):
    """Write a JSON and a Markdown trajectory per attempt of `collection`; return the JSON paths."""
    collection = Path(collection)
    results = json.loads((collection / "results.json").read_text(encoding="utf-8"))
    # Never next to the collection by default: under results/ that would edit published evidence.
    out = Path(out) if out else ROOT / "runs" / "trajectories" / collection.resolve().name
    out.mkdir(parents=True, exist_ok=True)
    written = []
    for row in results.get("rows", []):
        if not row.get("run_directory"):
            continue
        data = trajectory(collection, row, results.get("metadata") or {}, with_requests=with_requests)
        path = out / f"{row['attempt_id']}.json"
        path.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        path.with_suffix(".md").write_text(markdown(data), encoding="utf-8")
        written.append(path)
    return written


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("collections", nargs="+", help="collection directories, e.g. runs/<id>")
    parser.add_argument("--out", help="output directory (default: runs/trajectories/<collection-id>)")
    parser.add_argument("--no-requests", action="store_true", help="leave out the rebuilt requests")
    args = parser.parse_args(argv)
    for collection in args.collections:
        paths = dump(collection, args.out, with_requests=not args.no_requests)
        print(f"{len(paths)} trajectories written for {collection}")


if __name__ == "__main__":
    main()
