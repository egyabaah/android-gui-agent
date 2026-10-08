"""Command line: ``gui-agent plan | freeze | run | report | doctor`` (``python -m gui_agent`` works too).

``plan``, ``freeze`` and ``report`` never touch an emulator or a model; ``doctor`` only reads. ``run`` drives the named
disposable emulator; every episode runs in a supervised ``_worker`` child process.
"""

import argparse
import hashlib
import json
import math
import os
import sys
from pathlib import Path

from . import doctor, report, runner
from .dotenv import load_dotenv
from .providers.presets import PRESETS, PROJECT_MODEL, PROJECT_PROVIDER, STRUCTURED_MODES
from .supervisor import atomic_json
from .tasks import make_plan


def add_experiment_options(parser):
    parser.add_argument("--tasks", help="Comma-separated task IDs; defaults to all three project tasks.")
    parser.add_argument("--trials", help="Comma-separated trial IDs, e.g. 1 or 1,2,3.")
    parser.add_argument("--variants", help="baseline,evidence_state or either one.")
    parser.add_argument("--phase", choices=["development", "final", "confirmation"], default="development")
    parser.add_argument("--manifest", help="Frozen materialized input manifest required for final execution.")
    parser.add_argument(
        "--manifest-sha256", help="Expected byte hash; defaults to original manifest .sha256 sidecar."
    )
    # The project model is the default; the environment or .env may override it
    # (GUI_AGENT_PROVIDER/MODEL/BASE_URL).
    parser.add_argument(
        "--provider", choices=sorted(PRESETS), default=os.environ.get("GUI_AGENT_PROVIDER", PROJECT_PROVIDER)
    )
    parser.add_argument("--model", default=os.environ.get("GUI_AGENT_MODEL", PROJECT_MODEL))
    parser.add_argument("--base-url", default=os.environ.get("GUI_AGENT_BASE_URL"))
    parser.add_argument("--api-key-env", help="Environment variable name, never the credential itself.")
    parser.add_argument(
        "--structured-mode",
        choices=STRUCTURED_MODES,
        help="How the action schema is enforced; defaults to the provider preset.",
    )
    parser.add_argument("--reasoning-effort", help="Provider reasoning effort, e.g. low or medium (frozen).")
    parser.add_argument("--max-output-tokens", type=int, default=8192)
    parser.add_argument("--temperature", type=float, help="Sampling temperature; default: provider default.")
    parser.add_argument(
        "--expected-returned-model", help="Explicit returned identity for a provider alias/snapshot."
    )
    parser.add_argument(
        "--allow-insecure-http",
        action="store_true",
        help="Explicitly allow keyed HTTP to a trusted local endpoint.",
    )
    parser.add_argument("--text-only", action="store_true")
    parser.add_argument("--max-steps", type=int, default=80)
    parser.add_argument("--max-model-requests", type=int, default=80)
    parser.add_argument("--max-ui-actions", type=int, default=60)
    parser.add_argument("--policy-seconds", type=float, default=900)
    parser.add_argument("--attempt-seconds", type=float, default=1500)
    parser.add_argument("--request-timeout", type=float, default=60)
    parser.add_argument(
        "--request-margin-seconds",
        type=float,
        default=15,
        help="Watchdog slack after the client request timeout.",
    )
    parser.add_argument("--observe-seconds", type=float, default=10, help="Screen observation deadline.")
    parser.add_argument(
        "--execute-seconds", type=float, default=15, help="UI action deadline (typing included)."
    )
    parser.add_argument("--emulator-only", action="store_true")
    parser.add_argument("--allow-task-data-reset", action="store_true")
    parser.add_argument(
        "--avd-name",
        default=os.environ.get("GUI_AGENT_AVD_NAME", "AgenticTum_Disposable"),
        help="Disposable AVD.",
    )
    parser.add_argument("--avd-directory")
    parser.add_argument("--adb")
    parser.add_argument("--console-port", type=int, default=5554)
    parser.add_argument("--androidworld-revision", default=runner.ANDROIDWORLD_REVISION)
    parser.add_argument(
        "--output-dir", default="runs", help="Collections are written here (default: ./runs)."
    )
    parser.add_argument("--plan-output", default=str(Path("runs") / "plan.json"))
    parser.add_argument(
        "--lock-dir", help="Shared directory for exclusive AVD lock; default system temp/agentic-gui-locks."
    )


def build_parser():
    parser = argparse.ArgumentParser(
        prog="gui-agent",
        description="GUI agent for AndroidWorld tasks: plan, freeze inputs, run episodes, report, check the host.",
    )
    commands = parser.add_subparsers(dest="command", required=True, metavar="{plan,freeze,run,report,doctor}")
    shared = argparse.ArgumentParser(add_help=False)
    add_experiment_options(shared)
    commands.add_parser(
        "plan", parents=[shared], help="Write the pending run plan; no emulator or model calls."
    )
    freeze = commands.add_parser(
        "freeze", parents=[shared], help="Materialize and hash task inputs; no emulator or model calls."
    )
    freeze.add_argument("output", help="Manifest path; its .sha256 sidecar is written beside it.")
    commands.add_parser("run", parents=[shared], help="Run episodes on the named disposable emulator (live).")
    check = commands.add_parser(
        "doctor", parents=[shared], help="Check this machine and the configured provider; prints fixes."
    )
    check.add_argument("--live", action="store_true", help="Also require the AndroidWorld host checks.")
    check.add_argument("--probe", action="store_true", help="Send one small request to the provider.")
    summary = commands.add_parser(
        "report", help="Summarize collections: course run log, task x variant table, CSV and JSON."
    )
    summary.add_argument("collections", nargs="+", help="Collection directories, e.g. runs/<id>.")
    summary.add_argument(
        "--annotations",
        help="Human review CSV (failure classes); default <output-dir>/annotations.csv. "
        "A template is written if it does not exist.",
    )
    summary.add_argument("--output-dir", default="results")
    worker = commands.add_parser("_worker")  # internal: one supervised episode
    worker.add_argument("request")
    return parser


def validate_options(args):
    for name in ("max_steps", "max_model_requests", "max_ui_actions"):
        if not 1 <= getattr(args, name) <= 200:
            raise ValueError(f"{name} must be 1..200.")
    for name in (
        "policy_seconds",
        "attempt_seconds",
        "request_timeout",
        "request_margin_seconds",
        "observe_seconds",
        "execute_seconds",
    ):
        if not math.isfinite(getattr(args, name)) or not 0 < getattr(args, name) <= 3600:
            raise ValueError(f"{name} must be finite, positive and at most 3600.")
    if not 1 <= args.max_output_tokens <= 65536:
        raise ValueError("max_output_tokens must be 1..65536.")
    if args.temperature is not None and not (math.isfinite(args.temperature) and 0 <= args.temperature <= 2):
        raise ValueError("temperature must be between 0 and 2.")
    if args.attempt_seconds <= args.policy_seconds:
        raise ValueError("Attempt deadline must leave time for setup and teardown beyond the policy loop.")
    config = runner.execution_config(args)
    if runner.agent_time_budget(config) <= 0:
        raise ValueError(
            "policy_seconds must exceed one worst-case step (observe + request timeout "
            f"+ margin + execute = {runner.step_reserve_seconds(config):g} s)."
        )


def freeze(args, rows):
    target = Path(args.output)
    if target.exists() or Path(str(target) + ".sha256").exists():
        raise ValueError("Refusing to overwrite an existing frozen manifest.")
    types = runner.installed_tasks(
        list(dict.fromkeys(row["task"] for row in rows)), args.androidworld_revision
    )
    atomic_json(target, runner.freeze_document(args, runner.materialize(rows, types)))
    digest = hashlib.sha256(target.read_bytes()).hexdigest()
    Path(str(target) + ".sha256").write_text(digest + "\n", encoding="utf-8")
    print("Frozen task inputs written; zero emulator/model calls:", target)
    print("Original manifest SHA-256:", digest)
    return 0


def plan(args, rows):
    if args.manifest:
        rows = runner.read_manifest(args.manifest, args, rows)
    path = atomic_json(
        args.plan_output,
        {"mode": "PLAN_NOT_EXECUTED", "configuration": runner.execution_config(args), "rows": rows},
    )
    print(f"{len(rows)} pending rows; 0 model/emulator calls. {path}")
    return 0


def main(argv=None):
    load_dotenv(Path(".env"))  # before the parser reads GUI_AGENT_* defaults; real env wins
    args = build_parser().parse_args(argv)
    if args.command == "_worker":
        try:
            return runner.run_worker(args.request)
        except (ValueError, OSError, KeyError, TypeError):
            print("Worker rejected: missing or invalid parent authority/inputs.", file=sys.stderr)
            return 1
    if args.command == "doctor":
        rows, code = doctor.run(args)
        print(doctor.render(rows))
        return code
    if args.command == "report":
        try:
            annotations = args.annotations or Path(args.output_dir) / "annotations.csv"
            result = report.build(args.collections, annotations=annotations)
            print("Report written:", report.write(result, args.output_dir))
            return 0
        except (OSError, ValueError, KeyError, json.JSONDecodeError) as exc:
            print("Report not written:", exc, file=sys.stderr)
            return 1
    try:
        runner.resolve_provider(args)
        validate_options(args)
        # This constructs schema/config only. It never requires a credential or calls a provider.
        runner.policy_for(runner.execution_config(args), "baseline")
        rows = make_plan(
            args.model,
            tasks=args.tasks,
            trials=args.trials,
            variants=args.variants,
            phase=args.phase,
            provider=args.provider,
        )
        if args.command == "freeze":
            return freeze(args, rows)
        if args.command == "plan":
            return plan(args, rows)
        result = runner.execute(args, rows)
        return (
            0
            if result["metadata"]["benchmark_evaluated"] and result["metadata"]["recordings_collected"]
            else 1
        )
    except (RuntimeError, ValueError, OSError, json.JSONDecodeError) as exc:
        print("Execution not completed:", str(exc), file=sys.stderr)
        return 1
