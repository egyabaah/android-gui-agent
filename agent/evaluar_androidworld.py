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

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from project_io import guardar_csv, guardar_json, ollama_preflight
from core import GuiAgent, evaluate_episode
from demo_env import TASKS

ROOT = Path(__file__).resolve().parent


def make_plan(model="qwen3-vl:4b"):
    return [{"variant": variant, "task": task, "trial": trial, "seed": 100+trial,
             "requested_model": model, "status": "pending", "params": None,
             "verifier_score": None, "success": None, "failure_class": None,
             "recording": None, "steps": None, "real_model_calls": None}
            for variant in ["base", "memoria_calculo"] for task in TASKS for trial in range(1, 4)]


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
    """Grabación nativa de consola a WebM; evita el límite de 180 s de adb shell screenrecord.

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
        ok, result = self.command("start")
        if not ok:
            raise RuntimeError("El emulador no inició la grabación: " + result.stdout + result.stderr)
        self.started = True
        self.start_time = time.monotonic()

    def stop(self):
        if not self.started:
            return {"present": False, "error": "Recording did not start."}
        elapsed = time.monotonic()-self.start_time
        ok, result = self.command("stop")
        # Recent emulators write absolute targets directly; older ones may use console_out.
        source = self.output_path if self.output_path.is_file() else self.avd_directory / "console_out" / self.file_name
        local = self.run_dir / "recording.webm"
        if ok and source.is_file():
            shutil.copyfile(source, local)
        present = ok and local.is_file() and local.stat().st_size > 0
        return {"present": present, "file": local.name if present else None,
                "source_preserved": str(source), "run_seconds": elapsed,
                "backend": "emulator_console_webm", "stop_acknowledged": ok,
                "full_episode_visually_verified": None, "visual_review": "pending",
                "error": (result.stdout + result.stderr).strip() if not present else None}


def source_hash():
    h = hashlib.sha256()
    for path in sorted([*ROOT.glob("*.py"), ROOT.parent / "project_io.py"]):
        h.update(path.relative_to(ROOT.parent).as_posix().encode())
        h.update(path.read_bytes())
    return h.hexdigest()


def collection_state(rows):
    return {"benchmark_evaluated": bool(rows) and all(r["status"] == "evaluated" for r in rows),
            "recordings_collected": bool(rows) and all((r.get("recording") or {}).get("present") for r in rows),
            "deliverables_complete": False}


def execute(args, rows):
    if not args.emulator_only or not args.allow_task_data_reset:
        raise RuntimeError("--execute requiere --emulator-only y --allow-task-data-reset: las tareas borran/restauran datos de apps del AVD elegido.")
    adb = find_adb(args.adb)
    serial = require_emulator(adb, args.console_port, args.avd_name)
    avd_directory = find_avd_directory(args.avd_name, args.avd_directory)
    preflight = ollama_preflight(args.model)
    # Solo lectura: si la versión no ofrece la grabación, abortar antes de resetear apps.
    support = subprocess.run([adb, "-s", serial, "emu", "help", "screenrecord"],
                             capture_output=True, text=True, timeout=10)
    if support.returncode or "start" not in support.stdout or "stop" not in support.stdout or "KO:" in support.stdout:
        raise RuntimeError("La consola del emulador no anuncia screenrecord start/stop. Actualiza el entorno de pruebas o graba externamente; no se ejecutaron tareas.")
    try:
        import numpy as np
        from android_world import registry
        from android_world.env import env_launcher
    except ImportError as exc:
        raise RuntimeError("Faltan dependencias de AndroidWorld en ESTE intérprete: " + str(exc)) from exc
    from androidworld_adapter import AndroidWorldEnvironment
    from ollama_policy import OllamaPolicy
    out = ROOT / "resultados_androidworld" / uuid.uuid4().hex[:12]
    out.mkdir(parents=True, exist_ok=True)
    env = None
    metadata = {"mode": "ANDROIDWORLD_LIVE", "started_utc": datetime.now(timezone.utc).isoformat(),
                "model": args.model, "code_sha256": source_hash(), "androidworld_revision": args.androidworld_revision,
                "serial": serial, "python": sys.version, "text_only": args.text_only,
                "max_steps": args.max_steps, "avd_name": args.avd_name, "preflight": preflight,
                "benchmark_evaluated": False, "recordings_collected": False, "deliverables_complete": False,
                "delivery_review": "pending: inspect every video and classify every failed trajectory"}
    try:
        env = env_launcher.load_and_setup_env(console_port=args.console_port, emulator_setup=False, adb_path=adb)
        task_registry = registry.TaskRegistry()
        selected = task_registry.get_registry(task_registry.ANDROID_WORLD_FAMILY)
        missing = set(TASKS)-set(selected)
        if missing:
            raise RuntimeError("La versión instalada no incluye tareas: " + str(sorted(missing)))
        for task_name in TASKS:
            task_type = selected[task_name]
            for trial in range(1, 4):
                random.seed(100+trial)
                np.random.seed(100+trial)
                params = task_type.generate_random_params()
                # Mismos parámetros entre variantes. Alternar orden reduce deriva temporal.
                order = ["base", "memoria_calculo"] if trial % 2 else ["memoria_calculo", "base"]
                for variant in order:
                    row = next(r for r in rows if (r["task"], r["trial"], r["variant"]) == (task_name, trial, variant))
                    row.update(params=copy.deepcopy(params), status="initializing", mode="ANDROIDWORLD_LIVE")
                    run_dir = out / variant / task_name / f"run_{trial}"
                    run_dir.mkdir(parents=True, exist_ok=True)
                    task, recorder = task_type(copy.deepcopy(params)), None
                    try:
                        random.seed(100+trial)
                        np.random.seed(100+trial)
                        env.reset(go_home=True)
                        task.initialize_task(env)
                        wrapped = AndroidWorldEnvironment(env, task)
                        initial = wrapped.observe()
                        row["initial_screenshot_sha256"] = hashlib.sha256(initial.image_bytes).hexdigest()
                        recorder = Recorder(adb, serial, run_dir, avd_directory)
                        recorder.start()
                        agent = GuiAgent(wrapped, OllamaPolicy(args.model, seed=100+trial, images=not args.text_only,
                                                            task_name=task_name),
                                         run_dir, memory_math=variant == "memoria_calculo", max_steps=args.max_steps)
                        result = evaluate_episode(agent, str(task.goal))
                        row.update(result, status="evaluated", goal=str(task.goal), trace=str(run_dir.relative_to(out)/"trace.jsonl"))
                        # La causa requiere leer la trayectoria; no la adivinamos por un FAIL.
                        row["failure_analysis"] = "pending_manual_classification" if not result["success"] else None
                    except Exception as exc:
                        row.update(status="error_unverified", error_type=type(exc).__name__, error=str(exc))
                    finally:
                        if recorder:
                            try:
                                row["recording"] = recorder.stop()
                            except Exception as exc:
                                row["recording"] = {"present": False, "error": str(exc)}
                        guardar_json(run_dir / "result.json", row)
                        guardar_json(out / "results.json", {"metadata": metadata, "rows": rows})
                        guardar_csv(out / "results.csv", [{"variant": r["variant"], "task": r["task"], "trial": r["trial"],
                                                           "seed": r["seed"], "status": r["status"], "success": r["success"],
                                                           "verifier_score": r["verifier_score"], "steps": r["steps"]} for r in rows])
                        if task.initialized:
                            try:
                                task.tear_down(env)
                            except Exception as exc:
                                row["cleanup_error"] = str(exc)
                                guardar_json(run_dir / "result.json", row)
                                raise RuntimeError("Falló la limpieza de la tarea; no se prepara otro episodio.") from exc
        metadata.update(collection_state(rows))
    finally:
        guardar_json(out / "results.json", {"metadata": metadata, "rows": rows})
        if env:
            env.close()
    print("Resultados reales:", out)
    print("Verificadores ejecutados en todos los intentos:", metadata["benchmark_evaluated"])
    print("Todos los vídeos recogidos:", metadata["recordings_collected"])
    print("ENTREGA PENDIENTE: revisar vídeos completos y clasificar fallos; deliverables_complete=false.")
    return {"metadata": metadata, "rows": rows}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--plan", action="store_true")
    parser.add_argument("--execute", action="store_true")
    parser.add_argument("--emulator-only", action="store_true")
    parser.add_argument("--allow-task-data-reset", action="store_true", help="Aceptas restaurar/borrar datos de las apps del AVD de pruebas elegido.")
    parser.add_argument("--avd-name", help="Nombre exacto del AVD descartable, comprobado mediante adb emu avd name.")
    parser.add_argument("--avd-directory", help="Ruta al directorio .avd si no está en el lugar anunciado por el SDK.")
    parser.add_argument("--adb")
    parser.add_argument("--console-port", type=int, default=5554)
    parser.add_argument("--model", default=os.environ.get("OLLAMA_MODEL", "qwen3-vl:4b"))
    parser.add_argument("--max-steps", type=int, default=50)
    parser.add_argument("--text-only", action="store_true")
    parser.add_argument("--androidworld-revision", help="SHA real del checkout AndroidWorld que has instalado.")
    args = parser.parse_args()
    if not 1 <= args.max_steps <= 150:
        parser.error("--max-steps debe estar entre 1 y 150.")
    plan = make_plan(args.model)
    if not args.execute:
        path = guardar_json(ROOT / "plan_evaluacion.json", {"mode": "PLAN_NOT_EXECUTED", "rows": plan})
        print("18 intentos planificados, resultados null, 0 llamadas a modelos/emulador.")
        print(path)
    else:
        try:
            executed = execute(args, plan)
        except (RuntimeError, ValueError) as exc:
            print("No se completó la evaluación:", exc, file=sys.stderr)
            raise SystemExit(1)
        metadata = executed["metadata"]
        raise SystemExit(0 if metadata["benchmark_evaluated"] and metadata["recordings_collected"] else 1)
