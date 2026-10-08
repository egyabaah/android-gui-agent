"""``gui-agent doctor``: readiness checks and the one-request probe (no emulator, no network)."""

import io
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
import urllib.error
from contextlib import ExitStack
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

sys.path.insert(
    0, str(Path(__file__).resolve().parent)
)  # so "python -m unittest tests.<module>" finds support
from support import ROOT, TEST_TMP, FakeResponse

sys.path.insert(0, str(ROOT / "src"))
from gui_agent import cli, device, doctor, runner
from gui_agent.policy import action_schema

PACKAGES = {"com.google.android.contacts", "net.gsantner.markor", "com.simplemobiletools.smsmessenger"}


ROOT_OK = ("ok", "uid=0(root)", "")


def host(prepared, packages=PACKAGES, root=ROOT_OK):
    """Stub every host probe: a prepared live host, or a laptop without Android tooling."""
    stack = ExitStack()
    if prepared:
        stack.enter_context(patch.object(device, "find_adb", return_value="/sdk/adb"))
        stack.enter_context(patch.object(device, "require_emulator", return_value="emulator-5554"))
        stack.enter_context(patch.object(device, "require_console_recording", return_value=None))
        listing = (
            {"side_effect": packages} if isinstance(packages, Exception) else {"return_value": set(packages)}
        )
        stack.enter_context(patch.object(doctor, "_packages", **listing))
        stack.enter_context(patch.object(doctor, "_root", return_value=root))
        stack.enter_context(patch.object(runner, "installed_tasks", return_value={}))
    else:
        missing_adb = RuntimeError("adb not found; see docs/setup.md (it is never installed automatically).")
        stack.enter_context(patch.object(device, "find_adb", side_effect=missing_adb))
        no_aw = RuntimeError("Use the prepared AndroidWorld Python environment.")
        stack.enter_context(patch.object(runner, "installed_tasks", side_effect=no_aw))
    stack.enter_context(patch.object(doctor, "_kvm", return_value=("ok", "/dev/kvm is usable", "")))
    return stack


# Synthetic, never a real credential. Any configured key is refused when a reply echoes it, so a
# one-letter key would match ordinary words in the probe reply.
KEY = "synthetic-doctor-key"


class DoctorTests(unittest.TestCase):
    def run_doctor(self, *argv, prepared=False, env=None, packages=PACKAGES, root=ROOT_OK):
        # Doctor mechanics run on the stdlib OpenAI transport, whatever the project default is.
        if "--provider" not in argv:
            argv = ("--provider", "openai", "--model", "gpt-6.1-sol", *argv)
        with (
            host(prepared, packages, root),
            patch.dict(os.environ, env if env is not None else {"OPENAI_API_KEY": KEY}, clear=True),
        ):
            rows, code = doctor.run(cli.build_parser().parse_args(["doctor", *argv]))
        return {row["name"]: row for row in rows}, code

    def test_laptop_without_android_tooling_passes_unless_live_is_required(self):
        rows, code = self.run_doctor()
        self.assertEqual(code, 0)
        self.assertEqual((rows["python"]["status"], rows["api key"]["status"]), ("ok", "ok"))
        self.assertEqual((rows["adb"]["status"], rows["emulator"]["status"]), ("fail", "skip"))
        self.assertIn("docs/setup.md", rows["adb"]["fix"])
        self.assertEqual(rows["androidworld"]["status"], "fail")
        self.assertEqual(self.run_doctor("--live")[1], 1)

    def test_missing_key_or_sdk_is_a_failure_that_names_the_fix(self):
        rows, code = self.run_doctor("--provider", "openai", env={})
        self.assertEqual((code, rows["api key"]["status"]), (1, "fail"))
        self.assertIn("OPENAI_API_KEY", rows["api key"]["fix"])
        self.assertIn(".env", rows["api key"]["fix"])
        with patch.dict(sys.modules, {"anthropic": None}):
            rows, code = self.run_doctor(
                "--provider", "anthropic", "--model", "m", env={"ANTHROPIC_API_KEY": KEY}
            )
        self.assertEqual((code, rows["sdk"]["status"]), (1, "fail"))
        self.assertIn("gui-agent[anthropic]", rows["sdk"]["fix"])
        rows, code = self.run_doctor("--provider", "openai-compatible")
        self.assertEqual((code, rows["provider"]["status"]), (1, "fail"))
        self.assertIn("--base-url", rows["provider"]["fix"])

    def test_prepared_live_host_is_all_green(self):
        rows, code = self.run_doctor("--live", prepared=True)
        self.assertEqual(code, 0)
        for name in ("androidworld", "adb", "emulator", "root", "task apps", "recording", "kvm"):
            self.assertEqual(rows[name]["status"], "ok", name)
        rows, code = self.run_doctor("--live", prepared=True, packages=PACKAGES - {"net.gsantner.markor"})
        self.assertEqual((code, rows["task apps"]["status"]), (1, "fail"))
        self.assertIn("net.gsantner.markor", rows["task apps"]["detail"])

    def test_root_row_is_skipped_without_an_emulator_and_names_the_image_fix(self):
        self.assertEqual(self.run_doctor("--live")[0]["root"]["status"], "skip")
        rows, code = self.run_doctor(
            "--live", prepared=True, root=("fail", "su is not available", doctor.device.ROOT_FIX)
        )
        self.assertEqual((code, rows["root"]["status"]), (1, "fail"))
        self.assertIn("google_apis", rows["root"]["fix"])

    def test_root_check_reads_uid_from_su(self):
        def adb(output, returncode=0):
            return patch.object(
                doctor.subprocess,
                "run",
                return_value=SimpleNamespace(returncode=returncode, stdout=output, stderr=""),
            )

        with adb("uid=0(root) gid=0(root)\n") as run:
            self.assertEqual(doctor._root("/sdk/adb", "emulator-5554")[0], "ok")
        self.assertEqual(run.call_args.args[0], ["/sdk/adb", "-s", "emulator-5554", "shell", "su", "0", "id"])
        with adb("uid=2000(shell)\n"):
            self.assertEqual(doctor._root("/sdk/adb", "emulator-5554")[0], "fail")
        with adb("", returncode=1):
            self.assertEqual(doctor._root("/sdk/adb", "emulator-5554")[0], "fail")

    def test_a_failing_package_listing_is_a_failed_row_not_a_traceback(self):
        for error in (subprocess.TimeoutExpired("adb", 20), RuntimeError("pm list failed")):
            with self.subTest(error=type(error).__name__):
                rows, code = self.run_doctor("--live", prepared=True, packages=error)
                self.assertEqual((code, rows["task apps"]["status"]), (1, "fail"))
                self.assertIn("cannot list packages", rows["task apps"]["detail"])
                self.assertTrue(rows["task apps"]["fix"])

    def test_package_listing_checks_the_return_code(self):
        failed = SimpleNamespace(returncode=1, stdout="", stderr="error: closed")
        with patch.object(doctor.subprocess, "run", return_value=failed):
            with self.assertRaises(RuntimeError):
                doctor._packages("/sdk/adb", "emulator-5554")

    def test_options_run_would_refuse_fail_the_provider_check_and_send_no_probe(self):
        # The same validation as plan, freeze and run, so a probe never uses settings a run would refuse.
        for option, fragment in (
            (("--max-steps", "0"), "max_steps"),
            (("--max-output-tokens", "0"), "max_output_tokens"),
            (("--attempt-seconds", "100"), "Attempt deadline"),
        ):
            with (
                self.subTest(option=option),
                patch("gui_agent.providers.http._open_no_redirect", side_effect=AssertionError) as sent,
            ):
                rows, code = self.run_doctor("--probe", *option)
                self.assertEqual(
                    (code, rows["provider"]["status"], rows["probe"]["status"]), (1, "fail", "skip")
                )
                self.assertIn(fragment, rows["provider"]["fix"])
                sent.assert_not_called()

    def test_probe_sends_one_request_and_keeps_the_evidence(self):
        action = {key: None for key in action_schema()["properties"]} | {"action_type": "click", "index": 0}
        reply = {
            "id": "resp_1",
            "model": "gpt-6.1-sol-2026-08-07",
            "status": "completed",
            "output": [{"content": [{"type": "output_text", "text": json.dumps(action)}]}],
            "usage": {"input_tokens": 900, "output_tokens": 30},
        }
        out = Path(tempfile.mkdtemp(dir=TEST_TMP))
        self.addCleanup(shutil.rmtree, out)
        with patch("gui_agent.providers.http._open_no_redirect", return_value=FakeResponse(reply)) as sent:
            rows, code = self.run_doctor("--probe", "--output-dir", str(out))
        self.assertEqual((code, rows["probe"]["status"], sent.call_count), (0, "ok", 1))
        self.assertIn("gpt-6.1-sol-2026-08-07 (dated_snapshot)", rows["probe"]["detail"])
        (evidence,) = (out / "doctor").glob("probe-openai-*.json")
        saved = json.loads(evidence.read_text(encoding="utf-8"))
        self.assertEqual((saved["passed"], saved["action"]["action_type"]), (True, "click"))
        self.assertNotIn(KEY, evidence.read_text(encoding="utf-8"))
        rejected = urllib.error.HTTPError("u", 400, "Bad Request", {}, io.BytesIO(b'{"error": "schema"}'))
        with patch("gui_agent.providers.http._open_no_redirect", side_effect=rejected):
            rows, code = self.run_doctor("--probe", "--output-dir", str(out))
        self.assertEqual((code, rows["probe"]["status"]), (1, "fail"))
        self.assertIn("--structured-mode", rows["probe"]["fix"])


if __name__ == "__main__":
    unittest.main()
