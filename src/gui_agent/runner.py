"""Por defecto crea un plan con resultados null. --execute usa SOLO un emulador dedicado."""
import argparse
import copy
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import random
import re
import shutil
import subprocess
import sys
import time
import uuid

from .agent import GuiAgent, evaluate_episode
from .tasks import TASKS, VARIANTS, make_plan, resolve_tasks
from .supervisor import atomic_json, append_event, ExclusiveEmulatorLock, PhaseMonitor, supervise, write_csv

PACKAGE = Path(__file__).resolve().parent


def find_adb(explicit=None):
    candidates = [explicit, shutil.which("adb"),
                  str(Path.home()/"AppData/Local/Android/Sdk/platform-tools/adb.exe"),
                  str(Path.home()/"Android/Sdk/platform-tools/adb"),
                  str(Path.home()/"Library/Android/sdk/platform-tools/adb")]
    for path in candidates:
        if path and Path(path).is_file():
            return str(Path(path).resolve())
    raise RuntimeError("Falta adb. Sigue INSTALACION_Y_EJECUCION.md; no se instala automáticamente.")


def require_emulator(adb, console_port, expected_avd):
    if not expected_avd or not re.fullmatch(r"[A-Za-z0-9_-]{1,80}", expected_avd):
        raise ValueError("Indica --avd-name con el nombre exacto del AVD descartable que has creado.")
    if console_port < 5554 or console_port > 5682 or console_port % 2:
        raise ValueError("Puerto de consola de emulador inválido.")
    serial = f"emulator-{console_port}"
    check = subprocess.run([adb, "-s", serial, "get-state"], capture_output=True, text=True, timeout=10)
    if check.returncode or check.stdout.strip() != "device":
        raise RuntimeError(f"No está disponible el emulador {serial}.")
    identity = subprocess.run([adb, "-s", serial, "emu", "avd", "name"],
                              capture_output=True, text=True, timeout=10)
    lines = [line.strip() for line in identity.stdout.splitlines() if line.strip() and line.strip() != "OK"]
    if identity.returncode or lines != [expected_avd]:
        raise RuntimeError("El nombre del AVD conectado no coincide con --avd-name; no se modificaron sus apps.")
    return serial


def find_avd_directory(avd_name, explicit=None):
    """Lee la ruta declarada por el SDK; no modifica configuración ni snapshots."""
    avd_root = Path(os.environ.get("ANDROID_AVD_HOME", str(Path.home()/".android/avd")))
    candidate = Path(explicit) if explicit else avd_root / (avd_name + ".avd")
    descriptor = avd_root / (avd_name + ".ini")
    if not explicit and descriptor.is_file():
        for line in descriptor.read_text(encoding="utf-8").splitlines():
            if line.startswith("path="):
                candidate = Path(line.partition("=")[2])
                break
    candidate = candidate.expanduser().resolve()
    if not candidate.is_dir() or not (candidate / "config.ini").is_file():
        raise RuntimeError("No se localiza el directorio del AVD para recoger el vídeo; usa --avd-directory.")
    return candidate


class Recorder:
    """Consola WebM con límite solicitado explícito; duración real requiere prueba.

    Requiere una versión del emulador que soporte `emu screenrecord`. El vídeo
    se conserva en console_out y se copia; su integridad se revisa manualmente.
    """
    def __init__(self, adb, serial, run_dir, avd_directory=None):
        if not re.fullmatch(r"emulator-\d+", serial):
            raise ValueError("No se permiten dispositivos físicos.")
        self.adb, self.serial, self.run_dir = adb, serial, Path(run_dir)
        self.file_name = "agentic_tum_" + uuid.uuid4().hex + ".webm"
        self.output_path = (self.run_dir / self.file_name).resolve()
        self.avd_directory = Path(avd_directory) if avd_directory else None
        self.started, self.start_time = False, None
        self.start_attempted, self.stop_acknowledged = False, False

    def command(self, operation):
        options = ["--time-limit", "14400"] if operation == "start" else []
        result = subprocess.run([self.adb, "-s", self.serial, "emu", "screenrecord", operation,
                                 *options, str(self.output_path)],
                                capture_output=True, text=True, timeout=15)
        with (self.run_dir / "recording_command.log").open("a", encoding="utf-8") as handle:
            handle.write(operation + "\n" + result.stdout + result.stderr + "\n")
        ok = result.returncode == 0 and "OK" in result.stdout.splitlines() and "KO:" not in result.stdout
        return ok, result

    def start(self):
        if self.avd_directory is None:
            raise RuntimeError("Falta la ruta del AVD; no se inicia una grabación imposible de recoger.")
        self.start_attempted = True
        self.start_time = time.monotonic()
        ok, result = self.command("start")
        if not ok:
            raise RuntimeError("El emulador no inició la grabación: " + result.stdout + result.stderr)
        self.started = True

    def stop(self):
        if not self.start_attempted:
            return {"present": False, "start_attempted": False, "stop_acknowledged": None}
        elapsed = time.monotonic()-self.start_time
        ok, result = self.command("stop")
        self.stop_acknowledged = ok
        # Recent emulators write absolute targets directly; older ones may use console_out.
        source = self.output_path if self.output_path.is_file() else self.avd_directory / "console_out" / self.file_name
        local = self.run_dir / "recording.webm"
        if ok and source.is_file():
            shutil.copyfile(source, local)
        present = ok and local.is_file() and local.stat().st_size > 0
        return {"present": present, "file": local.name if present else None,
                "source_preserved": str(source), "run_seconds": elapsed,
                "backend": "emulator_console_webm", "start_attempted": self.start_attempted,
                "start_acknowledged": self.started, "stop_acknowledged": ok,
                "full_episode_visually_verified": None, "visual_review": "pending",
                "error": (result.stdout + result.stderr).strip() if not present else None}


def source_hash():
    h = hashlib.sha256()
    for path in sorted(PACKAGE.rglob("*.py")):
        h.update(path.relative_to(PACKAGE.parent).as_posix().encode())
        h.update(path.read_bytes())
    return h.hexdigest()


def collection_state(rows):
    return {"benchmark_evaluated": bool(rows) and all(r["status"] == "evaluated" for r in rows),
            "recordings_collected": bool(rows) and all((r.get("recording") or {}).get("present") for r in rows),
            "deliverables_complete": False}



def execution_config(args):
    """Nonsecret configuration frozen into every attempted run."""
    return {name: getattr(args, name) for name in (
        "provider", "model", "base_url", "api_key_env", "expected_returned_model",
        "allow_insecure_http", "text_only", "max_steps", "max_model_requests",
        "max_ui_actions", "policy_seconds", "attempt_seconds", "request_timeout",
        "observe_seconds", "execute_seconds", "request_margin_seconds")}


def step_reserve_seconds(config):
    """Worst-case duration of one agent step under the phase watchdog."""
    return (config["observe_seconds"] + config["request_timeout"]
            + config["request_margin_seconds"] + config["execute_seconds"])


def agent_time_budget(config):
    """Soft episode budget: the agent must stop one full step before the hard policy deadline.

    The agent checks its clock only between steps, so an equal budget would let the
    watchdog kill an ordinary slow episode before it could stop and be verified.
    """
    return config["policy_seconds"] - step_reserve_seconds(config)


def policy_for(config, variant):
    from .policy import create_policy
    return create_policy(config["provider"], config["model"], variant=variant,
                         timeout=config["request_timeout"], base_url=config["base_url"],
                         api_key_env=config["api_key_env"], images=not config["text_only"],
                         expected_returned_model=config["expected_returned_model"],
                         allow_insecure_http=config["allow_insecure_http"])


def require_provider_configuration(policy):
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
    revision = subprocess.run(["git", "-C", str(location), "rev-parse", "HEAD"],
                              capture_output=True, text=True, timeout=10)
    if revision.returncode or revision.stdout.strip() != expected_revision:
        raise ValueError("Installed AndroidWorld revision does not match the requested SHA.")
    dirty = subprocess.run(["git", "-C", str(location), "status", "--porcelain", "--untracked-files=no"],
                           capture_output=True, text=True, timeout=10)
    if dirty.returncode or dirty.stdout.strip():
        raise ValueError("Installed AndroidWorld has tracked changes; freeze a clean upstream checkout.")
    task_registry = registry.TaskRegistry()
    return resolve_tasks(task_registry.get_registry(task_registry.ANDROID_WORLD_FAMILY), names)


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
            cases[case_id] = task_types[row["task"]].generate_random_params()
        row["params"] = copy.deepcopy(cases[case_id])
        row["params_sha256"] = canonical_hash(row["params"])
    return prepared


def canonical_hash(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, ensure_ascii=False,
                                     allow_nan=False).encode()).hexdigest()


def freeze_document(args, rows):
    return {"format": "GUI_EXPERIMENT_V1", "state": "frozen_inputs_not_results",
            "created_utc": datetime.now(timezone.utc).isoformat(),
            "source_sha256": source_hash(), "androidworld_revision": args.androidworld_revision,
            "configuration": execution_config(args), "rows": rows}


def read_manifest(path, args, selected_rows):
    original = Path(path).read_bytes()
    sidecar = Path(str(path) + ".sha256")
    expected = args.manifest_sha256 or (sidecar.read_text(encoding="utf-8").strip() if sidecar.is_file() else None)
    if not expected or not re.fullmatch(r"[0-9a-f]{64}", expected) or hashlib.sha256(original).hexdigest() != expected:
        raise ValueError("Frozen manifest byte hash is missing or differs; use its original .sha256 or --manifest-sha256.")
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
        if any(row.get(field) is not None for field in ("success", "verifier_score", "verifier_success", "agent_claimed_complete")):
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
    def __init__(self, environment, monitor, *, observe_seconds, execute_seconds):
        self.environment, self.monitor = environment, monitor
        self.observe_seconds, self.execute_seconds = observe_seconds, execute_seconds

    def observe(self):
        return self.monitor.call("observe", self.observe_seconds, self.environment.observe)

    def execute(self, action):
        return self.monitor.call("execute_action", self.execute_seconds, self.environment.execute, action)

    def verify(self):
        self.monitor.call("policy_end", 1, lambda: None)
        return self.monitor.call("verify", 30, self.environment.verify)


class MonitoredPolicy:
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
    if (lock.get("state") != "active" or lock.get("owner_token") != request.get("lock_token")
            or lock.get("pid") != os.getppid() or lock.get("serial") != request.get("serial")):
        raise ValueError("Worker is not owned by the active emulator-lock parent.")
    inputs_path = Path(request["run_dir"]).parents[1] / "inputs.json"
    inputs = json.loads(inputs_path.read_text(encoding="utf-8"))
    if (canonical_hash(inputs) != request.get("inputs_sha256") or inputs.get("source_sha256") != source_hash()
            or inputs.get("configuration") != request.get("configuration")
            or inputs.get("androidworld_revision") != request.get("androidworld_revision")):
        raise ValueError("Worker inputs differ from the parent's frozen source/configuration.")
    fields = ("case_id", "task", "trial", "variant", "seed", "params", "params_sha256", "phase")
    if not any(all(row.get(field) == request["row"].get(field) for field in fields) for row in inputs.get("rows", [])):
        raise ValueError("Worker case is not part of the parent's frozen inputs.")


def run_worker(request_path):
    """One disposable task episode; parent owns the process watchdog and lock."""
    request = json.loads(Path(request_path).read_text(encoding="utf-8"))
    verify_worker_authority(request)
    run_dir = Path(request["run_dir"])
    row, config = request["row"], request["configuration"]
    monitor = PhaseMonitor(run_dir)
    env, task, recorder = None, None, None
    initialization_attempted = False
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
        env = monitor.call("connect_environment", 180, env_launcher.load_and_setup_env,
                           console_port=request["console_port"], emulator_setup=False, adb_path=request["adb"])
        random.seed(row["seed"])
        np.random.seed(row["seed"])
        task = task_types[row["task"]](copy.deepcopy(row["params"]))
        monitor.call("reset_environment", 30, env.reset, go_home=True)
        initialization_attempted = True
        monitor.call("initialize_task", 180, task.initialize_task, env)
        row["goal"] = str(task.goal)
        recorder = Recorder(request["adb"], request["serial"], run_dir, request["avd_directory"])
        atomic_json(run_dir / "recording_state.json", {"output_path": str(recorder.output_path),
                    "file_name": recorder.file_name, "avd_directory": str(recorder.avd_directory),
                    "started": False})
        monitor.call("recorder_start", 30, recorder.start)
        atomic_json(run_dir / "recording_state.json", {"output_path": str(recorder.output_path),
                    "file_name": recorder.file_name, "avd_directory": str(recorder.avd_directory),
                    "started": True})
        wrapped = MonitoredEnvironment(AndroidWorldEnvironment(env, task), monitor,
                                       observe_seconds=config["observe_seconds"],
                                       execute_seconds=config["execute_seconds"])
        # The client timeout fires first; the watchdog margin turns a slow provider into an agent error.
        monitored_policy = MonitoredPolicy(policy, monitor,
                                           config["request_timeout"] + config["request_margin_seconds"])
        row["agent_time_budget_seconds"] = agent_time_budget(config)
        agent = GuiAgent(wrapped, monitored_policy, run_dir, max_steps=config["max_steps"],
                         max_model_requests=config["max_model_requests"], max_ui_actions=config["max_ui_actions"],
                         max_episode_seconds=row["agent_time_budget_seconds"])
        row["status"] = "running"
        atomic_json(run_dir / "result.json", row)
        monitor.call("policy_start", config["policy_seconds"], lambda: None)
        result = evaluate_episode(agent, str(task.goal))
        row.update(result, status="evaluated" if result["verifier_score"] is not None else "error_unverified",
                   trace="trace.jsonl", failure_analysis="pending_manual_review")
        # Record terminal view even when the final action hit the step limit.
        try:
            terminal = wrapped.observe()
            (run_dir / "terminal.png").write_bytes(terminal.image_bytes)
        except Exception as exc:
            row["terminal_capture_error"] = type(exc).__name__
    except Exception as exc:
        # Provider raw bodies are retained by core; don't put arbitrary secret-bearing reprs here.
        row.update(status="error_unverified", error_type=type(exc).__name__)
    finally:
        if monitor.policy_started_monotonic is not None and monitor.policy_finished_monotonic is None:
            monitor.call("policy_end", 1, lambda: None)
        if recorder and recorder.start_attempted:
            try:
                row["recording"] = monitor.call("recorder_stop", 30, recorder.stop)
            except Exception as exc:
                row["recording"] = {"present": False, "error_type": type(exc).__name__, "visual_review": "incomplete"}
        else:
            row["recording"] = {"present": False, "visual_review": "unavailable"}
        row["recorder_stop_confirmed"] = not (recorder and recorder.start_attempted) or recorder.stop_acknowledged
        # Save score/video even if teardown subsequently hangs.
        atomic_json(run_dir / "result.json", row)
        if task is not None and getattr(task, "initialized", False):
            try:
                monitor.call("cleanup", 120, task.tear_down, env)
                row["cleanup_status"] = "complete"
            except Exception as exc:
                row.update(cleanup_status="failed", cleanup_error_type=type(exc).__name__)
        elif initialization_attempted:
            row["cleanup_status"] = "unknown_after_initialization_failure"
        else:
            row["cleanup_status"] = "not_needed"
        atomic_json(run_dir / "result.json", row)
        if env is not None:
            try:
                monitor.call("close_environment", 30, env.close)
            except Exception as exc:
                row["close_error_type"] = type(exc).__name__
        atomic_json(run_dir / "result.json", row)
    return 0 if row["cleanup_status"] in {"complete", "not_needed"} and row["recorder_stop_confirmed"] else 2


def recover_recording(adb, serial, run_dir, avd_directory):
    """Best-effort stop/copy after a killed worker; never label it complete."""
    state_path = run_dir / "recording_state.json"
    if not state_path.is_file():
        return {"present": False, "visual_review": "unavailable"}
    state = json.loads(state_path.read_text(encoding="utf-8"))
    recorder = Recorder(adb, serial, run_dir, avd_directory)
    recorder.output_path = Path(state["output_path"])
    recorder.file_name = state["file_name"]
    # Recorder start acknowledgement may itself have been interrupted; stop once to reconcile.
    recorder.start_attempted, recorder.started, recorder.start_time = True, True, time.monotonic()
    try:
        recovered = recorder.stop()
    except Exception as exc:
        recovered = {"present": False, "error_type": type(exc).__name__}
    recovered.update(visual_review="incomplete", full_episode_visually_verified=False,
                     recovered_after_interruption=True, run_seconds=None)
    return recovered


def worker_environment():
    """The worker imports this exact source tree, installed or not."""
    env = dict(os.environ)
    env["PYTHONPATH"] = os.pathsep.join(filter(None, [str(PACKAGE.parent), env.get("PYTHONPATH")]))
    return env


def write_collection(out, metadata, rows):
    metadata.update(collection_state(rows))
    atomic_json(out / "results.json", {"metadata": metadata, "rows": rows})
    write_csv(out / "results.csv", [{key: row.get(key) for key in (
        "attempt_id", "case_id", "variant", "task", "trial", "seed", "status",
        "verifier_score", "verifier_success", "agent_claimed_complete", "steps",
        "real_model_calls", "cleanup_status")} for row in rows])


def environment_metadata(adb, serial):
    """Readonly metadata for the verified disposable AVD; no personal device access."""
    commands = {"build_fingerprint": ["shell", "getprop", "ro.build.fingerprint"],
                "locale": ["shell", "getprop", "persist.sys.locale"],
                "timezone": ["shell", "getprop", "persist.sys.timezone"],
                "display_size": ["shell", "wm", "size"],
                "display_density": ["shell", "wm", "density"],
                "package_versions": ["shell", "pm", "list", "packages", "--show-versioncode"]}
    metadata = {}
    for key, command in commands.items():
        result = subprocess.run([adb, "-s", serial, *command], capture_output=True, text=True, timeout=10)
        if result.returncode:
            raise RuntimeError(f"Cannot record emulator {key}; no task initialized.")
        metadata[key] = result.stdout.strip()
    return metadata


def execute(args, rows):
    if not args.emulator_only or not args.allow_task_data_reset:
        raise RuntimeError("--execute requires --emulator-only and --allow-task-data-reset for the named disposable AVD.")
    if args.phase == "final" and not args.manifest:
        raise ValueError("Final execution requires --manifest with materialized frozen inputs.")
    config = execution_config(args)
    preflight = require_provider_configuration(policy_for(config, rows[0]["variant"]))
    # Resolve all inputs before opening a mutable emulator session.
    types = installed_tasks(list(dict.fromkeys(row["task"] for row in rows)), args.androidworld_revision)
    rows = read_manifest(args.manifest, args, rows) if args.manifest else materialize(rows, types)
    adb = find_adb(args.adb)
    serial = require_emulator(adb, args.console_port, args.avd_name)
    avd_directory = find_avd_directory(args.avd_name, args.avd_directory)
    platform = environment_metadata(adb, serial)
    support = subprocess.run([adb, "-s", serial, "emu", "help", "screenrecord"],
                             capture_output=True, text=True, timeout=10)
    if support.returncode or "start" not in support.stdout or "stop" not in support.stdout or "KO:" in support.stdout:
        raise RuntimeError("Emulator console recording is unavailable; no task was initialized.")
    out = (Path(args.output_dir) / uuid.uuid4().hex).resolve()
    out.mkdir(parents=True, exist_ok=False)
    frozen = freeze_document(args, rows)
    atomic_json(out / "inputs.json", frozen)
    metadata = {"mode": "ANDROIDWORLD_LIVE", "started_utc": datetime.now(timezone.utc).isoformat(),
                "configuration": config, "code_sha256": source_hash(),
                "androidworld_revision": args.androidworld_revision, "serial": serial,
                "avd_name": args.avd_name, "python": sys.version, "preflight": preflight,
                "environment": platform, "environment_sha256": canonical_hash(platform),
                "inputs_sha256": canonical_hash(frozen), "deliverables_complete": False,
                "delivery_review": "pending: full videos, scores, traces and failure analysis"}
    if args.manifest:
        metadata["source_manifest_path"] = str(Path(args.manifest).resolve())
        metadata["source_manifest_sha256"] = rows[0]["source_manifest_sha256"]
    write_collection(out, metadata, rows)
    lock = ExclusiveEmulatorLock(serial, args.lock_dir).acquire()
    try:
        for index, row in enumerate(rows):
            attempt_id = uuid.uuid4().hex
            run_dir = out / "attempts" / attempt_id
            run_dir.mkdir(parents=True, exist_ok=False)
            row.update(attempt_id=attempt_id, status="started", run_directory=str(run_dir.relative_to(out)))
            row["source_manifest_sha256"] = metadata.get("source_manifest_sha256")
            append_event(out / "attempts.jsonl", {"event": "started", "attempt_id": attempt_id,
                         "case_id": row["case_id"], "variant": row["variant"],
                         "utc": datetime.now(timezone.utc).isoformat()})
            request = {"attempt_id": attempt_id, "row": row, "configuration": config,
                       "run_dir": str(run_dir), "adb": adb, "serial": serial,
                       "avd_directory": str(avd_directory), "avd_name": args.avd_name,
                       "console_port": args.console_port, "androidworld_revision": args.androidworld_revision}
            request.update(lock_path=str(lock.path), lock_token=lock.token,
                           inputs_sha256=metadata["inputs_sha256"], emulator_only=True, allow_task_data_reset=True)
            atomic_json(run_dir / "request.json", request)
            write_collection(out, metadata, rows)
            watchdog = supervise([sys.executable, "-B", "-m", "gui_agent",
                                  "--worker-request", str(run_dir / "request.json")], run_dir,
                                 attempt_seconds=args.attempt_seconds, policy_seconds=args.policy_seconds,
                                 env=worker_environment())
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
            unsafe = (interrupted or row.get("cleanup_status") not in {"complete", "not_needed"}
                      or row.get("close_error_type") or row.get("recorder_stop_confirmed") is not True)
            atomic_json(result_path, row)
            append_event(out / "attempts.jsonl", {"event": "finished", "attempt_id": attempt_id,
                         "status": row["status"], "verifier_score": row.get("verifier_score"),
                         "utc": datetime.now(timezone.utc).isoformat()})
            write_collection(out, metadata, rows)
            if unsafe:
                lock.quarantine("Interrupted worker or unconfirmed teardown; inspect recorded attempt before reuse.")
                metadata["quarantined_lock"] = str(lock.path)
                break
            if not (row.get("recording") or {}).get("present"):
                metadata["stopped_reason"] = "recording_unavailable"
                break
    except BaseException as exc:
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


def build_parser():
    parser = argparse.ArgumentParser(description="Option B GUI agent: plan is offline; live execution is explicit.")
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--plan", action="store_true")
    mode.add_argument("--execute", action="store_true")
    mode.add_argument("--freeze", metavar="OUTPUT", help="Generate and save actual task params; no emulator/model calls.")
    mode.add_argument("--worker-request", help=argparse.SUPPRESS)
    parser.add_argument("--tasks", help="Comma-separated task IDs; defaults to accepted trio B.")
    parser.add_argument("--trials", help="Comma-separated trial IDs, e.g. 1 or 1,2,3.")
    parser.add_argument("--variants", help="baseline,evidence_state or either one.")
    parser.add_argument("--phase", choices=["development", "final"], default="development")
    parser.add_argument("--manifest", help="Frozen materialized input manifest required for final execution.")
    parser.add_argument("--manifest-sha256", help="Expected byte hash; defaults to original manifest .sha256 sidecar.")
    parser.add_argument("--provider", choices=["openai", "compatible", "ollama"], default="openai")
    parser.add_argument("--model", default="gpt-6.1-sol")
    parser.add_argument("--base-url")
    parser.add_argument("--api-key-env", help="Environment variable name, never the credential itself.")
    parser.add_argument("--expected-returned-model", help="Explicit returned identity for a provider alias/snapshot.")
    parser.add_argument("--allow-insecure-http", action="store_true", help="Explicitly allow keyed HTTP to a trusted local endpoint.")
    parser.add_argument("--text-only", action="store_true")
    parser.add_argument("--max-steps", type=int, default=80)
    parser.add_argument("--max-model-requests", type=int, default=80)
    parser.add_argument("--max-ui-actions", type=int, default=60)
    parser.add_argument("--policy-seconds", type=float, default=900)
    parser.add_argument("--attempt-seconds", type=float, default=1500)
    parser.add_argument("--request-timeout", type=float, default=60)
    parser.add_argument("--request-margin-seconds", type=float, default=15,
                        help="Watchdog slack after the client request timeout.")
    parser.add_argument("--observe-seconds", type=float, default=10, help="Screen observation deadline.")
    parser.add_argument("--execute-seconds", type=float, default=15, help="UI action deadline (typing included).")
    parser.add_argument("--emulator-only", action="store_true")
    parser.add_argument("--allow-task-data-reset", action="store_true")
    parser.add_argument("--avd-name")
    parser.add_argument("--avd-directory")
    parser.add_argument("--adb")
    parser.add_argument("--console-port", type=int, default=5554)
    parser.add_argument("--androidworld-revision")
    parser.add_argument("--output-dir", default="runs", help="Collections are written here (default: ./runs).")
    parser.add_argument("--plan-output", default=str(Path("runs") / "plan.json"))
    parser.add_argument("--lock-dir", help="Shared directory for exclusive AVD lock; default system temp/agentic-gui-locks.")
    return parser


def main(argv=None):
    parser = build_parser()
    args = parser.parse_args(argv)
    if args.worker_request:
        try:
            return run_worker(args.worker_request)
        except (ValueError, OSError, KeyError, TypeError):
            print("Worker rejected: missing or invalid parent authority/inputs.", file=sys.stderr)
            return 1
    try:
        import math
        for name in ("max_steps", "max_model_requests", "max_ui_actions"):
            if not 1 <= getattr(args, name) <= 200:
                raise ValueError(f"{name} must be 1..200.")
        for name in ("policy_seconds", "attempt_seconds", "request_timeout", "request_margin_seconds",
                     "observe_seconds", "execute_seconds"):
            if not math.isfinite(getattr(args, name)) or not 0 < getattr(args, name) <= 3600:
                raise ValueError(f"{name} must be finite, positive and at most 3600.")
        if args.attempt_seconds <= args.policy_seconds:
            raise ValueError("Attempt deadline must leave time for setup and teardown beyond the policy loop.")
        if agent_time_budget(execution_config(args)) <= 0:
            raise ValueError("policy_seconds must exceed one worst-case step (observe + request timeout "
                             f"+ margin + execute = {step_reserve_seconds(execution_config(args)):g} s).")
        # This constructs schema/config only. It never requires a credential or calls a provider.
        policy_for(execution_config(args), "baseline")
        rows = make_plan(args.model, tasks=args.tasks, trials=args.trials, variants=args.variants,
                         phase=args.phase, provider=args.provider)
        if args.freeze:
            target = Path(args.freeze)
            if target.exists() or Path(str(target) + ".sha256").exists():
                raise ValueError("Refusing to overwrite an existing frozen manifest.")
            types = installed_tasks(list(dict.fromkeys(row["task"] for row in rows)), args.androidworld_revision)
            atomic_json(target, freeze_document(args, materialize(rows, types)))
            digest = hashlib.sha256(target.read_bytes()).hexdigest()
            Path(str(target) + ".sha256").write_text(digest + "\n", encoding="utf-8")
            print("Frozen task inputs written; zero emulator/model calls:", target)
            print("Original manifest SHA-256:", digest)
            return 0
        if not args.execute:
            if args.manifest:
                rows = read_manifest(args.manifest, args, rows)
            path = atomic_json(args.plan_output, {"mode": "PLAN_NOT_EXECUTED", "configuration": execution_config(args), "rows": rows})
            print(f"{len(rows)} pending rows; 0 model/emulator calls. {path}")
            return 0
        result = execute(args, rows)
        return 0 if result["metadata"]["benchmark_evaluated"] and result["metadata"]["recordings_collected"] else 1
    except (RuntimeError, ValueError, OSError, json.JSONDecodeError) as exc:
        print("Execution not completed:", str(exc), file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
