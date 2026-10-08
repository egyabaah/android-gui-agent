"""Crash-safe files, the emulator lock and the worker watchdog; no emulator or model calls are made here.

runner.py uses all of it: the parent takes the lock and calls supervise(), and the worker reports its
phases through PhaseMonitor. atomic_json is shared with agent.py, cli.py, doctor.py and report.py.
"""

import csv
import hashlib
import json
import os
import signal
import subprocess
import tempfile
import time
import uuid
from pathlib import Path

# Windows refuses os.replace while another process has the target open, and a reader can hit
# the moment of the replace. Both last milliseconds; Linux never sees them (issue #14).
REPLACE_RETRY_SECONDS = 1.0
PHASE_READ_GRACE_SECONDS = 1.0


def _replace(source, target):
    """os.replace, retried briefly while another process holds the target open."""
    deadline = time.monotonic() + REPLACE_RETRY_SECONDS
    while True:
        try:
            os.replace(source, target)
            return
        except PermissionError:
            if time.monotonic() >= deadline:
                raise
            time.sleep(0.02)


def atomic_json(path, data):
    """Replace one JSON file after syncing a unique temporary file beside it."""
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = None
    try:
        with tempfile.NamedTemporaryFile(
            mode="w", encoding="utf-8", dir=path.parent, prefix=path.name + ".", suffix=".tmp", delete=False
        ) as handle:
            temporary = Path(handle.name)
            json.dump(data, handle, ensure_ascii=False, sort_keys=True)
            handle.write("\n")
            handle.flush()
            os.fsync(handle.fileno())
        _replace(temporary, path)
    finally:
        if temporary is not None and temporary.exists():
            temporary.unlink()
    return path


def write_csv(path, rows):
    """Write a flat summary table; the JSON files remain the record of truth."""
    if not rows:
        return
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)


def append_event(path, event):
    """Append one durable JSONL event. Caller owns any event-data redaction."""
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a", encoding="utf-8") as handle:
        handle.write(json.dumps(event, ensure_ascii=False, sort_keys=True) + "\n")
        handle.flush()
        os.fsync(handle.fileno())
    return path


class ExclusiveEmulatorLock:
    """Cross-checkout O_EXCL lock; stale or quarantined locks need manual review."""

    def __init__(self, serial, lock_dir=None):
        if not isinstance(serial, str) or not serial.strip():
            raise ValueError("An emulator serial is required.")
        self.serial = serial
        self.lock_dir = Path(lock_dir) if lock_dir else Path(tempfile.gettempdir()) / "agentic-gui-locks"
        self.path = self.lock_dir / (hashlib.sha256(serial.encode("utf-8")).hexdigest() + ".lock")
        self.token = None
        self.quarantined = False

    def acquire(self):
        """Create the lock file, or raise FileExistsError that names the holder and how to clear it.

        O_EXCL makes the creation atomic, so only one process wins, even from another checkout. The file
        holds this pid and a random owner token. A lock left by a crashed run is never taken over
        automatically: a person reviews the last attempt first.
        """
        if self.token is not None:
            raise RuntimeError("This lock object already owns an emulator lock.")
        self.lock_dir.mkdir(parents=True, exist_ok=True)
        token = uuid.uuid4().hex
        record = {
            "serial": self.serial,
            "pid": os.getpid(),
            "owner_token": token,
            "state": "active",
            "created_at_unix": time.time(),
        }
        flags = os.O_CREAT | os.O_EXCL | os.O_WRONLY
        try:
            fd = os.open(self.path, flags, 0o600)
        except FileExistsError:
            raise FileExistsError(self._held_message()) from None
        try:
            with os.fdopen(fd, "w", encoding="utf-8") as handle:
                json.dump(record, handle, ensure_ascii=False)
                handle.write("\n")
                handle.flush()
                os.fsync(handle.fileno())
        except BaseException:
            self.path.unlink(missing_ok=True)
            raise
        self.token = token
        self.quarantined = False
        return self

    def _held_message(self):
        """Who holds the lock, read from the lock file, and how a human clears it."""
        try:
            held = json.loads(self.path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            held = {}
        return (
            f"The emulator {self.serial} is locked (state {held.get('state', 'unknown')}, "
            f"pid {held.get('pid', 'unknown')}, reason {held.get('reason', 'none')}). "
            "If no other run is active, review the last attempt (quarantined means its teardown was "
            f"not confirmed), then delete {self.path}"
        )

    def _owned_record(self):
        """The lock file's record, after checking that it still carries our owner token.

        Raises RuntimeError when the file is unreadable or carries another token (say, a person deleted
        it and another run took the lock), so quarantine() and release() never change a lock they
        do not own.
        """
        if self.token is None:
            raise RuntimeError("This lock object does not own a lock.")
        try:
            record = json.loads(self.path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            raise RuntimeError("Emulator lock cannot be verified; manual review is required.") from None
        if record.get("owner_token") != self.token:
            raise RuntimeError("Emulator lock ownership changed; manual review is required.")
        return record

    def quarantine(self, reason):
        """Mark the lock file "quarantined" with the reason, and keep it.

        Later runs on this emulator are refused until a person has reviewed the last attempt and
        deleted the file. Used when the device state after an attempt is unknown.
        """
        record = self._owned_record()
        record.update(state="quarantined", reason=str(reason), quarantined_at_unix=time.time())
        atomic_json(self.path, record)
        self.quarantined = True
        return self.path

    def release(self):
        """Delete the lock file after a clean run; refuse (RuntimeError) if it is quarantined or not ours."""
        record = self._owned_record()
        if record.get("state") == "quarantined" or self.quarantined:
            raise RuntimeError("Quarantined emulator lock requires manual review.")
        self.path.unlink()
        self.token = None

    def __enter__(self):
        return self.acquire()

    def __exit__(self, exc_type, exc, traceback):
        if exc_type is None:
            if not self.quarantined:
                self.release()
        elif self.token is not None and not self.quarantined:
            self.quarantine(exc_type.__name__)
        return False


class PhaseMonitor:
    """The worker reports each phase, with its deadline, before entering code the parent supervises.

    The report is current_phase.json in the run directory; supervise() in the parent polls it.
    """

    def __init__(self, run_dir):
        self.path = Path(run_dir) / "current_phase.json"
        self.policy_started_monotonic = None
        self.policy_finished_monotonic = None

    def call(self, phase, timeout_seconds, function, *args, **kwargs):
        """Run `function` as `phase`; the parent stops the worker if it takes longer than timeout_seconds.

        "policy_start" and "policy_end" are markers that open and close the policy window
        (--policy-seconds). The first of each is kept, and policy_end needs a prior policy_start.
        Exceptions from `function` propagate unchanged.
        """
        if not isinstance(phase, str) or not phase:
            raise ValueError("A phase name is required.")
        if (
            isinstance(timeout_seconds, bool)
            or not isinstance(timeout_seconds, (int, float))
            or timeout_seconds <= 0
        ):
            raise ValueError("Phase timeout must be positive.")
        started = time.monotonic()
        if phase == "policy_start" and self.policy_started_monotonic is None:
            self.policy_started_monotonic = started
        if phase == "policy_end":
            if self.policy_started_monotonic is None:
                raise ValueError("Policy end requires a prior policy start.")
            if self.policy_finished_monotonic is None:
                self.policy_finished_monotonic = started
        atomic_json(
            self.path,
            {
                "phase": phase,
                "state": "active",
                "started_monotonic": started,
                "timeout_seconds": timeout_seconds,
                "deadline_monotonic": started + timeout_seconds,
                "policy_started_monotonic": self.policy_started_monotonic,
                "policy_finished_monotonic": self.policy_finished_monotonic,
            },
        )
        error_type = None
        try:
            return function(*args, **kwargs)
        except BaseException as exc:
            error_type = type(exc).__name__
            raise
        finally:
            # Always leave an idle record, on success and on error. An "active" one would keep the finished
            # phase's deadline, and the parent would kill the worker for time spent outside any supervised
            # call. The record also keeps which phase failed, as the exception class only (never its message).
            atomic_json(
                self.path,
                {
                    "phase": "idle",
                    "state": "idle",
                    "finished_monotonic": time.monotonic(),
                    "last_phase": phase,
                    "error_type": error_type,
                    "policy_started_monotonic": self.policy_started_monotonic,
                    "policy_finished_monotonic": self.policy_finished_monotonic,
                },
            )


def _exited(process):
    """True once the worker has ended, without reaping it where the OS allows (os.waitid, Linux).

    A process-group ID is its leader's PID, and an unreaped leader keeps that PID reserved, so the
    group can then be signalled without any chance of hitting a group that reused the ID. Without
    os.waitid (macOS, Windows) this falls back to poll(), which reaps.
    """
    if hasattr(os, "waitid"):
        try:
            return os.waitid(os.P_PID, process.pid, os.WEXITED | os.WNOHANG | os.WNOWAIT) is not None
        except ChildProcessError:  # already reaped
            pass
    return process.poll() is not None


def _stop_process(process):
    """Stop the worker and, on POSIX, everything left in its process group; reap it. Never retried.

    Called once per worker, also after a normal exit: a descendant the worker left behind (a stuck
    adb call, say) must not keep running against the emulator after the lock is handled. The caller
    treats all device state after a timeout as unknown. Windows has no process groups here, so only
    the worker itself is stopped there.
    """
    if os.name != "posix":
        if process.poll() is not None:
            return
        process.terminate()
        try:
            process.wait(timeout=2)
        except subprocess.TimeoutExpired:
            process.kill()
            try:
                process.wait(timeout=2)
            except subprocess.TimeoutExpired:
                pass
        return
    if not _exited(process):
        try:
            os.killpg(process.pid, signal.SIGTERM)
        except OSError:
            pass
        deadline = time.monotonic() + 2
        while not _exited(process) and time.monotonic() < deadline:
            time.sleep(0.02)
    # SIGKILL the group even when the leader exited: a descendant that ignores SIGTERM, or one left
    # behind by a worker that ended by itself, would otherwise keep running. On Linux the leader is
    # still unreaped here (see _exited), so the group ID is this worker's; an empty group raises
    # ProcessLookupError. On macOS (no os.waitid) the leader is already reaped: if its group were
    # empty, the ID could in principle be reused in between, which takes a wrap of the whole PID
    # space within that moment. Live runs are supported on Linux only.
    try:
        os.killpg(process.pid, signal.SIGKILL)
    except OSError:
        pass
    try:
        process.wait(timeout=2)
    except subprocess.TimeoutExpired:
        pass


def supervise(
    command, run_dir, *, attempt_seconds=1500, policy_seconds=900, popen_factory=subprocess.Popen, env=None
):
    """Run the worker command and watch its phase file. A timeout stops it and never retries.

    The worker's output goes to worker.log in `run_dir`. Returns a dict with exitcode, timed_out
    (True for every timeout), phase (the last one seen), stop_reason and elapsed_seconds.
    `stop_reason` says why watching ended. In each poll the first rule that matches wins:
    - phase_monitor_invalid: the phase file stayed unreadable for a second or holds malformed content.
      No deadline can be checked any more, so the worker is stopped.
    - policy_timeout: the policy window (policy_start to policy_end) lasted longer than policy_seconds,
      even if the worker has exited since.
    - completed or worker_exit: the process ended by itself, with exit code 0 or another code.
    - else the earliest passed deadline: attempt_timeout (the whole worker, attempt_seconds),
      bootstrap_timeout (no phase reported within min(attempt_seconds, 180) s), policy_timeout (the
      window is still open past policy_seconds) or phase_timeout (the active phase overran its own
      deadline). Ties go in that order.
    """
    if not isinstance(command, (list, tuple)) or not command:
        raise ValueError("Command must be a nonempty argument list.")
    if (
        isinstance(attempt_seconds, bool)
        or not isinstance(attempt_seconds, (int, float))
        or attempt_seconds <= 0
        or isinstance(policy_seconds, bool)
        or not isinstance(policy_seconds, (int, float))
        or policy_seconds <= 0
    ):
        raise ValueError("Watchdog budgets must be positive.")
    run_dir = Path(run_dir)
    run_dir.mkdir(parents=True, exist_ok=True)
    phase_path = run_dir / "current_phase.json"
    started = time.monotonic()
    bootstrap_seconds = min(attempt_seconds, 180)
    atomic_json(
        phase_path,
        {
            "phase": "bootstrap",
            "state": "active",
            "started_monotonic": started,
            "deadline_monotonic": started + bootstrap_seconds,
            "timeout_seconds": bootstrap_seconds,
            "policy_started_monotonic": None,
            "policy_finished_monotonic": None,
        },
    )
    process_kwargs = {
        "stdout": None,
        "stderr": subprocess.STDOUT,
        "stdin": subprocess.DEVNULL,
        "shell": False,
    }
    if os.name == "posix":
        process_kwargs["start_new_session"] = True
    if env is not None:
        process_kwargs["env"] = env
    phase, timed_out, stop_reason = "bootstrap", False, None
    unreadable_since = None
    policy_started_held = None
    policy_finished_held = None
    with (run_dir / "worker.log").open("wb") as log:
        process_kwargs["stdout"] = log
        process = popen_factory(list(command), **process_kwargs)
        try:
            while True:
                try:
                    text = phase_path.read_text(encoding="utf-8")
                except OSError:
                    # A read that collides with the worker's replace is retried for a moment only.
                    # Malformed content (below) is never retried: the file is replaced atomically, so a
                    # read that succeeds never sees half a write. Bad content is damage, not a race.
                    now = time.monotonic()
                    unreadable_since = now if unreadable_since is None else unreadable_since
                    if now - unreadable_since < PHASE_READ_GRACE_SECONDS:
                        time.sleep(0.02)
                        continue
                    phase, stop_reason = "monitor_invalid", "phase_monitor_invalid"
                    break
                unreadable_since = None
                try:
                    state = json.loads(text)
                    if not isinstance(state, dict) or not isinstance(state.get("phase"), str):
                        raise ValueError("Invalid phase monitor state.")
                except (json.JSONDecodeError, ValueError):  # malformed content is never retried
                    phase, stop_reason = "monitor_invalid", "phase_monitor_invalid"
                    break
                phase = state.get("phase", phase)
                now = time.monotonic()
                policy_started = state.get("policy_started_monotonic")
                if type(policy_started) in (int, float):
                    policy_started_held = (
                        min(policy_started_held, policy_started)
                        if policy_started_held is not None
                        else policy_started
                    )
                elif state.get("phase") == "policy_start" and type(state.get("started_monotonic")) in (
                    int,
                    float,
                ):
                    policy_started_held = state["started_monotonic"]
                policy_finished = state.get("policy_finished_monotonic")
                if type(policy_finished) in (int, float):
                    policy_finished_held = (
                        min(policy_finished_held, policy_finished)
                        if policy_finished_held is not None
                        else policy_finished
                    )
                if (
                    policy_started_held is not None
                    and policy_finished_held is not None
                    and policy_finished_held > policy_started_held + policy_seconds
                ):
                    timed_out, stop_reason = True, "policy_timeout"
                    break
                if _exited(process):
                    break  # completed or worker_exit, decided below once the worker is reaped
                limits = [(started + attempt_seconds, "attempt_timeout")]
                if state.get("phase") == "bootstrap":
                    limits.append((started + bootstrap_seconds, "bootstrap_timeout"))
                if policy_started_held is not None and policy_finished_held is None:
                    limits.append((policy_started_held + policy_seconds, "policy_timeout"))
                phase_deadline = state.get("deadline_monotonic")
                if state.get("state") == "active" and type(phase_deadline) in (int, float):
                    limits.append((phase_deadline, "phase_timeout"))
                deadline, reason = min(limits, key=lambda item: item[0])
                if now >= deadline:
                    timed_out, stop_reason = True, reason
                    break
                time.sleep(min(0.1, max(0.01, deadline - now)))
        finally:
            # Every way out, a normal exit and an exception included, stops the worker's whole group.
            _stop_process(process)
    exitcode = process.poll()
    if stop_reason is None:
        stop_reason = "completed" if exitcode == 0 else "worker_exit"
    return {
        "exitcode": exitcode,
        "timed_out": timed_out,
        "phase": phase,
        "stop_reason": stop_reason,
        "elapsed_seconds": time.monotonic() - started,
    }
