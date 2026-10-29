"""Live-run orchestration: plan and freeze the inputs, then run each episode in a supervised worker process.

cli.py calls it (plan, freeze, run and the internal `_worker`); doctor.py reuses its provider and AndroidWorld
checks. The parent (execute) holds the emulator lock and the watchdog from supervisor.py. The worker
(run_worker) drives the device through device.py and the step loop from agent.py.
"""

import copy
import dataclasses
import hashlib
import importlib
import json
import os
import random
import re
import subprocess
import sys
import uuid
from datetime import UTC, datetime
from pathlib import Path

from .agent import GuiAgent, evaluate_episode
from .device import (
    Recorder,
    environment_metadata,
    find_adb,
    find_avd_directory,
    recover_recording,
    require_console_recording,
    require_emulator,
    require_task_files,
    reset_app_settings,
)
from .providers.presets import resolve
from .supervisor import ExclusiveEmulatorLock, PhaseMonitor, append_event, atomic_json, supervise, write_csv
from .tasks import resolve_tasks

PACKAGE = Path(__file__).resolve().parent


# The AndroidWorld commit every live run is checked against (docs/setup.md installs it).
ANDROIDWORLD_REVISION = "2dfc5ca3dc590efe9c72ce768f2b04182f2f75c7"


# Watchdog deadline per worker phase, in seconds. A phase that overruns stops the worker and the
# batch quarantines the emulator. These are not in the frozen configuration; the source hash pins them.
PHASE_SECONDS = {
    "connect_environment": 180,  # AndroidWorld's connection and accessibility setup: the slowest step
    "reset_environment": 30,
    # Up to five adb calls (force-stop, read, write, read back, rollback write) of ADB_SHELL_TIMEOUT
    # each, so a slow adb fails with the reset's own error instead of a watchdog kill mid-write.
    "reset_app_settings": 90,
    "initialize_task": 180,  # AndroidWorld seeds the task data (contacts, files, messages) over adb
    "recorder_start": 30,
    "recorder_stop": 30,
    "verify": 30,
    "cleanup": 120,  # tear_down removes the seeded data again
    "close_environment": 30,
    "policy_end": 1,  # a marker: the call only stamps the time
}


def resolve_provider(args):
    """Freeze the preset's endpoint, key variable and structured mode into explicit options."""
    resolved = resolve(
        args.provider,
        base_url=args.base_url,
        api_key_env=args.api_key_env,
        structured_mode=args.structured_mode,
        text_only=args.text_only,
    )
    args.base_url, args.api_key_env = resolved["base_url"], resolved["api_key_env"]
    args.structured_mode, args.text_only = resolved["structured_mode"], resolved["text_only"]
    return args


def source_hash():
    """SHA-256 over the relative path and raw bytes of every .py file and every skills/*/SKILL.md file.

    The skills are prompt text (skills.app_skills), so they are code for this purpose. A tree without
    SKILL.md files, such as every published tag, hashes exactly as before skills existed.

    Frozen into manifests and collections, so any code change refuses a frozen manifest (read_manifest)
    and a worker started from other code: a published series can only be rerun at its tag. It hashes
    raw bytes, so a checkout must keep LF line endings: a CRLF checkout on Windows would hash
    differently (see .gitattributes).
    """
    h = hashlib.sha256()
    for path in sorted([*PACKAGE.rglob("*.py"), *PACKAGE.glob("skills/*/SKILL.md")]):
        h.update(path.relative_to(PACKAGE.parent).as_posix().encode())
        h.update(path.read_bytes())
    return h.hexdigest()


def collection_state(rows):
    """Completeness flags of a collection, recomputed from its rows on every write.

    Rows that never ran are still "pending", so a batch that stopped early reports False.
    `deliverables_complete` stays False here: the video review and the failure analysis are manual.
    """
    return {
        "benchmark_evaluated": bool(rows) and all(r["status"] == "evaluated" for r in rows),
        "recordings_collected": bool(rows) and all((r.get("recording") or {}).get("present") for r in rows),
        "deliverables_complete": False,
    }


def execution_config(args):
    """Nonsecret configuration frozen into every attempted run."""
    return {
        name: getattr(args, name)
        for name in (
            "provider",
            "model",
            "base_url",
            "api_key_env",
            "structured_mode",
            "reasoning_effort",
            "max_output_tokens",
            "temperature",
            "expected_returned_model",
            "allow_insecure_http",
            "text_only",
            "max_steps",
            "max_model_requests",
            "max_ui_actions",
            "policy_seconds",
            "attempt_seconds",
            "request_timeout",
            "observe_seconds",
            "execute_seconds",
            "request_margin_seconds",
        )
    }


def step_reserve_seconds(config):
    """Worst-case duration of one agent step under the phase watchdog."""
    return (
        config["observe_seconds"]
        + config["request_timeout"]
        + config["request_margin_seconds"]
        + config["execute_seconds"]
    )


def agent_time_budget(config):
    """Soft episode budget: the agent must stop one full step before the hard policy deadline.

    The agent checks its clock only between steps, so an equal budget would let the
    watchdog kill an ordinary slow episode before it could stop and be verified.
    """
    return config["policy_seconds"] - step_reserve_seconds(config)


def policy_for(config, variant):
    """Build the model policy for one variant from the frozen configuration.

    Builds only: no request is sent and no credential is needed, so plan, freeze, run and doctor can call
    it to validate the options early. require_provider_configuration checks the key before a run.
    """
    from .policy import create_policy

    return create_policy(
        config["provider"],
        config["model"],
        variant=variant,
        timeout=config["request_timeout"],
        base_url=config["base_url"],
        api_key_env=config["api_key_env"],
        images=not config["text_only"],
        expected_returned_model=config["expected_returned_model"],
        allow_insecure_http=config["allow_insecure_http"],
        structured_mode=config["structured_mode"],
        reasoning_effort=config["reasoning_effort"],
        max_output_tokens=config["max_output_tokens"],
        temperature=config["temperature"],
    )


def require_provider_configuration(policy):
    """Refuse a missing API key before any task is touched; return the offline preflight facts."""
    preflight = policy.preflight()
    if preflight.get("api_key_configured") is False:
        raise ValueError("Provider credential is not configured; no task was initialized.")
    return preflight


def installed_tasks(names, expected_revision):
    """Inspect the installed checkout and registry; no emulator initialization."""
    if not expected_revision or not re.fullmatch(r"[0-9a-f]{40}", expected_revision):
        raise ValueError("An exact --androidworld-revision SHA is required.")
    try:
        import android_world
        from android_world import registry
    except ImportError as exc:
        raise RuntimeError("Use the prepared AndroidWorld Python environment.") from exc
    location = Path(android_world.__file__).resolve().parent
    revision = subprocess.run(
        ["git", "-C", str(location), "rev-parse", "HEAD"], capture_output=True, text=True, timeout=10
    )
    if revision.returncode or revision.stdout.strip() != expected_revision:
        raise ValueError("Installed AndroidWorld revision does not match the requested SHA.")
    dirty = subprocess.run(
        ["git", "-C", str(location), "status", "--porcelain", "--untracked-files=no"],
        capture_output=True,
        text=True,
        timeout=10,
    )
    if dirty.returncode or dirty.stdout.strip():
        raise ValueError("Installed AndroidWorld has tracked changes; freeze a clean upstream checkout.")
    task_registry = registry.TaskRegistry()
    return resolve_tasks(task_registry.get_registry(task_registry.ANDROID_WORLD_FAMILY), names)


# How a dataclass in task params (AndroidWorld's sqlite_schema_utils.Expense, say) is stored in JSON.
DATACLASS_KEY = "__dataclass__"


def params_to_json(value):
    """Task params in a form JSON can hold: a dataclass becomes its fields plus DATACLASS_KEY.

    Plain params (the three course tasks) come back unchanged, so their params_sha256 does not move.
    """
    if dataclasses.is_dataclass(value) and not isinstance(value, type):
        kind = type(value)
        fields = {
            field.name: params_to_json(getattr(value, field.name)) for field in dataclasses.fields(value)
        }
        return {DATACLASS_KEY: f"{kind.__module__}:{kind.__qualname__}", **fields}
    if isinstance(value, dict):
        return {key: params_to_json(item) for key, item in value.items()}
    if isinstance(value, (list, tuple)):
        return [params_to_json(item) for item in value]
    return value


def params_from_json(value, *, allowed_modules=("android_world.",)):
    """The inverse of params_to_json, for the task constructor. Only AndroidWorld classes are rebuilt."""
    if isinstance(value, dict):
        if DATACLASS_KEY in value:
            module, _, name = str(value[DATACLASS_KEY]).partition(":")
            if not any(module == allowed or module.startswith(allowed) for allowed in allowed_modules):
                raise ValueError(
                    f"Refusing to rebuild {module}:{name}; only android_world classes are allowed."
                )
            kind = importlib.import_module(module)
            for part in name.split("."):
                kind = getattr(kind, part, None)
            # Only a dataclass defined in that module under that name: a name may not walk to an imported
            # module's function (adb_utils:os.system) or to anything else that could run on construction.
            if not (
                isinstance(kind, type)
                and dataclasses.is_dataclass(kind)
                and kind.__module__ == module
                and kind.__qualname__ == name
            ):
                raise ValueError(f"Refusing to rebuild {module}:{name}: not a dataclass defined there.")
            fields = {
                key: params_from_json(item, allowed_modules=allowed_modules) for key, item in value.items()
            }
            fields.pop(DATACLASS_KEY)
            return kind(**fields)
        return {key: params_from_json(item, allowed_modules=allowed_modules) for key, item in value.items()}
    if isinstance(value, list):
        return [params_from_json(item, allowed_modules=allowed_modules) for item in value]
    return value


def materialize(rows, task_types):
    """Save actual generated params once per case; variants receive deep copies."""
    import numpy as np

    cases = {}
    prepared = copy.deepcopy(rows)
    for row in prepared:
        case_id = row["case_id"]
        if case_id not in cases:
            random.seed(row["seed"])
            np.random.seed(row["seed"])
            cases[case_id] = params_to_json(task_types[row["task"]].generate_random_params())
        row["params"] = copy.deepcopy(cases[case_id])
        row["params_sha256"] = canonical_hash(row["params"])
    return prepared


def canonical_hash(value):
    """SHA-256 of the canonical JSON form of a value (sorted keys, UTF-8, NaN rejected)."""
    return hashlib.sha256(
        json.dumps(value, sort_keys=True, ensure_ascii=False, allow_nan=False).encode()
    ).hexdigest()


def freeze_document(args, rows):
    """The frozen-input manifest: materialized rows plus the code hash, AndroidWorld revision and settings.

    Inputs only (state "frozen_inputs_not_results"); read_manifest refuses one that carries results.
    """
    return {
        "format": "GUI_EXPERIMENT_V1",
        "state": "frozen_inputs_not_results",
        "created_utc": datetime.now(UTC).isoformat(),
        "source_sha256": source_hash(),
        "androidworld_revision": args.androidworld_revision,
        "configuration": execution_config(args),
        "rows": rows,
    }


def read_manifest(path, args, selected_rows):
    """Return the manifest's rows for the selected plan rows, after proving it is still the frozen input.

    Raises ValueError, before anything runs, when:
    - the manifest's byte hash does not match its .sha256 sidecar or --manifest-sha256 (or neither exists);
    - the code (source_hash), the provider and budget configuration or the AndroidWorld revision differ
      from the freeze;
    - a row is duplicated, not pending, not materialized, has params that do not match their hash, or
      already holds a result;
    - the two variants of a case differ in seed or params;
    - a selected row is missing or differs in case, phase, seed, model or provider.
    After the freeze, a change to code, prompts, model or budgets starts a new series (CONTRIBUTING.md),
    so each mismatch is a refusal, not a warning. The returned rows are copies stamped with the
    manifest hash.
    """
    original = Path(path).read_bytes()
    sidecar = Path(str(path) + ".sha256")
    expected = args.manifest_sha256 or (
        sidecar.read_text(encoding="utf-8").strip() if sidecar.is_file() else None
    )
    if (
        not expected
        or not re.fullmatch(r"[0-9a-f]{64}", expected)
        or hashlib.sha256(original).hexdigest() != expected
    ):
        raise ValueError(
            "Frozen manifest byte hash is missing or differs; use its original .sha256 or --manifest-sha256."
        )
    document = json.loads(original)
    if document.get("format") != "GUI_EXPERIMENT_V1" or document.get("state") != "frozen_inputs_not_results":
        raise ValueError("Manifest is not a frozen GUI_EXPERIMENT_V1 input document.")
    if document.get("source_sha256") != source_hash():
        raise ValueError("Code differs from the frozen manifest.")
    if document.get("configuration") != execution_config(args):
        raise ValueError("Provider/settings/budgets differ from the frozen manifest.")
    if document.get("androidworld_revision") != args.androidworld_revision:
        raise ValueError("AndroidWorld revision differs from the manifest.")
    available = {}
    cases = {}
    for row in document.get("rows", []):
        key = (row.get("task"), row.get("trial"), row.get("variant"))
        if key in available or row.get("status") != "pending" or not isinstance(row.get("params"), dict):
            raise ValueError("Duplicate, nonpending or unmaterialized manifest row.")
        if row.get("params_sha256") != canonical_hash(row["params"]):
            raise ValueError("Task params do not match their recorded hash.")
        if any(
            row.get(field) is not None
            for field in ("success", "verifier_score", "verifier_success", "agent_claimed_complete")
        ):
            raise ValueError("Input manifest contains results.")
        case_id = row.get("case_id")
        identity = (row.get("task"), row.get("seed"), row["params_sha256"])
        if case_id in cases and cases[case_id] != identity:
            raise ValueError("Paired cases have different seeds or params.")
        cases[case_id] = identity
        available[key] = row
    result = []
    for selected in selected_rows:
        key = (selected["task"], selected["trial"], selected["variant"])
        if key not in available:
            raise ValueError("Selected row is not in the frozen manifest.")
        row = available[key]
        for field in ("case_id", "phase", "seed", "requested_model", "provider"):
            if row.get(field) != selected[field]:
                raise ValueError("Selected case identity differs from manifest.")
        selected_row = copy.deepcopy(row)
        selected_row["source_manifest_sha256"] = hashlib.sha256(original).hexdigest()
        result.append(selected_row)
    return result


class MonitoredEnvironment:
    """The AndroidWorld adapter with each call announced to the PhaseMonitor, so the parent can time it.

    verify() first stamps "policy_end", so the policy_seconds window closes before the verifier runs.
    """

    def __init__(self, environment, monitor, *, observe_seconds, execute_seconds):
        self.environment, self.monitor = environment, monitor
        self.observe_seconds, self.execute_seconds = observe_seconds, execute_seconds

    def observe(self):
        return self.monitor.call("observe", self.observe_seconds, self.environment.observe)

    def execute(self, action):
        return self.monitor.call("execute_action", self.execute_seconds, self.environment.execute, action)

    def verify(self):
        self.monitor.call("policy_end", PHASE_SECONDS["policy_end"], lambda: None)
        return self.monitor.call("verify", PHASE_SECONDS["verify"], self.environment.verify)


class MonitoredPolicy:
    """The policy with each model request announced to the PhaseMonitor, under `timeout` seconds.

    `real_model = True` is needed on the wrapper itself: GuiAgent counts model requests (the
    --max-model-requests budget and the result fields) only for policies that declare it, and this
    wrapper forwards decide() alone, so it would otherwise count none.
    """

    real_model = True

    def __init__(self, policy, monitor, timeout):
        self.policy, self.monitor, self.timeout = policy, monitor, timeout

    def decide(self, *args):
        return self.monitor.call("model_request", self.timeout, self.policy.decide, *args)


def verify_worker_authority(request):
    """Reject standalone/stale worker requests before reset or task setup."""
    if request.get("emulator_only") is not True or request.get("allow_task_data_reset") is not True:
        raise ValueError("Worker lacks explicit disposable-task reset authorization.")
    lock = json.loads(Path(request["lock_path"]).read_text(encoding="utf-8"))
    if (
        lock.get("state") != "active"
        or lock.get("owner_token") != request.get("lock_token")
        or lock.get("pid") != os.getppid()
        or lock.get("serial") != request.get("serial")
    ):
        raise ValueError("Worker is not owned by the active emulator-lock parent.")
    inputs_path = Path(request["run_dir"]).parents[1] / "inputs.json"
    inputs = json.loads(inputs_path.read_text(encoding="utf-8"))
    if (
        canonical_hash(inputs) != request.get("inputs_sha256")
        or inputs.get("source_sha256") != source_hash()
        or inputs.get("configuration") != request.get("configuration")
        or inputs.get("androidworld_revision") != request.get("androidworld_revision")
    ):
        raise ValueError("Worker inputs differ from the parent's frozen source/configuration.")
    fields = ("case_id", "task", "trial", "variant", "seed", "params", "params_sha256", "phase")
    if not any(
        all(row.get(field) == request["row"].get(field) for field in fields) for row in inputs.get("rows", [])
    ):
        raise ValueError("Worker case is not part of the parent's frozen inputs.")


def run_worker(request_path):
    """One disposable task episode in the worker process; the parent owns the watchdog and the lock.

    Phases, in order, each announced to the parent with its PHASE_SECONDS deadline: check the worker's
    authority and the emulator identity again, connect to AndroidWorld, reset the environment, reset
    Markor's settings, initialize the task, start the recording, run the policy loop and the official
    verifier, stop the recording, tear the task down, close the environment.
    result.json is rewritten after each stage that matters. The official score is saved before the
    terminal screenshot and the recorder stop, because those can hang and get the worker killed.
    Returns 0 when teardown and the recorder stop are confirmed, else 2: the parent then treats the
    device as unsafe and quarantines the lock.
    """
    request = json.loads(Path(request_path).read_text(encoding="utf-8"))
    verify_worker_authority(request)
    run_dir = Path(request["run_dir"])
    row, config = request["row"], request["configuration"]
    monitor = PhaseMonitor(run_dir)
    env, task, recorder = None, None, None
    device_may_have_changed = False
    row.update(attempt_id=request["attempt_id"], status="initializing", cleanup_status="pending")
    atomic_json(run_dir / "result.json", row)
    try:
        import numpy as np
        from android_world.env import env_launcher

        from .android_env import AndroidWorldEnvironment

        # Revalidate identity in the child before task data can change.
        require_emulator(request["adb"], request["console_port"], request["avd_name"])
        task_types = installed_tasks([row["task"]], request["androidworld_revision"])
        policy = policy_for(config, row["variant"])
        require_provider_configuration(policy)
        # From here on the device may differ from its clean state: connecting already changes settings
        # (AndroidWorld freezes the date), then come the environment reset, Markor's settings file and the
        # task itself. Any failure from this point keeps the emulator lock quarantined.
        device_may_have_changed = True
        env = monitor.call(
            "connect_environment",
            PHASE_SECONDS["connect_environment"],
            env_launcher.load_and_setup_env,
            console_port=request["console_port"],
            emulator_setup=False,
            adb_path=request["adb"],
        )
        random.seed(row["seed"])
        np.random.seed(row["seed"])
        task = task_types[row["task"]](params_from_json(copy.deepcopy(row["params"])))
        monitor.call("reset_environment", PHASE_SECONDS["reset_environment"], env.reset, go_home=True)
        row["app_settings_reset"] = monitor.call(
            "reset_app_settings",
            PHASE_SECONDS["reset_app_settings"],
            reset_app_settings,
            request["adb"],
            request["serial"],
            row["task"],
        )
        monitor.call("initialize_task", PHASE_SECONDS["initialize_task"], task.initialize_task, env)
        row["goal"] = str(task.goal)
        recorder = Recorder(request["adb"], request["serial"], run_dir, request["avd_directory"])
        atomic_json(
            run_dir / "recording_state.json",
            {
                "output_path": str(recorder.output_path),
                "file_name": recorder.file_name,
                "avd_directory": str(recorder.avd_directory),
                "started": False,
            },
        )
        monitor.call("recorder_start", PHASE_SECONDS["recorder_start"], recorder.start)
        atomic_json(
            run_dir / "recording_state.json",
            {
                "output_path": str(recorder.output_path),
                "file_name": recorder.file_name,
                "avd_directory": str(recorder.avd_directory),
                "started": True,
            },
        )
        wrapped = MonitoredEnvironment(
            # 0.5 s between the extra reads that wait for a screen to settle (android_env.SETTLE_CHECKS).
            AndroidWorldEnvironment(env, task, settle_seconds=0.5),
            monitor,
            observe_seconds=config["observe_seconds"],
            execute_seconds=config["execute_seconds"],
        )
        # The client timeout fires first; the watchdog margin turns a slow provider into an agent error.
        monitored_policy = MonitoredPolicy(
            policy, monitor, config["request_timeout"] + config["request_margin_seconds"]
        )
        row["agent_time_budget_seconds"] = agent_time_budget(config)
        agent = GuiAgent(
            wrapped,
            monitored_policy,
            run_dir,
            max_steps=config["max_steps"],
            max_model_requests=config["max_model_requests"],
            max_ui_actions=config["max_ui_actions"],
            max_episode_seconds=row["agent_time_budget_seconds"],
            # The gate reads the evidence register, which only evidence_state writes.
            completion_gate=row["variant"] == "evidence_state",
            # The first `infeasible` is returned once with a request to list what is still untried.
            max_infeasible_refusals=1,
        )
        row["status"] = "running"
        atomic_json(run_dir / "result.json", row)
        monitor.call("policy_start", config["policy_seconds"], lambda: None)
        result = evaluate_episode(agent, str(task.goal))
        row.update(
            result,
            status="evaluated" if result["verifier_score"] is not None else "error_unverified",
            trace="trace.jsonl",
            failure_analysis="pending_manual_review",
        )
        # Persist the official score now: the terminal capture and recorder stop below can hang,
        # and the parent watchdog then kills this process.
        atomic_json(run_dir / "result.json", row)
        # Record terminal view even when the final action hit the step limit.
        try:
            terminal = wrapped.observe()
            (run_dir / "terminal.png").write_bytes(terminal.image_bytes)
        except Exception as exc:
            row["terminal_capture_error"] = type(exc).__name__
    except Exception as exc:
        row.update(status="error_unverified", error_type=type(exc).__name__)
        # Our own setup errors (plain RuntimeError or ValueError) name the fix, so keep their text. A
        # library can raise these types too, so every credential value is redacted first. Other
        # exception types, from libraries or providers, keep only their class name.
        if type(exc) in (RuntimeError, ValueError):
            message = _redact_credentials(str(exc), config)
            if message is not None:
                row["error_message"] = message[:500]
    finally:
        if monitor.policy_started_monotonic is not None and monitor.policy_finished_monotonic is None:
            monitor.call("policy_end", PHASE_SECONDS["policy_end"], lambda: None)
        if recorder and recorder.start_attempted:
            try:
                row["recording"] = monitor.call(
                    "recorder_stop", PHASE_SECONDS["recorder_stop"], recorder.stop
                )
            except Exception as exc:
                row["recording"] = {
                    "present": False,
                    "error_type": type(exc).__name__,
                    "visual_review": "incomplete",
                }
        else:
            row["recording"] = {"present": False, "visual_review": "unavailable"}
        row["recorder_stop_confirmed"] = (
            not (recorder and recorder.start_attempted) or recorder.stop_acknowledged
        )
        # Save score/video even if teardown subsequently hangs.
        atomic_json(run_dir / "result.json", row)
        if task is not None and getattr(task, "initialized", False):
            try:
                monitor.call("cleanup", PHASE_SECONDS["cleanup"], task.tear_down, env)
                row["cleanup_status"] = "complete"
            except Exception as exc:
                row.update(cleanup_status="failed", cleanup_error_type=type(exc).__name__)
        elif device_may_have_changed:
            row["cleanup_status"] = "unknown_after_initialization_failure"
        else:
            row["cleanup_status"] = "not_needed"
        atomic_json(run_dir / "result.json", row)
        if env is not None:
            try:
                monitor.call("close_environment", PHASE_SECONDS["close_environment"], env.close)
            except Exception as exc:
                row["close_error_type"] = type(exc).__name__
        atomic_json(run_dir / "result.json", row)
    return 0 if row["cleanup_status"] in {"complete", "not_needed"} and row["recorder_stop_confirmed"] else 2


# Environment variables whose values are credentials: every provider preset's key ends in _API_KEY.
CREDENTIAL_SUFFIXES = ("_API_KEY", "_TOKEN", "_SECRET")


def _redact_credentials(text, config):
    """`text` with credential values replaced by [REDACTED], or None when it must not be kept at all.

    The configured key is protected at any length: a value shorter than 8 characters cannot be
    replaced without garbling the text, so a message that holds one returns None. Other
    credential-like variables are replaced from 8 characters on; shorter values there are flags
    (such as =1), and replacing them would garble every message.
    """
    configured = os.environ.get(config.get("api_key_env") or "") or ""
    if configured and len(configured) < 8 and configured in text:
        return None
    names = {name for name in os.environ if name.endswith(CREDENTIAL_SUFFIXES)}
    values = {os.environ.get(name) or "" for name in names} | {configured}
    for value in sorted(values, key=len, reverse=True):  # longest first: one key may contain another
        if len(value) >= 8:
            text = text.replace(value, "[REDACTED]")
    return text


def worker_environment():
    """The worker imports this exact source tree, installed or not, with gRPC's info logging off.

    AndroidEnv runs every adb command with stderr merged into its output, and AndroidWorld reads some of
    that output as data: clear_directory deletes a folder's files when `ls -1` prints anything. On macOS,
    gRPC's poll engine prints fork notes ("FD from fork parent still in poll list") to stderr, so an empty
    Markor folder looked non-empty, the delete failed and MarkorCreateNoteAndSms could not start. The
    Linux reference host never hit this (its gRPC uses another polling engine); the setting is harmless
    there. An explicit GRPC_VERBOSITY still wins.
    """
    env = dict(os.environ)
    env["PYTHONPATH"] = os.pathsep.join(filter(None, [str(PACKAGE.parent), env.get("PYTHONPATH")]))
    env.setdefault("GRPC_VERBOSITY", "ERROR")
    return env


def write_collection(out, metadata, rows):
    """Rewrite results.json (atomically) and the results.csv summary from the current rows.

    execute calls it before every attempt and after each one, so an interrupted batch still leaves a
    consistent record. The completeness flags are recomputed into `metadata` each time.
    """
    metadata.update(collection_state(rows))
    atomic_json(out / "results.json", {"metadata": metadata, "rows": rows})
    write_csv(
        out / "results.csv",
        [
            {
                key: row.get(key)
                for key in (
                    "attempt_id",
                    "case_id",
                    "variant",
                    "task",
                    "trial",
                    "seed",
                    "status",
                    "verifier_score",
                    "verifier_success",
                    "agent_claimed_complete",
                    "steps",
                    "real_model_calls",
                    "cleanup_status",
                )
            }
            for row in rows
        ],
    )


def execute(args, rows):
    """Run the planned rows one by one on the named emulator; return {"metadata", "rows"}.

    The options, manifest, provider key and host checks all run before any task data is changed; a
    failed check raises RuntimeError or ValueError. Everything is written to a new collection directory
    under --output-dir: inputs.json, results.json and .csv, attempts.jsonl and attempts/<id>/ per episode.
    Each row runs in its own worker process, under the emulator lock that is held for the whole batch.

    The batch stops at the first unsafe attempt (killed or failed worker, unconfirmed teardown, recorder
    stop or environment close) and quarantines the lock: the device state is then unknown, and a person
    must review the attempt before the emulator is used again. It also stops, without quarantine, when
    an attempt has no recording.
    """
    if not args.emulator_only or not args.allow_task_data_reset:
        raise RuntimeError(
            "run requires --emulator-only and --allow-task-data-reset for the named disposable AVD."
        )
    if args.phase in ("final", "confirmation") and not args.manifest:
        raise ValueError(
            f"{args.phase.capitalize()} execution requires --manifest with materialized frozen inputs."
        )
    config = execution_config(args)
    preflight = require_provider_configuration(policy_for(config, rows[0]["variant"]))
    # Resolve all inputs before opening a mutable emulator session.
    types = installed_tasks(list(dict.fromkeys(row["task"] for row in rows)), args.androidworld_revision)
    rows = read_manifest(args.manifest, args, rows) if args.manifest else materialize(rows, types)
    adb = find_adb(args.adb)
    serial = require_emulator(adb, args.console_port, args.avd_name)
    avd_directory = find_avd_directory(args.avd_name, args.avd_directory)
    platform = environment_metadata(adb, serial)
    require_console_recording(adb, serial)
    require_task_files(adb, serial, [row["task"] for row in rows])
    out = (Path(args.output_dir) / uuid.uuid4().hex).resolve()
    out.mkdir(parents=True, exist_ok=False)
    frozen = freeze_document(args, rows)
    atomic_json(out / "inputs.json", frozen)
    metadata = {
        "mode": "ANDROIDWORLD_LIVE",
        "started_utc": datetime.now(UTC).isoformat(),
        "configuration": config,
        "code_sha256": source_hash(),
        "androidworld_revision": args.androidworld_revision,
        "serial": serial,
        "avd_name": args.avd_name,
        "python": sys.version,
        "preflight": preflight,
        "environment": platform,
        "environment_sha256": canonical_hash(platform),
        "inputs_sha256": canonical_hash(frozen),
        "deliverables_complete": False,
        "delivery_review": "pending: full videos, scores, traces and failure analysis",
    }
    if args.manifest:
        metadata["source_manifest_path"] = str(Path(args.manifest).resolve())
        metadata["source_manifest_sha256"] = rows[0]["source_manifest_sha256"]
    write_collection(out, metadata, rows)
    lock = ExclusiveEmulatorLock(serial, args.lock_dir).acquire()
    try:
        for row in rows:
            attempt_id = uuid.uuid4().hex
            run_dir = out / "attempts" / attempt_id
            run_dir.mkdir(parents=True, exist_ok=False)
            row.update(attempt_id=attempt_id, status="started", run_directory=str(run_dir.relative_to(out)))
            row["source_manifest_sha256"] = metadata.get("source_manifest_sha256")
            append_event(
                out / "attempts.jsonl",
                {
                    "event": "started",
                    "attempt_id": attempt_id,
                    "case_id": row["case_id"],
                    "variant": row["variant"],
                    "utc": datetime.now(UTC).isoformat(),
                },
            )
            request = {
                "attempt_id": attempt_id,
                "row": row,
                "configuration": config,
                "run_dir": str(run_dir),
                "adb": adb,
                "serial": serial,
                "avd_directory": str(avd_directory),
                "avd_name": args.avd_name,
                "console_port": args.console_port,
                "androidworld_revision": args.androidworld_revision,
            }
            # The worker re-checks the lock, the inputs hash and these two flags (verify_worker_authority)
            # before it touches the device, so a stray or stale request file cannot reset anything.
            request.update(
                lock_path=str(lock.path),
                lock_token=lock.token,
                inputs_sha256=metadata["inputs_sha256"],
                emulator_only=True,
                allow_task_data_reset=True,
            )
            atomic_json(run_dir / "request.json", request)
            write_collection(out, metadata, rows)
            watchdog = supervise(
                [sys.executable, "-B", "-m", "gui_agent", "_worker", str(run_dir / "request.json")],
                run_dir,
                attempt_seconds=args.attempt_seconds,
                policy_seconds=args.policy_seconds,
                env=worker_environment(),
            )
            result_path = run_dir / "result.json"
            result = json.loads(result_path.read_text(encoding="utf-8")) if result_path.is_file() else {}
            row.update(result, watchdog=watchdog)
            interrupted = watchdog["stop_reason"] != "completed" or watchdog["exitcode"] != 0
            row["aborted"] = interrupted
            if interrupted:
                # A score saved before the interruption stays evaluated; the abort is recorded beside it.
                row["infrastructure_error"] = watchdog["stop_reason"]
                if row.get("status") != "evaluated":
                    row["status"] = "aborted"
                if not (row.get("recording") or {}).get("present"):
                    row["recording"] = recover_recording(adb, serial, run_dir, avd_directory)
            # Unsafe: the device state after this attempt is unknown, so no later episode may run on it.
            unsafe = (
                interrupted
                or row.get("cleanup_status") not in {"complete", "not_needed"}
                or row.get("close_error_type")
                or row.get("recorder_stop_confirmed") is not True
            )
            atomic_json(result_path, row)
            append_event(
                out / "attempts.jsonl",
                {
                    "event": "finished",
                    "attempt_id": attempt_id,
                    "status": row["status"],
                    "verifier_score": row.get("verifier_score"),
                    "utc": datetime.now(UTC).isoformat(),
                },
            )
            write_collection(out, metadata, rows)
            if unsafe:
                lock.quarantine(
                    "Interrupted worker or unconfirmed teardown; inspect recorded attempt before reuse."
                )
                metadata["quarantined_lock"] = str(lock.path)
                break
            if not (row.get("recording") or {}).get("present"):
                metadata["stopped_reason"] = "recording_unavailable"
                break
    except BaseException as exc:
        # The device state is unknown after any error here (Ctrl-C included): quarantine, then re-raise.
        if lock.token and not lock.quarantined:
            lock.quarantine(type(exc).__name__)
        raise
    finally:
        if lock.quarantined:
            metadata["quarantined_lock"] = str(lock.path)
        if lock.token and not lock.quarantined:
            lock.release()
        write_collection(out, metadata, rows)
    print("Recorded attempts:", out)
    print("Official verifiers completed:", metadata["benchmark_evaluated"])
    print("Recording files collected:", metadata["recordings_collected"])
    print("Full playback review and failure analysis remain pending.")
    return {"metadata": metadata, "rows": rows}
