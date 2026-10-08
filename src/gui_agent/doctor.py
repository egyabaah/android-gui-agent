"""``gui-agent doctor``: is this machine ready, and does the configured model answer?

Called by cli.py. It reuses runner.py (provider, AndroidWorld, source hash) and device.py (adb,
emulator), so it checks what a run would check. The checks never change the machine. Offline and
provider checks decide the exit code; live (AndroidWorld host) checks only do so with ``--live``.
``--probe`` sends one small screenshot + schema request to the configured provider, the only network
call, and keeps the response as evidence under ``<output-dir>/doctor/``.
"""

import os
import platform
import struct
import subprocess
import sys
import time
import zlib
from datetime import UTC, datetime
from pathlib import Path

from . import __version__, device, runner
from .agent import Observation
from .providers import ProviderResponseError
from .providers.presets import PRESETS
from .supervisor import atomic_json
from .tasks import TASKS

TASK_PACKAGES = ("com.google.android.contacts", "net.gsantner.markor", "com.simplemobiletools.smsmessenger")
SECTIONS = {
    "offline": "Offline (plan, freeze, report, tests)",
    "provider": "Model provider",
    "live": "Live runs (AndroidWorld host; required with --live)",
    "probe": "Probe (one real request)",
}
MARKS = {"ok": "[ok]  ", "fail": "[FAIL]", "skip": "[skip]"}


def _row(section, name, status, detail, fix=""):
    """One check result. `status` is ok, fail or skip (see MARKS); `fix` is shown only for a fail."""
    return {"section": section, "name": name, "status": status, "detail": detail, "fix": fix}


def _kvm():
    """(status, detail, fix) for /dev/kvm: live episodes need a Linux host with KVM usable by this user."""
    if not sys.platform.startswith("linux"):
        return "skip", "only Linux hosts use /dev/kvm", ""
    if os.access("/dev/kvm", os.R_OK | os.W_OK):
        return "ok", "/dev/kvm is usable", ""
    return (
        "fail",
        "/dev/kvm is missing or not writable",
        "Enable virtualization in the BIOS/UEFI and run: sudo usermod -aG kvm $USER (then log in again).",
    )


def _packages(adb, serial):
    listing = subprocess.run(
        [adb, "-s", serial, "shell", "pm", "list", "packages"], capture_output=True, text=True, timeout=20
    )
    if listing.returncode:
        raise RuntimeError("`pm list packages` failed: " + (listing.stderr or listing.stdout).strip())
    return {line.removeprefix("package:").strip() for line in listing.stdout.splitlines() if line.strip()}


def _root(adb, serial):
    """Markor's settings reset runs `su 0`, which only a google_apis image allows."""
    result = subprocess.run(
        [adb, "-s", serial, "shell", "su", "0", "id"], capture_output=True, text=True, timeout=15
    )
    if result.returncode == 0 and "uid=0" in result.stdout:
        return "ok", "su 0 runs as root", ""
    return "fail", "su 0 does not give root", device.ROOT_FIX


def _png(width, height):
    """A plain white PNG (stdlib only), sized like a phone screen."""
    raw = b"".join(b"\x00" + b"\xff\xff\xff" * width for _ in range(height))

    def chunk(kind, data):
        return struct.pack(">I", len(data)) + kind + data + struct.pack(">I", zlib.crc32(kind + data))

    header = struct.pack(">IIBBBBB", width, height, 8, 2, 0, 0, 0)
    return (
        b"\x89PNG\r\n\x1a\n"
        + chunk(b"IHDR", header)
        + chunk(b"IDAT", zlib.compress(raw))
        + chunk(b"IEND", b"")
    )


def offline_checks():
    """Checks that need no network or emulator: the Python version and the source hash collections record."""
    ok = sys.version_info >= (3, 11)
    yield _row(
        "offline",
        "python",
        "ok" if ok else "fail",
        platform.python_version(),
        "" if ok else "Install Python 3.11 or newer, e.g. uv python install 3.11.",
    )
    yield _row("offline", "gui-agent", "ok", f"{__version__}, source {runner.source_hash()[:12]}")


def provider_checks(args):
    """Resolve the provider into args; yields rows and reports whether a probe could run."""
    from .cli import validate_options  # imported here: cli imports this module

    try:
        runner.resolve_provider(args)
        # The same checks as plan, freeze and run, so a probe never uses settings a run would refuse.
        validate_options(args)
        runner.policy_for(runner.execution_config(args), "baseline")
    except ValueError as exc:
        yield _row("provider", "provider", "fail", f"{args.provider} {args.model}", str(exc))
        return
    yield _row(
        "provider",
        "provider",
        "ok",
        f"{args.provider} {args.model} at {args.base_url} (structured mode {args.structured_mode})",
    )
    if args.api_key_env:
        present = bool(os.environ.get(args.api_key_env))
        yield _row(
            "provider",
            "api key",
            "ok" if present else "fail",
            f"{args.api_key_env} is {'set' if present else 'not set'}",
            "" if present else f"Add {args.api_key_env}=<your key> to .env (copy .env.example) or export it.",
        )
    else:
        yield _row("provider", "api key", "ok", "this endpoint takes no key")
    if PRESETS[args.provider].protocol == "anthropic_messages":
        try:
            import anthropic

            yield _row("provider", "sdk", "ok", f"anthropic {anthropic.__version__}")
        except ImportError:
            yield _row(
                "provider", "sdk", "fail", "anthropic SDK missing", "pip install 'gui-agent[anthropic]'"
            )


def live_checks(args):
    """Checks for a live run: AndroidWorld, adb, the named emulator, then what needs the emulator.

    A check whose prerequisite failed reports "skip" (the emulator without adb; root, task apps and
    console recording without the emulator), so one root cause shows up as one FAIL. KVM stands alone.
    These rows decide the exit code only with --live.
    """
    setup = "Live runs need the AndroidWorld host setup (Linux); see docs/setup.md."
    try:
        runner.installed_tasks(list(TASKS), args.androidworld_revision)
        yield _row(
            "live", "androidworld", "ok", f"revision {args.androidworld_revision[:12]}, all tasks registered"
        )
    except (RuntimeError, ValueError, OSError) as exc:
        yield _row("live", "androidworld", "fail", str(exc), setup)
    serial = adb = None
    try:
        adb = device.find_adb(args.adb)
        yield _row("live", "adb", "ok", adb)
    except RuntimeError as exc:
        yield _row("live", "adb", "fail", "not found", str(exc))
    if adb:
        try:
            serial = device.require_emulator(adb, args.console_port, args.avd_name)
            yield _row("live", "emulator", "ok", f"{serial} runs {args.avd_name}")
        except (RuntimeError, ValueError, OSError, subprocess.TimeoutExpired) as exc:
            start = f"Start it: emulator -avd {args.avd_name} -no-window -no-audio (see docs/setup.md)."
            yield _row("live", "emulator", "fail", str(exc), start)
    else:
        yield _row("live", "emulator", "skip", "needs adb")
    if serial:
        try:
            yield _row("live", "root", *_root(adb, serial))
        except (RuntimeError, OSError, subprocess.TimeoutExpired) as exc:
            yield _row("live", "root", "fail", str(exc), device.ROOT_FIX)
        try:
            missing = sorted(set(TASK_PACKAGES) - _packages(adb, serial))
            yield _row(
                "live",
                "task apps",
                "fail" if missing else "ok",
                "missing: " + ", ".join(missing)
                if missing
                else "Contacts, Markor and Simple SMS Messenger installed",
                "Install and set up the task apps as in docs/setup.md." if missing else "",
            )
        except (RuntimeError, OSError, subprocess.TimeoutExpired) as exc:
            yield _row(
                "live",
                "task apps",
                "fail",
                f"cannot list packages: {exc}",
                "Check that the emulator has finished booting (adb -s <serial> shell pm list packages).",
            )
        try:
            device.require_console_recording(adb, serial)
            yield _row("live", "recording", "ok", "emulator console screenrecord available")
        except (RuntimeError, OSError, subprocess.TimeoutExpired) as exc:
            yield _row(
                "live", "recording", "fail", str(exc), "Update the Android Emulator (see docs/setup.md)."
            )
    else:
        yield _row("live", "root", "skip", "needs a running emulator")
        yield _row("live", "task apps", "skip", "needs a running emulator")
        yield _row("live", "recording", "skip", "needs a running emulator")
    yield _row("live", "kvm", *_kvm())


def _probe_fix(args, metadata, error):
    """One hint for a failed probe, chosen from the HTTP status, the error text and the response metadata.

    A heuristic: it names the flag most likely to help. The evidence file holds the raw response.
    """
    status = metadata.get("http_status")
    if status in (401, 403):
        return f"The endpoint rejected the credential; check {args.api_key_env} in .env."
    if status == 404:
        return "Check --model and --base-url for this provider."
    if status in (400, 422):
        return (
            "The endpoint rejected the request: try --structured-mode prompt (json_object on chat endpoints), "
            "or --text-only for a model without image input."
        )
    if status == 429:
        return "Rate limited or out of credit; wait, or check the provider account."
    # These two match the wording of the ProviderResponseError messages in policy.py.
    if "model ID" in error:
        returned = metadata.get("actual_model")
        return f"The endpoint answered as {returned!r}; if that is the model you mean, pass --expected-returned-model."
    if "malformed or invalid" in error:
        return "The reply did not validate as an action; try another --structured-mode or a stronger model."
    if metadata.get("transport_error_type") or metadata.get("error_type"):
        return "Check that the endpoint is reachable; raise --request-timeout for slow local models."
    return "See the evidence file for the raw response."


def probe(args):
    """Send one real request (a blank screenshot and a one-button screen) and save the outcome as evidence.

    The evidence JSON is written whether the request passed or failed.
    """
    policy = runner.policy_for(runner.execution_config(args), "baseline")
    observation = Observation(
        [{"text": "Save", "class_name": "android.widget.Button", "clickable": True, "enabled": True}],
        width=108,
        height=240,
        image_bytes=_png(108, 240),
    )
    started = time.perf_counter()
    try:
        action, metadata = policy.decide("Tap the Save button.", observation, [])
        error = None
    except ProviderResponseError as exc:
        action, metadata, error = None, exc.metadata, str(exc)
    except (ValueError, OSError) as exc:
        action, metadata, error = None, {}, str(exc)
    seconds = time.perf_counter() - started
    stamp = datetime.now(UTC).strftime("%Y%m%dT%H%M%SZ")
    evidence = atomic_json(
        Path(args.output_dir) / "doctor" / f"probe-{args.provider}-{stamp}.json",
        {
            "utc": stamp,
            "configuration": runner.execution_config(args),
            "passed": error is None,
            "error": error,
            "action": action,
            "seconds": seconds,
            "metadata": metadata,
        },
    )
    if error is None:
        detail = (
            f"{action['action_type']} in {seconds:.1f} s; returned {metadata.get('actual_model')} "
            f"({metadata.get('identity_match')}); evidence {evidence}"
        )
        return _row("probe", "probe", "ok", detail)
    detail = f"{error} (HTTP {metadata.get('http_status', '-')}); evidence {evidence}"
    return _row("probe", "probe", "fail", detail, _probe_fix(args, metadata, error))


def run(args):
    """Run all checks and return (rows, exit_code).

    The exit code is 1 when an offline, provider or probe check failed, and with --live also when a
    live check failed. With --probe, the request is sent only if the provider checks passed.
    """
    rows = [*offline_checks(), *provider_checks(args), *live_checks(args)]
    if args.probe:
        if any(row["status"] == "fail" for row in rows if row["section"] == "provider"):
            rows.append(_row("probe", "probe", "skip", "fix the provider checks first"))
        else:
            rows.append(probe(args))
    gating = {"offline", "provider", "probe"} | ({"live"} if args.live else set())
    failed = any(row["status"] == "fail" and row["section"] in gating for row in rows)
    return rows, int(failed)


def render(rows):
    """The text report: rows grouped by section, with the fix line under each failed check."""
    lines = []
    for section, title in SECTIONS.items():
        members = [row for row in rows if row["section"] == section]
        if members:
            lines += ["", title]
        for row in members:
            lines.append(f"  {MARKS[row['status']]} {row['name']:<13} {row['detail']}")
            if row["status"] == "fail" and row["fix"]:
                lines.append(f"  {'':<6} {'':<13} fix: {row['fix']}")
    return "\n".join(lines).lstrip("\n")
