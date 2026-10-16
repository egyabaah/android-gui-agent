"""Device helpers (adb identity, console recorder) with faked subprocess calls only."""

import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

sys.path.insert(
    0, str(Path(__file__).resolve().parent)
)  # so "python -m unittest tests.<module>" finds support
from support import ROOT, TEST_TMP

sys.path.insert(0, str(ROOT / "src"))
from gui_agent import device  # noqa: E402


class DeviceTests(unittest.TestCase):
    def temp(self):
        return tempfile.TemporaryDirectory(dir=TEST_TMP)

    def test_environment_metadata_records_the_animation_scales(self):
        # Animations on or off changes how often a tap is refused as stale, so a run records them.
        def run(command, **kwargs):
            setting = command[-1] if command[-3:-1] == ["get", "global"] else None
            return SimpleNamespace(
                returncode=0, stdout={"window_animation_scale": "0\n"}.get(setting, "1.0\n")
            )

        with patch.object(device.subprocess, "run", side_effect=run):
            metadata = device.environment_metadata("adb", "emulator-5554")
        self.assertEqual(metadata["window_animation_scale"], "0")
        self.assertEqual(metadata["transition_animation_scale"], "1.0")
        self.assertEqual(metadata["animator_duration_scale"], "1.0")

    def test_a_task_whose_data_file_is_missing_stops_the_batch_before_it_starts(self):
        # 16 Oct 2026: OsmAnd's offline map was gone, and Baseline searched 88 steps before giving up.
        mapped = device.TASK_DEVICE_FILES["OsmAndTrack"][0]
        calls = []

        def run(listing):
            def fake(command, **kwargs):
                calls.append(command)
                return SimpleNamespace(returncode=0 if listing else 1, stdout=listing)

            return fake

        with patch.object(device.subprocess, "run", side_effect=run(mapped + "\n")):
            device.require_task_files("adb", "emulator-5554", ["OsmAndTrack", "OsmAndTrack"])
        self.assertEqual(len(calls), 1)
        with (
            patch.object(device.subprocess, "run", side_effect=run("")),
            self.assertRaisesRegex(RuntimeError, "Liechtenstein_europe.obf"),
        ):
            device.require_task_files("adb", "emulator-5554", ["OsmAndTrack"])
        calls.clear()
        with patch.object(device.subprocess, "run", side_effect=run("")):
            device.require_task_files("adb", "emulator-5554", ["ContactsAddContact", "MarkorCreateNote"])
        self.assertEqual(calls, [])

    def test_emulator_identity_must_match_selected_avd(self):
        outcomes = [
            SimpleNamespace(returncode=0, stdout="device\n"),
            SimpleNamespace(returncode=0, stdout="PersonalAvd\nOK\n"),
        ]
        with patch.object(device.subprocess, "run", side_effect=outcomes):
            with self.assertRaises(RuntimeError):
                device.require_emulator("unused", 5554, "AgenticTum_Disposable")
        with self.assertRaises(ValueError):
            device.require_emulator("unused", 5554, None)

    SETTINGS = "/data/data/net.gsantner.markor/shared_prefs/app.xml"
    REMEMBERED = '    <string name="pref_key__new_file_dialog_lastused_extension">md</string>\n'
    KEPT = '<map>\n    <boolean name="pref_key__is_launcher_shortcut" value="true" />\n</map>\n'

    @staticmethod
    def done(stdout="", returncode=0, stderr=""):
        """A finished adb call; the module talks bytes so no newline translation can happen."""
        return SimpleNamespace(returncode=returncode, stdout=stdout.encode(), stderr=stderr.encode())

    def reset_markor(self, before, read_back, extra=()):
        outcomes = [
            self.done(),  # force-stop
            self.done(before),  # read
            self.done(),  # write
            self.done(read_back),  # read back
            *extra,
        ]
        with patch.object(device.subprocess, "run", side_effect=outcomes) as run:
            record = device.reset_app_settings("adb", "emulator-5554", "MarkorCreateNoteAndSms")
        return record, run.call_args_list

    def test_markor_remembered_extension_is_removed_before_a_markor_task(self):
        # AndroidWorld resets Markor's files, not its settings; the new-file dialog pre-fills
        # the extension used last, which leaked between v1.0.0 episodes.
        before = self.KEPT.replace("<map>\n", "<map>\n" + self.REMEMBERED)
        record, calls = self.reset_markor(before, self.KEPT)
        self.assertEqual(record["previous_value"], "md")
        self.assertTrue(record["reset"])
        commands = [call.args[0] for call in calls]
        self.assertEqual(commands[0][-3:], ["am", "force-stop", "net.gsantner.markor"])
        # Markor keeps this key in app.xml (found on the AVD after the v1.0.0 batch).
        self.assertEqual(commands[1][-3:], ["0", "cat", self.SETTINGS])
        self.assertEqual(calls[2].kwargs["input"], self.KEPT.encode())  # every other setting stays

    def test_settings_are_rewritten_in_place_so_markor_can_still_read_them(self):
        # sed -i on the AVD replaced app.xml with a file labelled for root (SELinux s0 without
        # Markor's categories), which Markor cannot open. Writing through the file keeps its label.
        before = self.KEPT.replace("<map>\n", "<map>\n" + self.REMEMBERED)
        _, calls = self.reset_markor(before, self.KEPT)
        commands = [call.args[0] for call in calls]
        self.assertEqual(commands[2][-3:], ["0", "tee", self.SETTINGS])
        self.assertFalse([part for command in commands for part in command if part in ("sed", "mv", "cp")])

    def test_settings_without_the_key_are_left_alone(self):
        outcomes = [self.done(), self.done("<map>\n</map>\n")]
        with patch.object(device.subprocess, "run", side_effect=outcomes) as run:
            record = device.reset_app_settings("adb", "emulator-5554", "MarkorCreateNote")
        self.assertIsNone(record["previous_value"])
        self.assertFalse(record["reset"])
        self.assertEqual(run.call_count, 2)  # no write

    def test_other_tasks_touch_no_app_settings(self):
        with patch.object(device.subprocess, "run", side_effect=AssertionError) as run:
            self.assertIsNone(device.reset_app_settings("adb", "emulator-5554", "ContactsAddContact"))
        run.assert_not_called()

    def test_a_reset_that_does_not_stick_stops_the_episode(self):
        before = self.KEPT.replace("<map>\n", "<map>\n" + self.REMEMBERED)
        with self.assertRaises(RuntimeError):
            self.reset_markor(before, before, extra=[self.done()])  # still there

    def test_a_damaged_settings_file_stops_the_episode(self):
        # A cut-off write would reset every other Markor setting too, so it must not pass as done.
        before = self.KEPT.replace("<map>\n", "<map>\n" + self.REMEMBERED)
        with self.assertRaises(RuntimeError):
            self.reset_markor(before, "<map>\n", extra=[self.done()])

    def reset_with(self, *outcomes):
        with patch.object(device.subprocess, "run", side_effect=list(outcomes)) as run:
            try:
                return device.reset_app_settings("adb", "emulator-5554", "MarkorCreateNote"), run
            except RuntimeError as exc:
                return exc, run

    def test_a_failed_force_stop_stops_the_episode(self):
        error, run = self.reset_with(self.done(returncode=1))
        self.assertIsInstance(error, RuntimeError)
        self.assertIn("no task was initialized.", str(error))
        self.assertEqual(run.call_count, 1)

    def test_a_missing_settings_file_means_nothing_to_reset(self):
        record, _ = self.reset_with(
            self.done(), self.done(returncode=1, stderr="cat: ...: No such file or directory")
        )
        self.assertEqual(record["reset"], False)
        self.assertIsNone(record["previous_value"])

    def test_an_unreadable_settings_file_stops_the_episode_and_names_the_root_fix(self):
        error, _ = self.reset_with(self.done(), self.done(returncode=1, stderr="su: not allowed"))
        self.assertIsInstance(error, RuntimeError)
        self.assertIn("google_apis", str(error))
        self.assertTrue(str(error).endswith("No task was initialized."))

    def test_an_unparsed_form_of_the_key_fails_closed(self):
        # A self-closing or one-line form must not pass as "nothing to reset": the leak would survive.
        for text in (
            f'<map>\n    <string name="{device.MARKOR_LAST_EXTENSION}" />\n</map>\n',
            f'<map><string name="{device.MARKOR_LAST_EXTENSION}">txt</string></map>',
        ):
            with self.subTest(text=text):
                error, run = self.reset_with(self.done(), self.done(text))
                self.assertIsInstance(error, RuntimeError)
                self.assertTrue(str(error).endswith("no task was initialized."))
                self.assertEqual(run.call_count, 2)  # nothing written

    def test_a_failed_write_puts_the_original_file_back_before_raising(self):
        # tee truncates app.xml before it writes, so a failed write must not leave it empty.
        before = self.KEPT.replace("<map>\n", "<map>\n" + self.REMEMBERED)
        outcomes = [self.done(), self.done(before), self.done(returncode=1), self.done(""), self.done()]
        error, run = self.reset_with(*outcomes)
        self.assertIsInstance(error, RuntimeError)
        self.assertEqual(run.call_count, 5)
        restore = run.call_args_list[4]
        self.assertEqual(restore.args[0][-3:], ["0", "tee", self.SETTINGS])
        self.assertEqual(restore.kwargs["input"], before.encode())

    def test_a_reset_that_does_not_stick_also_restores_the_original(self):
        before = self.KEPT.replace("<map>\n", "<map>\n" + self.REMEMBERED)
        outcomes = [self.done(), self.done(before), self.done(), self.done("<map>\n"), self.done()]
        error, run = self.reset_with(*outcomes)
        self.assertIsInstance(error, RuntimeError)
        restore = run.call_args_list[4]
        self.assertEqual(restore.args[0][-3:], ["0", "tee", self.SETTINGS])
        self.assertEqual(restore.kwargs["input"], before.encode())

    def test_a_write_or_read_back_that_times_out_still_restores_the_original(self):
        # A hung adb raises instead of returning an exit code; the original file must still go back.
        before = self.KEPT.replace("<map>\n", "<map>\n" + self.REMEMBERED)
        timeout = subprocess.TimeoutExpired("adb shell su 0 tee", 15)
        for name, outcomes in [
            ("write", [self.done(), self.done(before), timeout, self.done()]),
            ("read back", [self.done(), self.done(before), self.done(), timeout, self.done()]),
        ]:
            with self.subTest(name), patch.object(device.subprocess, "run", side_effect=outcomes) as run:
                with self.assertRaises(subprocess.TimeoutExpired):
                    device.reset_app_settings("adb", "emulator-5554", "MarkorCreateNote")
                restore = run.call_args_list[-1]
                self.assertEqual(restore.args[0][-3:], ["0", "tee", self.SETTINGS])
                self.assertEqual(restore.kwargs["input"], before.encode())

    def test_the_tee_input_is_utf8_bytes(self):
        before = self.KEPT.replace(
            "<map>\n", '<map>\n    <string name="n">caf\u00e9</string>\n' + self.REMEMBERED
        )
        kept = before.replace(self.REMEMBERED, "")
        _, calls = self.reset_markor(before, kept)
        self.assertEqual(calls[2].kwargs["input"], kept.encode("utf-8"))
        self.assertFalse(calls[2].kwargs.get("text"))

    def test_recorder_rejects_physical_device(self):
        with self.assertRaises(ValueError):
            device.Recorder("unused", "physical-device", ".")

    def test_a_console_out_video_is_copied_and_timed_but_not_marked_as_reviewed(self):
        with self.temp() as tmp:
            avd = Path(tmp) / "test.avd"
            (avd / "console_out").mkdir(parents=True)
            recorder = device.Recorder("unused", "emulator-5554", tmp, avd)
            command_ok = (True, SimpleNamespace(stdout="OK\n", stderr=""))
            now = [100.0]  # a fake clock that only this test moves, however often it is read
            with (
                patch.object(recorder, "command", return_value=command_ok),
                patch.object(device.time, "monotonic", lambda: now[0]),
            ):
                recorder.start()
                now[0] = 500.0  # the episode took 400 s
                (avd / "console_out" / recorder.file_name).write_bytes(b"fixture-not-real-video")
                result = recorder.stop()
            self.assertEqual(result["run_seconds"], 400)
            self.assertTrue(result["present"])
            self.assertEqual((Path(tmp) / "recording.webm").read_bytes(), b"fixture-not-real-video")
            # Outside the run (older emulators): copied, and the emulator's own file is left alone.
            self.assertTrue((avd / "console_out" / recorder.file_name).is_file())
            self.assertIsNone(result["full_episode_visually_verified"])
            self.assertEqual(result["visual_review"], "pending")
            self.assertEqual(result["backend"], "emulator_console_webm")

    def test_recorder_uses_absolute_host_path_and_explicit_limit(self):
        with self.temp() as tmp:
            run_dir = Path(tmp) / "run"
            run_dir.mkdir()
            avd = Path(tmp) / "test.avd"
            avd.mkdir()
            recorder = device.Recorder("unused", "emulator-5554", run_dir, avd)
            target = None

            def emulator_command(args, **kwargs):
                nonlocal target
                self.assertEqual(args[:5], ["unused", "-s", "emulator-5554", "emu", "screenrecord"])
                if args[5] == "start":
                    self.assertEqual(args[6:8], ["--time-limit", str(device.MAX_RECORDING_SECONDS)])
                    target = Path(args[-1])
                    self.assertTrue(target.is_absolute())
                    self.assertEqual(target.parent, run_dir.resolve())
                else:
                    self.assertEqual(args[5], "stop")
                    self.assertEqual(Path(args[-1]), target)
                    target.write_bytes(b"emulator-wrote-this-file")
                return SimpleNamespace(returncode=0, stdout="OK\n", stderr="")

            with patch.object(device.subprocess, "run", side_effect=emulator_command):
                recorder.start()
                result = recorder.stop()
            self.assertTrue(result["present"])
            self.assertEqual((run_dir / "recording.webm").read_bytes(), b"emulator-wrote-this-file")
            # The emulator wrote into the run itself: one video, not two identical copies.
            self.assertEqual([path.name for path in run_dir.glob("*.webm")], ["recording.webm"])

    def test_recording_recovered_after_a_killed_worker_is_never_complete(self):
        with self.temp() as tmp:
            run_dir, avd = Path(tmp), Path(tmp) / "test.avd"
            avd.mkdir()
            target = run_dir / "agentic_tum_fixture.webm"
            (run_dir / "recording_state.json").write_text(
                json.dumps(
                    {
                        "output_path": str(target),
                        "file_name": target.name,
                        "avd_directory": str(avd),
                        "started": True,
                    }
                ),
                encoding="utf-8",
            )

            def emulator_command(args, **kwargs):
                if args[5] == "stop":
                    Path(args[-1]).write_bytes(b"partial-video")
                return SimpleNamespace(returncode=0, stdout="OK\n", stderr="")

            with patch.object(device.subprocess, "run", side_effect=emulator_command):
                result = device.recover_recording("unused", "emulator-5554", run_dir, avd)
            self.assertTrue(result["present"])
            self.assertTrue(result["recovered_after_interruption"])
            self.assertEqual(result["visual_review"], "incomplete")
            self.assertFalse(result["full_episode_visually_verified"])


if __name__ == "__main__":
    unittest.main()
