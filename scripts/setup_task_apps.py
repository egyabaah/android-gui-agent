"""One-time task-app setup on the running disposable emulator (AndroidWorld environment only).

Runs AndroidWorld's own setup path (install if missing, onboarding, default-app selection and a
per-app snapshot) for exactly the three project apps: Contacts, Markor and Simple SMS Messenger.
Usage, with the emulator from docs/setup.md running:

    ~/.local/share/androidworld/venv/bin/python scripts/setup_task_apps.py [--adb PATH] [--console-port 5554]
"""

import argparse
import subprocess
from pathlib import Path

from android_world.env import adb_utils, env_launcher
from android_world.env.setup_device import apps, setup

TASK_APPS = (apps.ContactsApp, apps.MarkorApp, apps.SimpleSMSMessengerApp)
CONTACTS, NOTIFICATIONS = "com.google.android.contacts", "android.permission.POST_NOTIFICATIONS"


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--adb", default=str(Path.home() / "Android/Sdk/platform-tools/adb"))
    parser.add_argument("--console-port", type=int, default=5554)
    args = parser.parse_args()
    serial = f"emulator-{args.console_port}"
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
        subprocess.run([args.adb, "-s", serial, "shell", *command], check=True, timeout=30)
    print("SETUP_OK Contacts notification prompt denied", flush=True)


if __name__ == "__main__":
    main()
