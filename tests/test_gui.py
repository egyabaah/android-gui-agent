"""Offline project tests: no emulator, model, or external services required."""
import copy
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch
from types import SimpleNamespace

ROOT = Path(__file__).resolve().parents[1]
TEST_TEMP = ROOT / "tests" / ".tmp"
TEST_TEMP.mkdir(parents=True, exist_ok=True)
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "agent"))

from core import GuiAgent, Observation, evaluate_episode, validate_action, observation_fingerprint
from demo_env import DemoEnvironment, FixturePolicy
from ollama_policy import OllamaPolicy, browser_protocol, protocol_schema
import ollama_policy
from evaluar_androidworld import make_plan, Recorder, require_emulator, collection_state, source_hash


class GuiTests(unittest.TestCase):
    def test_browser_form_is_hidden_until_five_advances(self):
        env = DemoEnvironment("BrowserMultiply", 101)
        for _ in range(5):
            observation = env.observe()
            self.assertEqual(len(observation.elements), 2)
            self.assertFalse(any(e["editable"] for e in observation.elements))
            with self.assertRaises(ValueError):
                env.execute({"action_type": "input_text", "index": 0, "text": "1"})
            env.execute({"action_type": "click", "index": 1})
        observation = env.observe()
        self.assertTrue(observation.elements[1]["editable"])
        self.assertEqual(observation.elements[2]["text"], "Submit")
        env.execute({"action_type": "input_text", "index": 1, "text": "1"})
        env.execute({"action_type": "click", "index": 2})
        self.assertEqual(len(env.observe().elements), 1)
        with self.assertRaises(ValueError):
            env.execute({"action_type": "click", "index": 2})

    def test_browser_phase_uses_receipt_even_when_factors_repeat(self):
        observation = Observation([{"text": "6", "editable": False}, {"text": "Click Me", "clickable": True}])
        history = [{"action": {"action_type": "remember_number", "slot": 1},
                    "result": {"remembered": 6, "slot": 1}}]
        self.assertEqual(browser_protocol(observation, history, {"1": 6})[:2],
                         ("advance_after_recording", "click"))
        history.append({"action": {"action_type": "click", "index": 1},
                        "result": {"executed": True}})
        self.assertEqual(browser_protocol(observation, history, {"1": 6}),
                         ("record_current_number", "remember_number", 2))
        history.append({"action": {"action_type": "remember_number", "slot": 3},
                        "result": {"error": "wrong slot"}})
        self.assertEqual(browser_protocol(observation, history, {"1": 6})[2], 2)

    def test_browser_navigation_ignores_foreign_numeric_badge_and_search_field(self):
        observation = Observation([{"text": "6"}, {"text": "Search", "editable": True}])
        self.assertEqual(browser_protocol(observation, [], {}), ("locate_task_screen", None, None))

    def test_android_submitted_click_requires_changed_observation(self):
        observation = Observation([{"text": "6", "editable": False}, {"text": "Click Me", "clickable": True}])
        history = [{"action": {"action_type": "click", "index": 1}, "result": {
            "submitted_to_environment": True, "before_observation_sha256": observation_fingerprint(observation)}}]
        self.assertEqual(browser_protocol(observation, history, {"1": 6})[:2], ("ambiguous_advance", "wait"))
        history.append({"action": {"action_type": "wait"}, "result": {"submitted_to_environment": True}})
        self.assertEqual(browser_protocol(observation, history, {"1": 6})[:2], ("ambiguous_advance", "wait"))
        clock_changed = copy.deepcopy(observation)
        clock_changed.elements.append({"text": "12:01", "class_name": "status_bar"})
        self.assertNotEqual(observation_fingerprint(clock_changed), observation_fingerprint(observation))
        self.assertEqual(browser_protocol(clock_changed, history, {"1": 6})[:2], ("ambiguous_advance", "wait"))
        truncated = [{"action": {"action_type": "wait"}, "result": {"submitted_to_environment": True}}]*12
        self.assertEqual(browser_protocol(observation, truncated, {"1": 6})[:2], ("ambiguous_advance", "wait"))
        changed = copy.deepcopy(observation)
        changed.elements[0]["text"] = "3"
        self.assertEqual(browser_protocol(changed, history, {"1": 6}), ("record_current_number", "remember_number", 2))

    def test_browser_policy_rejects_click_on_number_instead_of_button(self):
        env = DemoEnvironment("BrowserMultiply", 101)
        history = [{"action": {"action_type": "remember_number", "slot": 1},
                    "result": {"remembered": env.numbers[0], "slot": 1}}]
        response = {"message": {"content": '{"action_type":"click","index":0}'}}
        with patch.object(ollama_policy, "ollama_chat", return_value=response):
            with self.assertRaises(ValueError):
                OllamaPolicy("test", images=False, task_name="BrowserMultiply").decide(
                    env.goal, env.observe(), history, {"1": env.numbers[0]}, True)

    def test_browser_fifth_click_is_required_even_with_full_memory(self):
        env = DemoEnvironment("BrowserMultiply", 102)
        for _ in range(4):
            env.execute({"action_type": "click", "index": 1})
        scratch = {str(i+1): n for i, n in enumerate(env.numbers)}
        history = [{"action": {"action_type": "remember_number", "slot": 5},
                    "result": {"remembered": env.numbers[4], "slot": 5}}]
        response = {"message": {"content": '{"action_type":"status","goal_status":"infeasible"}'}}
        with patch.object(ollama_policy, "ollama_chat", return_value=response):
            with self.assertRaises(ValueError):
                OllamaPolicy("test", images=False, task_name="BrowserMultiply").decide(
                    env.goal, env.observe(), history, scratch, True)
        schema = protocol_schema("click", None, [1])
        self.assertEqual(len(schema["oneOf"]), 1)
        self.assertEqual(schema["oneOf"][0]["properties"]["action_type"]["const"], "click")

    def test_browser_form_requires_five_slots_and_python_product(self):
        env = DemoEnvironment("BrowserMultiply", 101)
        for _ in range(5):
            env.execute({"action_type": "click", "index": 1})
        self.assertEqual(browser_protocol(env.observe(), [], {})[1], "infeasible")
        scratch = {str(i+1): v for i, v in enumerate(env.numbers)}
        self.assertEqual(browser_protocol(env.observe(), [], scratch)[1], "type_product")
        import math
        env.execute({"action_type": "input_text", "index": 1, "text": str(math.prod(env.numbers))})
        self.assertEqual(browser_protocol(env.observe(), [], scratch)[1], "click")
        env.execute({"action_type": "click", "index": 2})
        self.assertEqual(browser_protocol(env.observe(), [], scratch)[0], "verify_success")

    def test_browser_policy_rejects_model_skipping_the_record_phase(self):
        env = DemoEnvironment("BrowserMultiply", 101)
        response = {"message": {"content": '{"action_type":"click","index":1}'}}
        with patch.object(ollama_policy, "ollama_chat", return_value=response):
            with self.assertRaises(ValueError):
                OllamaPolicy("test", images=False, task_name="BrowserMultiply").decide(
                    env.goal, env.observe(), [], {}, True)
        allowed = protocol_schema("remember_number", 2)["oneOf"]
        self.assertEqual(allowed[0]["properties"]["slot"], {"const": 2})

    def test_browser_sequence_matches_official_initial_number_and_fifth_click(self):
        env = DemoEnvironment("BrowserMultiply", 101)
        self.assertEqual(env.observe().elements[0]["text"], str(env.numbers[0]))
        for i in range(1, 5):
            env.execute({"action_type": "click", "index": 1})
            self.assertEqual(env.observe().elements[0]["text"], str(env.numbers[i]))
        env.execute({"action_type": "click", "index": 1})
        self.assertEqual(env.observe().elements[0]["text"], "Enter the product")

    def test_emulator_identity_must_match_selected_avd(self):
        outcomes = [SimpleNamespace(returncode=0, stdout="device\n"),
                    SimpleNamespace(returncode=0, stdout="PersonalAvd\nOK\n")]
        with patch("evaluar_androidworld.subprocess.run", side_effect=outcomes):
            with self.assertRaises(RuntimeError):
                require_emulator("unused", 5554, "AgenticTum_Disposable")
        with self.assertRaises(ValueError):
            require_emulator("unused", 5554, None)

    def test_missing_video_is_not_complete_evidence(self):
        report = collection_state([{"status": "evaluated", "recording": {"present": False}}])
        self.assertTrue(report["benchmark_evaluated"])
        self.assertFalse(report["recordings_collected"])
        self.assertFalse(report["deliverables_complete"])

    def test_code_hash_includes_transport_dependency(self):
        before = source_hash()
        original = Path.read_bytes
        def modified(path):
            contents = original(path)
            return contents + b"\n# simulated change" if path.name == "project_io.py" else contents
        with patch.object(Path, "read_bytes", modified):
            self.assertNotEqual(source_hash(), before)

    def test_recorder_bookkeeping_accepts_mocked_400_seconds_not_real_playback(self):
        with tempfile.TemporaryDirectory(dir=TEST_TEMP) as tmp:
            avd = Path(tmp)/"test.avd"
            (avd/"console_out").mkdir(parents=True)
            recorder = Recorder("unused", "emulator-5554", tmp, avd)
            command_ok = (True, SimpleNamespace(stdout="OK\n", stderr=""))
            with patch.object(recorder, "command", return_value=command_ok), patch("evaluar_androidworld.time.monotonic", side_effect=[100.0, 500.0]):
                recorder.start()
                (avd/"console_out"/recorder.file_name).write_bytes(b"fixture-not-real-video")
                result = recorder.stop()
            self.assertEqual(result["run_seconds"], 400)
            self.assertTrue(result["present"])
            self.assertIsNone(result["full_episode_visually_verified"])
            self.assertEqual(result["backend"], "emulator_console_webm")

    def test_recorder_uses_absolute_host_path_and_explicit_limit(self):
        with tempfile.TemporaryDirectory(dir=TEST_TEMP) as tmp:
            run_dir = Path(tmp)/"run"
            run_dir.mkdir()
            avd = Path(tmp)/"test.avd"
            avd.mkdir()
            recorder = Recorder("unused", "emulator-5554", run_dir, avd)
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

            with patch("evaluar_androidworld.subprocess.run", side_effect=emulator_command):
                recorder.start()
                result = recorder.stop()
            self.assertTrue(result["present"])
            self.assertEqual((run_dir/"recording.webm").read_bytes(), b"emulator-wrote-this-file")
    def test_action_bounds_and_types(self):
        obs = DemoEnvironment("MarkorCreateNote", 101).observe()
        for action in [{"action_type": "click", "index": -1}, {"action_type": "click", "index": True},
                       {"action_type": "click", "x": 700, "y": 0},
                       {"action_type": "input_text", "index": 2, "text": "bad"},
                       {"action_type": "open_app", "app_name": "Bank"},
                       {"action_type": "click", "index": 1, "x": 2},
                       {"action_type": "status", "goal_status": "complete", "unexpected": True},
                       {"action_type": "remember_number", "index": 0, "slot": 1}]:
            with self.assertRaises(ValueError, msg=str(action)):
                validate_action(action, obs, False)

    def test_claiming_done_does_not_create_success(self):
        class FalseDone:
            real_model = False
            def decide(self, *args):
                return {"action_type": "status", "goal_status": "complete"}, {"name": "fixture"}
        with tempfile.TemporaryDirectory(dir=TEST_TEMP) as tmp:
            env = DemoEnvironment("ContactsAddContact", 101)
            result = evaluate_episode(GuiAgent(env, FalseDone(), tmp), env.goal)
            self.assertTrue(result["agent_claimed_complete"])
            self.assertEqual(result["verifier_score"], 0)
            self.assertFalse(result["success"])

    def test_exact_observed_memory_and_arithmetic(self):
        with tempfile.TemporaryDirectory(dir=TEST_TEMP) as tmp:
            env = DemoEnvironment("BrowserMultiply", 101)
            agent = GuiAgent(env, FixturePolicy(), tmp, memory_math=True, max_steps=30)
            result = evaluate_episode(agent, env.goal)
            self.assertTrue(result["success"])
            self.assertEqual(list(agent.scratch.values()), env.numbers)
            self.assertEqual(result["real_model_calls"], 0)

    def test_base_exposes_injected_memory_failure(self):
        with tempfile.TemporaryDirectory(dir=TEST_TEMP) as tmp:
            env = DemoEnvironment("BrowserMultiply", 101)
            result = evaluate_episode(GuiAgent(env, FixturePolicy(), tmp, memory_math=False), env.goal)
            self.assertFalse(result["success"])

    def test_no_progress_stops_repeated_identical_action(self):
        class Repeat:
            real_model = False
            def decide(self, *args):
                return {"action_type": "wait"}, {"name": "repeat_fixture"}
        with tempfile.TemporaryDirectory(dir=TEST_TEMP) as tmp:
            env = DemoEnvironment("ContactsAddContact", 101)
            result = evaluate_episode(GuiAgent(env, Repeat(), tmp), env.goal)
            self.assertEqual(result["stop_reason"], "no_progress")
            self.assertEqual(result["steps"], 3)

    def test_step_budget_is_a_failure_when_task_remains_unfinished(self):
        with tempfile.TemporaryDirectory(dir=TEST_TEMP) as tmp:
            env = DemoEnvironment("ContactsAddContact", 101)
            result = evaluate_episode(GuiAgent(env, FixturePolicy(), tmp, max_steps=1), env.goal)
            self.assertEqual(result["stop_reason"], "step_budget")
            self.assertFalse(result["success"])

    def test_plan_is_18_pending_paired_trials(self):
        rows = make_plan()
        self.assertEqual(len(rows), 18)
        self.assertEqual({r["task"] for r in rows}, {"ContactsAddContact", "MarkorCreateNote", "MarkorCreateNoteAndSms"})
        self.assertEqual({r["variant"] for r in rows}, {"baseline", "evidence_state"})
        self.assertTrue(all(r["success"] is None and r["verifier_score"] is None for r in rows))
        for task in {r["task"] for r in rows}:
            base = [r["seed"] for r in rows if r["task"] == task and r["variant"] == "baseline"]
            improved = [r["seed"] for r in rows if r["task"] == task and r["variant"] == "evidence_state"]
            self.assertEqual(base, improved)

    def test_recorder_rejects_physical_device(self):
        with self.assertRaises(ValueError):
            Recorder("unused", "physical-device", ".")



if __name__ == "__main__":
    unittest.main()
