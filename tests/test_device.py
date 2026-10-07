"""Device helpers (adb identity, console recorder) with faked subprocess calls only."""

import json
import sys
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from gui_agent import device  # noqa: E402


class DeviceTests(unittest.TestCase):
    def temp(self):
        return tempfile.TemporaryDirectory(dir=ROOT / "tests" / ".tmp")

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

    def test_recorder_rejects_physical_device(self):
        with self.assertRaises(ValueError):
            device.Recorder("unused", "physical-device", ".")

    def test_recorder_bookkeeping_accepts_mocked_400_seconds_not_real_playback(self):
        with self.temp() as tmp:
            avd = Path(tmp) / "test.avd"
            (avd / "console_out").mkdir(parents=True)
            recorder = device.Recorder("unused", "emulator-5554", tmp, avd)
            command_ok = (True, SimpleNamespace(stdout="OK\n", stderr=""))
            with (
                patch.object(recorder, "command", return_value=command_ok),
                patch.object(device.time, "monotonic", side_effect=[100.0, 500.0]),
            ):
                recorder.start()
                (avd / "console_out" / recorder.file_name).write_bytes(b"fixture-not-real-video")
                result = recorder.stop()
            self.assertEqual(result["run_seconds"], 400)
            self.assertTrue(result["present"])
            # Outside the run (older emulators): copied, and the emulator's own file is left alone.
            self.assertTrue((avd / "console_out" / recorder.file_name).is_file())
            self.assertIsNone(result["full_episode_visually_verified"])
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
                    self.assertEqual(args[6:8], ["--time-limit", "14400"])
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
