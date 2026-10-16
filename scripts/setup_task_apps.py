"""One-time task-app setup on the running disposable emulator (AndroidWorld environment only).

Runs AndroidWorld's own setup path (install if missing, onboarding, default-app selection and a
per-app snapshot) for the three project apps, Contacts, Markor and Simple SMS Messenger. With
--exploration-apps it then also sets up the apps of the exploration tasks (tasks.EXPLORATION_TASK_SPECS):
Pro Expense, and OsmAnd with its offline Liechtenstein map (AndroidWorld downloads a 352 MB APK).
Usage, with the emulator from docs/setup.md running:

    ~/.local/share/androidworld/venv/bin/python scripts/setup_task_apps.py [--adb PATH] [--console-port 5554]
        [--exploration-apps]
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

TASK_APPS = (apps.ContactsApp, apps.MarkorApp, apps.SimpleSMSMessengerApp)
# Only for the exploration tasks ExpenseAddMultipleFromMarkor and OsmAndTrack, and only with --exploration-apps.
EXPLORATION_APPS = (apps.ExpenseApp, apps.OsmAndApp)
CONTACTS, NOTIFICATIONS = "com.google.android.contacts", "android.permission.POST_NOTIFICATIONS"


def main():
    """Set up TASK_APPS, deny the Contacts notification prompt, then EXPLORATION_APPS if asked; exit 1 on adb errors."""
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    # Same SDK location as scripts/setup_androidworld.sh.
    sdk = Path(os.environ.get("ANDROID_HOME") or Path.home() / "Android/Sdk")
    parser.add_argument("--adb", default=str(sdk / "platform-tools/adb"))
    parser.add_argument("--console-port", type=int, default=5554)
    parser.add_argument(
        "--exploration-apps",
        action="store_true",
        help="also set up Pro Expense and OsmAnd (exploration tasks)",
    )
    args = parser.parse_args()
    serial = f"emulator-{args.console_port}"
    # emulator_setup=False: AndroidWorld's own switch would set up every benchmark app (setup_apps). The
    # loop below runs the same steps for TASK_APPS (and EXPLORATION_APPS when asked) only.
    env = env_launcher.load_and_setup_env(
        console_port=args.console_port, emulator_setup=False, adb_path=args.adb
    )
    try:
        adb_utils.press_home_button(env.controller)
        adb_utils.set_root_if_needed(env.controller)
        installed = setup.get_installed_packages(env)
        for app in TASK_APPS:
            set_up(app, installed, env)
        # Before the exploration apps, so a failed OsmAnd download cannot leave the prompt in place.
        deny_contacts_notifications(args.adb, serial)
        if args.exploration_apps:
            for app in EXPLORATION_APPS:
                set_up(app, installed, env)
            require_osmand_maps(args.adb, serial)
    finally:
        env.close()


def set_up(app, installed, env):
    """Install `app` if missing, then run AndroidWorld's setup for it."""
    if app.apk_names and app.package_name() not in installed:
        setup.maybe_install_app(app, env)
    setup.setup_app(app, env)
    print(f"SETUP_OK {app.app_name} ({app.package_name()})", flush=True)


def require_osmand_maps(adb, serial):
    """Exit 1 unless OsmAnd's offline maps are on the device: its setup can log success without them."""
    for name in apps.OsmAndApp.MAP_NAMES:
        path = apps.OsmAndApp.DEVICE_MAPS_PATH + name
        listing = subprocess.run(
            [adb, "-s", serial, "shell", "su", "0", "ls", path], capture_output=True, text=True, timeout=30
        )
        if listing.returncode or path not in listing.stdout:
            sys.exit(
                f"error: OsmAnd map {path} is not on {serial}; rerun this script with --exploration-apps."
            )
    print("SETUP_OK OsmAnd offline map on the device", flush=True)


def deny_contacts_notifications(adb, serial):
    """Deny the Contacts notification prompt for good; exit 1 with a fix when adb fails."""
    # AndroidWorld's Contacts setup taps "Don't allow" (ASCII apostrophe), but API 33 shows
    # "Don’t allow" (U+2019), so the notification prompt would survive. Deny it for good, as
    # two denials in the UI would.
    for command in (
        ["pm", "revoke", CONTACTS, NOTIFICATIONS],
        ["pm", "set-permission-flags", CONTACTS, NOTIFICATIONS, "user-set", "user-fixed"],
    ):
        try:
            subprocess.run([adb, "-s", serial, "shell", *command], check=True, timeout=30)
        except FileNotFoundError:
            sys.exit(f"error: adb not found at {adb}; pass --adb or set ANDROID_HOME.")
        except (subprocess.CalledProcessError, subprocess.TimeoutExpired) as error:
            sys.exit(
                f"error: '{' '.join(command)}' failed on {serial} ({type(error).__name__}); "
                "check that the emulator is booted and listed by 'adb devices', then rerun."
            )
    print("SETUP_OK Contacts notification prompt denied", flush=True)


if __name__ == "__main__":
    main()
