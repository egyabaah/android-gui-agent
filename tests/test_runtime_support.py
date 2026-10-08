"""Local-only durability and watchdog tests; no emulator or network calls."""

import json
import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
TEST_TEMP = ROOT / "tests" / ".tmp"
TEST_TEMP.mkdir(parents=True, exist_ok=True)
sys.path.insert(0, str(ROOT / "src"))
from gui_agent.supervisor import ExclusiveEmulatorLock, PhaseMonitor, append_event, atomic_json, supervise


class RuntimeSupportTests(unittest.TestCase):
    def test_atomic_json_and_durable_events(self):
        with tempfile.TemporaryDirectory(dir=TEST_TEMP) as tmp:
            target = Path(tmp) / "state.json"
            atomic_json(target, {"state": "one"})
            atomic_json(target, {"state": "two"})
            self.assertEqual(json.loads(target.read_text(encoding="utf-8")), {"state": "two"})
            self.assertEqual(list(Path(tmp).glob("*.tmp")), [])
            events = Path(tmp) / "events.jsonl"
            append_event(events, {"phase": "one"})
            append_event(events, {"phase": "two"})
            self.assertEqual(
                [json.loads(line)["phase"] for line in events.read_text().splitlines()], ["one", "two"]
            )

    def test_atomic_json_retries_a_replace_that_a_reader_briefly_blocks(self):
        # Windows refuses os.replace while another process has the target open (issue #14).
        with tempfile.TemporaryDirectory(dir=TEST_TEMP) as tmp:
            target = Path(tmp) / "current_phase.json"
            atomic_json(target, {"phase": "one"})
            real_replace, calls = os.replace, []

            def blocked_once(source, destination):
                calls.append(destination)
                if len(calls) == 1:
                    raise PermissionError(13, "The process cannot access the file")
                return real_replace(source, destination)

            with mock.patch("gui_agent.supervisor.os.replace", side_effect=blocked_once):
                atomic_json(target, {"phase": "two"})
            self.assertEqual(len(calls), 2)
            self.assertEqual(json.loads(target.read_text(encoding="utf-8")), {"phase": "two"})
            self.assertEqual(list(Path(tmp).glob("*.tmp")), [])

    def test_atomic_json_gives_up_when_the_target_stays_locked(self):
        with tempfile.TemporaryDirectory(dir=TEST_TEMP) as tmp:
            target = Path(tmp) / "state.json"
            with mock.patch("gui_agent.supervisor.os.replace", side_effect=PermissionError(13, "locked")):
                with self.assertRaises(PermissionError):
                    atomic_json(target, {"state": "never written"})
            self.assertFalse(target.exists())
            self.assertEqual(list(Path(tmp).glob("*.tmp")), [])

    def test_exclusive_lock_release_only_by_owner(self):
        with tempfile.TemporaryDirectory(dir=TEST_TEMP) as tmp:
            owner = ExclusiveEmulatorLock("emulator-5554", tmp).acquire()
            contender = ExclusiveEmulatorLock("emulator-5554", tmp)
            with self.assertRaises(FileExistsError):
                contender.acquire()
            imposter = ExclusiveEmulatorLock("emulator-5554", tmp)
            imposter.token = "different"
            with self.assertRaises(RuntimeError):
                imposter.release()
            self.assertTrue(owner.path.exists())
            owner.release()
            self.assertFalse(owner.path.exists())
            contender.acquire().release()

    def test_quarantine_survives_context_exit_and_blocks_automatic_reuse(self):
        with tempfile.TemporaryDirectory(dir=TEST_TEMP) as tmp:
            lock = ExclusiveEmulatorLock("emulator-5556", tmp)
            with self.assertRaises(ValueError):
                with lock:
                    raise ValueError("secret exception contents")
            record = json.loads(lock.path.read_text(encoding="utf-8"))
            self.assertEqual(record["state"], "quarantined")
            self.assertEqual(record["reason"], "ValueError")
            self.assertNotIn("secret exception contents", lock.path.read_text(encoding="utf-8"))
            with self.assertRaises(RuntimeError):
                lock.release()
            with self.assertRaises(FileExistsError):
                ExclusiveEmulatorLock("emulator-5556", tmp).acquire()

    def test_phase_monitor_reports_idle_and_safe_exception_type(self):
        with tempfile.TemporaryDirectory(dir=TEST_TEMP) as tmp:
            monitor = PhaseMonitor(tmp)
            self.assertEqual(monitor.call("observe", 3, lambda: 42), 42)
            state = json.loads(monitor.path.read_text(encoding="utf-8"))
            self.assertEqual(state["phase"], "idle")
            self.assertEqual(state["last_phase"], "observe")
            with self.assertRaises(ValueError):
                monitor.call("policy_start", 3, lambda: (_ for _ in ()).throw(ValueError("secret")))
            state = json.loads(monitor.path.read_text(encoding="utf-8"))
            self.assertEqual(state["error_type"], "ValueError")
            self.assertIsInstance(state["policy_started_monotonic"], float)
            self.assertNotIn("secret", monitor.path.read_text(encoding="utf-8"))
            monitor.call("policy_end", 1, lambda: None)
            state = json.loads(monitor.path.read_text(encoding="utf-8"))
            self.assertIsInstance(state["policy_finished_monotonic"], float)
            self.assertGreaterEqual(state["policy_finished_monotonic"], state["policy_started_monotonic"])

    def test_supervise_normal_exit_and_log(self):
        with tempfile.TemporaryDirectory(dir=TEST_TEMP) as tmp:
            result = supervise(
                [sys.executable, "-c", "print('worker-ok')"], tmp, attempt_seconds=3, policy_seconds=2
            )
            self.assertEqual(result["exitcode"], 0)
            self.assertFalse(result["timed_out"])
            self.assertEqual(result["stop_reason"], "completed")
            self.assertIn("worker-ok", (Path(tmp) / "worker.log").read_text())

    def test_supervise_hard_stops_attempt_timeout_without_retry(self):
        with tempfile.TemporaryDirectory(dir=TEST_TEMP) as tmp:
            result = supervise(
                [sys.executable, "-c", "import time; time.sleep(10)"],
                tmp,
                attempt_seconds=0.3,
                policy_seconds=2,
            )
            self.assertTrue(result["timed_out"])
            self.assertEqual(result["stop_reason"], "attempt_timeout")
            self.assertNotEqual(result["exitcode"], 0)
            self.assertLess(result["elapsed_seconds"], 3)

    def test_policy_deadline_starts_at_policy_phase(self):
        with tempfile.TemporaryDirectory(dir=TEST_TEMP) as tmp:
            code = (
                "import sys,time; sys.path.insert(0,sys.argv[1]); "
                "from gui_agent.supervisor import PhaseMonitor; "
                "PhaseMonitor(sys.argv[2]).call('policy_start', 5, time.sleep, 10)"
            )
            result = supervise(
                [sys.executable, "-c", code, str(ROOT / "src"), tmp],
                tmp,
                attempt_seconds=3,
                policy_seconds=0.3,
            )
            self.assertTrue(result["timed_out"])
            self.assertEqual(result["stop_reason"], "policy_timeout")
            self.assertEqual(result["phase"], "policy_start")
            self.assertLess(result["elapsed_seconds"], 3)

    def test_active_phase_deadline_is_lower_than_attempt_budget(self):
        with tempfile.TemporaryDirectory(dir=TEST_TEMP) as tmp:
            code = (
                "import sys,time; sys.path.insert(0,sys.argv[1]); "
                "from gui_agent.supervisor import PhaseMonitor; "
                "PhaseMonitor(sys.argv[2]).call('observe', 0.2, time.sleep, 10)"
            )
            result = supervise(
                [sys.executable, "-c", code, str(ROOT / "src"), tmp], tmp, attempt_seconds=3, policy_seconds=2
            )
            self.assertTrue(result["timed_out"])
            self.assertEqual(result["stop_reason"], "phase_timeout")
            self.assertEqual(result["phase"], "observe")

    def test_policy_end_excludes_bounded_cleanup_from_policy_budget(self):
        with tempfile.TemporaryDirectory(dir=TEST_TEMP) as tmp:
            code = (
                "import sys,time; sys.path.insert(0,sys.argv[1]); "
                "from gui_agent.supervisor import PhaseMonitor; "
                "m=PhaseMonitor(sys.argv[2]); "
                "m.call('policy_start',1,lambda:None); "
                "m.call('policy_end',1,lambda:None); time.sleep(2.0)"
            )
            result = supervise(
                [sys.executable, "-c", code, str(ROOT / "src"), tmp],
                tmp,
                attempt_seconds=8,
                policy_seconds=1.5,
            )
            self.assertFalse(result["timed_out"])
            self.assertEqual(result["exitcode"], 0)

    def test_a_briefly_unreadable_phase_file_is_read_again(self):
        # On Windows a read can collide with the worker's os.replace of the phase file (issue #14).
        with tempfile.TemporaryDirectory(dir=TEST_TEMP) as tmp:
            real_read, failures = Path.read_text, []

            def unreadable_once(path, *args, **kwargs):
                if path.name == "current_phase.json" and not failures:
                    failures.append(path)
                    raise PermissionError(13, "The process cannot access the file")
                return real_read(path, *args, **kwargs)

            with mock.patch.object(Path, "read_text", unreadable_once):
                result = supervise(
                    [sys.executable, "-c", "import time; time.sleep(0.5)"],
                    tmp,
                    attempt_seconds=10,
                    policy_seconds=5,
                )
            self.assertEqual(len(failures), 1)
            self.assertEqual(result["stop_reason"], "completed", result)

    def test_a_phase_file_that_stays_unreadable_stops_the_worker(self):
        with tempfile.TemporaryDirectory(dir=TEST_TEMP) as tmp:
            real_read = Path.read_text

            def unreadable(path, *args, **kwargs):
                if path.name == "current_phase.json":
                    raise PermissionError(13, "The process cannot access the file")
                return real_read(path, *args, **kwargs)

            with mock.patch.object(Path, "read_text", unreadable):
                result = supervise(
                    [sys.executable, "-c", "import time; time.sleep(10)"],
                    tmp,
                    attempt_seconds=8,
                    policy_seconds=5,
                )
            self.assertEqual(result["stop_reason"], "phase_monitor_invalid")
            self.assertFalse(result["timed_out"])

    def test_corrupt_phase_file_stops_worker_without_retry(self):
        with tempfile.TemporaryDirectory(dir=TEST_TEMP) as tmp:
            code = "import pathlib,sys,time; pathlib.Path(sys.argv[1]).write_text('bad-json'); time.sleep(10)"
            phase = str(Path(tmp) / "current_phase.json")
            result = supervise([sys.executable, "-c", code, phase], tmp, attempt_seconds=3, policy_seconds=2)
            self.assertEqual(result["stop_reason"], "phase_monitor_invalid")
            self.assertNotEqual(result["exitcode"], 0)


if __name__ == "__main__":
    unittest.main()
