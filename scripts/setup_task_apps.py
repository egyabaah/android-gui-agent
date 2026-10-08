"""One-time task-app setup on the running disposable emulator (AndroidWorld environment only).

Runs AndroidWorld's own setup path (install if missing, onboarding, default-app selection and a
per-app snapshot) for the three project apps, Contacts, Markor and Simple SMS Messenger, and for Pro
Expense, which only the exploration task ExpenseAddMultipleFromMarkor uses.
Usage, with the emulator from docs/setup.md running:

    ~/.local/share/androidworld/venv/bin/python scripts/setup_task_apps.py [--adb PATH] [--console-port 5554]
"""

import argparse
import os
import subprocess
import sys
from pathlib import Path

# Before AndroidWorld loads gRPC: on macOS its info notes reach adb output (see runner.worker_environment).
os.environ.setdefault("GRPC_VERBOSITY", "ERROR")

from android_world.env import adb_utils, env_launcher  # noqa: E402
from android_world.env.setup_device import apps, setup  # noqa: E402

# ExpenseApp (Pro Expense) only for the exploration task ExpenseAddMultipleFromMarkor.
TASK_APPS = (apps.ContactsApp, apps.MarkorApp, apps.SimpleSMSMessengerApp, apps.ExpenseApp)
CONTACTS, NOTIFICATIONS = "com.google.android.contacts", "android.permission.POST_NOTIFICATIONS"


def main():
    """Set up the task apps (TASK_APPS), then deny the Contacts notification prompt; exit 1 with a fix on adb errors."""
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    # Same SDK location as scripts/setup_androidworld.sh.
    sdk = Path(os.environ.get("ANDROID_HOME") or Path.home() / "Android/Sdk")
    parser.add_argument("--adb", default=str(sdk / "platform-tools/adb"))
    parser.add_argument("--console-port", type=int, default=5554)
    args = parser.parse_args()
    serial = f"emulator-{args.console_port}"
    # emulator_setup=False: AndroidWorld's own switch would set up every benchmark app (setup_apps). The
    # loop below runs the same steps for TASK_APPS only.
    env = env_launcher.load_and_setup_env(
        console_port=args.console_port, emulator_setup=False, adb_path=args.adb
    )
    try:
        adb_utils.press_home_button(env.controller)
        adb_utils.set_root_if_needed(env.controller)
        installed = setup.get_installed_packages(env)
        for app in TASK_APPS:
            if app.apk_names and app.package_name() not in installed:
                setup.maybe_install_app(app, env)
            setup.setup_app(app, env)
            print(f"SETUP_OK {app.app_name} ({app.package_name()})", flush=True)
    finally:
        env.close()
    # AndroidWorld's Contacts setup taps "Don't allow" (ASCII apostrophe), but API 33 shows
    # "Don’t allow" (U+2019), so the notification prompt would survive. Deny it for good, as
    # two denials in the UI would.
    for command in (
        ["pm", "revoke", CONTACTS, NOTIFICATIONS],
        ["pm", "set-permission-flags", CONTACTS, NOTIFICATIONS, "user-set", "user-fixed"],
    ):
        try:
            subprocess.run([args.adb, "-s", serial, "shell", *command], check=True, timeout=30)
        except FileNotFoundError:
            sys.exit(f"error: adb not found at {args.adb}; pass --adb or set ANDROID_HOME.")
        except (subprocess.CalledProcessError, subprocess.TimeoutExpired) as error:
            sys.exit(
                f"error: '{' '.join(command)}' failed on {serial} ({type(error).__name__}); "
                "check that the emulator is booted and listed by 'adb devices', then rerun."
            )
    print("SETUP_OK Contacts notification prompt denied", flush=True)


if __name__ == "__main__":
    main()
