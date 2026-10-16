"""Host-side Android device helpers: adb, AVD identity, console recording and the Markor settings reset.

Called by runner.py (parent and worker) and doctor.py. Callers get the device serial from
require_emulator, which accepts only the emulator that runs the named disposable AVD.
"""

import json
import os
import re
import shutil
import subprocess
import time
import uuid
from pathlib import Path
from types import SimpleNamespace


def find_adb(explicit=None):
    """Path of adb: --adb first, then PATH, then the usual Android SDK folders (Windows, Linux, macOS).

    Never installs anything; the error points to docs/setup.md.
    """
    candidates = [
        explicit,
        shutil.which("adb"),
        str(Path.home() / "AppData/Local/Android/Sdk/platform-tools/adb.exe"),
        str(Path.home() / "Android/Sdk/platform-tools/adb"),
        str(Path.home() / "Library/Android/sdk/platform-tools/adb"),
    ]
    for path in candidates:
        if path and Path(path).is_file():
            return str(Path(path).resolve())
    raise RuntimeError("adb not found; see docs/setup.md (it is never installed automatically).")


def require_emulator(adb, console_port, expected_avd):
    """Return the adb serial `emulator-<port>` after proving that it runs the named disposable AVD.

    A run resets the task apps' data, so it must never reach the wrong emulator. The serial only says that
    some emulator listens on that port; the AVD name, asked from the emulator itself (`emu avd name`),
    says which one it is and must equal --avd-name exactly. Only the even console ports 5554..5682 are
    accepted, so a physical device's serial can never be built. Raises ValueError for a bad name or
    port, RuntimeError when the emulator is missing or runs another AVD.
    """
    if not expected_avd or not re.fullmatch(r"[A-Za-z0-9_-]{1,80}", expected_avd):
        raise ValueError("Pass --avd-name with the exact name of the disposable AVD you created.")
    if console_port < 5554 or console_port > 5682 or console_port % 2:
        raise ValueError("Invalid emulator console port.")
    serial = f"emulator-{console_port}"
    check = subprocess.run([adb, "-s", serial, "get-state"], capture_output=True, text=True, timeout=10)
    if check.returncode or check.stdout.strip() != "device":
        raise RuntimeError(f"Emulator {serial} is not available.")
    identity = subprocess.run(
        [adb, "-s", serial, "emu", "avd", "name"], capture_output=True, text=True, timeout=10
    )
    lines = [line.strip() for line in identity.stdout.splitlines() if line.strip() and line.strip() != "OK"]
    if identity.returncode or lines != [expected_avd]:
        raise RuntimeError("The connected AVD name does not match --avd-name; its apps were not touched.")
    return serial


MARKOR = "net.gsantner.markor"
MARKOR_SETTINGS = f"/data/data/{MARKOR}/shared_prefs/app.xml"  # where Markor keeps the dialog state
MARKOR_LAST_EXTENSION = "pref_key__new_file_dialog_lastused_extension"
ROOT_FIX = (
    "Markor's settings reset needs root: use a google_apis (not google_play) system image; see docs/setup.md."
)
# Seconds per `adb shell` call of the settings reset; runner.PHASE_SECONDS sizes its deadline from it.
ADB_SHELL_TIMEOUT = 15
# The emulator console's screenrecord stops after 180 s by default; an episode can run up to the
# attempt budget, so the limit is set explicitly (the maximum, 4 h).
MAX_RECORDING_SECONDS = 14400


def reset_app_settings(adb, serial, task):
    """Remove app settings that carry one episode's input into the next; return what was removed.

    AndroidWorld resets Markor's files before a task, not its settings, and Markor's new-file
    dialog pre-fills the extension used last. In v1.0.0 a dotless extension typed in one episode
    ("txt", then "md") was pre-filled in the next, and the five composite episodes that started from
    such a leftover all ended PARTIAL (docs/failure-analysis.md). Only that key is removed; Markor is
    stopped first so it rereads it.
    The file is rewritten in place: a replacement file would carry root's SELinux label,
    which Markor cannot open.

    Returns None for tasks other than Markor's. Fails closed: if the reset cannot be done and verified,
    it raises RuntimeError before the task is initialized.
    """
    if not task.startswith("Markor"):
        return None

    def shell(*command, input=None):
        # Bytes in and out: text mode would translate newlines (CRLF on Windows) in the file we write.
        done = subprocess.run(
            [adb, "-s", serial, "shell", *command],
            input=None if input is None else input.encode("utf-8"),
            capture_output=True,
            timeout=ADB_SHELL_TIMEOUT,
        )
        return SimpleNamespace(
            returncode=done.returncode,
            stdout=done.stdout.decode("utf-8", "replace"),
            stderr=done.stderr.decode("utf-8", "replace"),
        )

    if shell("am", "force-stop", MARKOR).returncode:
        raise RuntimeError("Cannot stop Markor before resetting its settings; no task was initialized.")
    settings = shell("su", "0", "cat", MARKOR_SETTINGS)
    if settings.returncode:
        if "No such file" in settings.stdout + settings.stderr:
            return {"app": MARKOR, "setting": MARKOR_LAST_EXTENSION, "previous_value": None, "reset": False}
        raise RuntimeError(f"Cannot read Markor's settings. {ROOT_FIX} No task was initialized.")
    found = re.search(
        rf'^[ \t]*<string name="{MARKOR_LAST_EXTENSION}">([^<]*)</string>[ \t]*\n?', settings.stdout, re.M
    )
    if not found and MARKOR_LAST_EXTENSION in settings.stdout:
        # A form the pattern does not parse (self-closing, one-line map): do not report "nothing to reset".
        raise RuntimeError(
            "Markor's remembered extension is in a form this tool cannot edit; no task was initialized."
        )
    if not found:
        return {"app": MARKOR, "setting": MARKOR_LAST_EXTENSION, "previous_value": None, "reset": False}
    kept = settings.stdout[: found.start()] + settings.stdout[found.end() :]

    def restore():
        # tee truncates the file before it writes, so a failed write can leave every Markor setting
        # lost: put the original back once. Best effort: a failure here must not hide the first error,
        # and the runner quarantines the emulator after any failure from this point anyway.
        try:
            shell("su", "0", "tee", MARKOR_SETTINGS, input=settings.stdout)
        except (subprocess.TimeoutExpired, OSError):
            pass

    try:
        written = shell("su", "0", "tee", MARKOR_SETTINGS, input=kept)
        after = shell("su", "0", "cat", MARKOR_SETTINGS)
    except (subprocess.TimeoutExpired, OSError):
        restore()  # a hung or vanished adb raises instead of returning an exit code
        raise
    if written.returncode or after.returncode or after.stdout != kept:
        restore()
        raise RuntimeError("Markor's remembered extension could not be reset; no task was initialized.")
    return {"app": MARKOR, "setting": MARKOR_LAST_EXTENSION, "previous_value": found.group(1), "reset": True}


def find_avd_directory(avd_name, explicit=None):
    """Read the AVD path the SDK declares; never changes configuration or snapshots."""
    avd_root = Path(os.environ.get("ANDROID_AVD_HOME", str(Path.home() / ".android/avd")))
    candidate = Path(explicit) if explicit else avd_root / (avd_name + ".avd")
    descriptor = avd_root / (avd_name + ".ini")
    if not explicit and descriptor.is_file():
        for line in descriptor.read_text(encoding="utf-8").splitlines():
            if line.startswith("path="):
                candidate = Path(line.partition("=")[2])
                break
    candidate = candidate.expanduser().resolve()
    if not candidate.is_dir() or not (candidate / "config.ini").is_file():
        raise RuntimeError("Cannot find the AVD directory to collect the video; pass --avd-directory.")
    return candidate


class Recorder:
    """Emulator-console WebM recording with an explicit time limit (up to 4 h).

    Needs an emulator whose console supports `emu screenrecord`. A video written into the
    run is renamed to recording.webm; one in the AVD's console_out (older emulators) is
    copied and left in place. Playback is reviewed by hand. Any serial that is not an
    emulator is refused.

    `start_attempted` is set before the start command goes out: an unacknowledged start may still be
    recording, so the worker (and recover_recording after a kill) must stop it anyway.
    """

    def __init__(self, adb, serial, run_dir, avd_directory=None):
        if not re.fullmatch(r"emulator-\d+", serial):
            raise ValueError("Physical devices are not allowed.")
        self.adb, self.serial, self.run_dir = adb, serial, Path(run_dir)
        self.file_name = "agentic_tum_" + uuid.uuid4().hex + ".webm"
        self.output_path = (self.run_dir / self.file_name).resolve()
        self.avd_directory = Path(avd_directory) if avd_directory else None
        self.started, self.start_time = False, None
        self.start_attempted, self.stop_acknowledged = False, False

    def command(self, operation):
        """Send `emu screenrecord start|stop` to the console; return (ok, completed process).

        ok means exit code 0, an `OK` line and no `KO:` line. `start` also passes the time limit, because
        the console stops recording after 180 s otherwise. The raw output goes to recording_command.log.
        """
        options = ["--time-limit", str(MAX_RECORDING_SECONDS)] if operation == "start" else []
        result = subprocess.run(
            [self.adb, "-s", self.serial, "emu", "screenrecord", operation, *options, str(self.output_path)],
            capture_output=True,
            text=True,
            timeout=15,
        )
        with (self.run_dir / "recording_command.log").open("a", encoding="utf-8") as handle:
            handle.write(operation + "\n" + result.stdout + result.stderr + "\n")
        ok = result.returncode == 0 and "OK" in result.stdout.splitlines() and "KO:" not in result.stdout
        return ok, result

    def start(self):
        """Start recording; raise RuntimeError unless the console acknowledges it.

        Refuses without the AVD directory: an older emulator writes the video into the AVD's
        console_out, and stop() could not collect it.
        """
        if self.avd_directory is None:
            raise RuntimeError("AVD path missing; refusing to start a recording that could not be collected.")
        self.start_attempted = True
        self.start_time = time.monotonic()
        ok, result = self.command("start")
        if not ok:
            raise RuntimeError("The emulator did not start recording: " + result.stdout + result.stderr)
        self.started = True

    def stop(self):
        """Stop the recording and collect the video as recording.webm in the run directory.

        Returns the record stored as the row's "recording". `present` is true only when the console
        acknowledged the stop and a non-empty file arrived. `stop_acknowledged` is kept apart: an
        unconfirmed stop makes the attempt unsafe (see run_worker). `visual_review` stays "pending"
        until a person has watched the video.
        """
        if not self.start_attempted:
            return {"present": False, "start_attempted": False, "stop_acknowledged": None}
        elapsed = time.monotonic() - self.start_time
        ok, result = self.command("stop")
        self.stop_acknowledged = ok
        # Recent emulators write absolute targets directly; older ones may use console_out.
        source = (
            self.output_path
            if self.output_path.is_file()
            else self.avd_directory / "console_out" / self.file_name
        )
        local = self.run_dir / "recording.webm"
        if ok and source.is_file():
            if source == self.output_path:
                source.replace(local)  # written into this run: rename, never keep two copies
            else:
                shutil.copyfile(source, local)  # console_out belongs to the emulator: leave it
        present = ok and local.is_file() and local.stat().st_size > 0
        return {
            "present": present,
            "file": local.name if present else None,
            "emulator_output": str(source),
            "run_seconds": elapsed,
            "backend": "emulator_console_webm",
            "start_attempted": self.start_attempted,
            "start_acknowledged": self.started,
            "stop_acknowledged": ok,
            "full_episode_visually_verified": None,
            "visual_review": "pending",
            "error": (result.stdout + result.stderr).strip() if not present else None,
        }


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
    recovered.update(
        visual_review="incomplete",
        full_episode_visually_verified=False,
        recovered_after_interruption=True,
        run_seconds=None,
    )
    return recovered


def environment_metadata(adb, serial):
    """Readonly metadata for the verified disposable AVD; no personal device access.

    The three animation scales are recorded because they change the agent's results: with animations on,
    a screen often finishes changing after it was read, and the stale-target check refuses the next tap
    (docs/mac-replication.md). The published Linux host keeps the defaults; the Mac runs set them to 0.
    A value of "null" means the setting was never changed, so the default of 1.0 applies.
    """
    commands = {
        "build_fingerprint": ["shell", "getprop", "ro.build.fingerprint"],
        "locale": ["shell", "getprop", "persist.sys.locale"],
        "timezone": ["shell", "getprop", "persist.sys.timezone"],
        "display_size": ["shell", "wm", "size"],
        "display_density": ["shell", "wm", "density"],
        "package_versions": ["shell", "pm", "list", "packages", "--show-versioncode"],
        "window_animation_scale": ["shell", "settings", "get", "global", "window_animation_scale"],
        "transition_animation_scale": ["shell", "settings", "get", "global", "transition_animation_scale"],
        "animator_duration_scale": ["shell", "settings", "get", "global", "animator_duration_scale"],
    }
    metadata = {}
    for key, command in commands.items():
        result = subprocess.run([adb, "-s", serial, *command], capture_output=True, text=True, timeout=10)
        if result.returncode:
            raise RuntimeError(f"Cannot record emulator {key}; no task initialized.")
        metadata[key] = result.stdout.strip()
    return metadata


# Data files a task needs on the device, beyond its app. AndroidWorld's OsmAndApp.setup copies the offline
# map (apps.OsmAndApp.DEVICE_MAPS_PATH + MAP_NAMES); without it no Liechtenstein place can be found.
TASK_DEVICE_FILES = {
    "OsmAndTrack": ("/storage/emulated/0/Android/data/net.osmand/files/Liechtenstein_europe.obf",),
}


def require_task_files(adb, serial, tasks):
    """Fail unless the device holds every data file the planned tasks need (TASK_DEVICE_FILES).

    On 16 Oct 2026 OsmAnd's map was gone after emulator crashes although setup had reported success, and
    Baseline searched for 88 steps before giving up: that episode measured the device, not the agent.
    Runs before any task data is touched.
    """
    for task in dict.fromkeys(tasks):
        for path in TASK_DEVICE_FILES.get(task, ()):
            listing = subprocess.run(
                [adb, "-s", serial, "shell", "su", "0", "ls", path],
                capture_output=True,
                text=True,
                timeout=10,
            )
            if listing.returncode or path not in listing.stdout:
                raise RuntimeError(
                    f"{task} needs {path} on the device; run scripts/setup_task_apps.py --exploration-apps. "
                    "No task was initialized."
                )


def require_console_recording(adb, serial):
    """Fail unless the emulator console offers `screenrecord start` and `stop`.

    A result needs a recorded episode, so this runs before any task data is touched.
    """
    support = subprocess.run(
        [adb, "-s", serial, "emu", "help", "screenrecord"], capture_output=True, text=True, timeout=10
    )
    if (
        support.returncode
        or "start" not in support.stdout
        or "stop" not in support.stdout
        or "KO:" in support.stdout
    ):
        raise RuntimeError("Emulator console recording is unavailable; no task was initialized.")
