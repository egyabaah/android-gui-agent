"""Host-side Android device helpers: adb, AVD identity and console screen recording."""
import os
from pathlib import Path
import re
import shutil
import subprocess
import time
import uuid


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


def require_console_recording(adb, serial):
    support = subprocess.run([adb, "-s", serial, "emu", "help", "screenrecord"],
                             capture_output=True, text=True, timeout=10)
    if support.returncode or "start" not in support.stdout or "stop" not in support.stdout or "KO:" in support.stdout:
        raise RuntimeError("Emulator console recording is unavailable; no task was initialized.")
