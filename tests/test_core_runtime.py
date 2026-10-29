"""Offline checks for the shared GUI runtime and Android action boundary."""

import json
import sys
import tempfile
import time
import types
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(
    0, str(Path(__file__).resolve().parent)
)  # so "python -m unittest tests.<module>" finds support
from support import ROOT, TEST_TMP

sys.path.insert(0, str(ROOT / "src"))
from gui_agent.agent import (
    ActionOutcomeUnknown,
    ActionRefused,
    GuiAgent,
    Observation,
    evaluate_episode,
    observation_id,
    validate_action,
)
from gui_agent.android_env import AndroidWorldEnvironment, device_typed, serialize_elements
from gui_agent.policy import InvalidAnswer, ModelPolicy
from gui_agent.providers import ProviderResponseError


class Environment:
    def __init__(self, score=0):
        self.value, self.score, self.actions, self.verifications = "first", score, [], 0

    def observe(self):
        return Observation(
            [{"text": self.value, "editable": True, "enabled": True, "resource_id": "value"}], 100, 100
        )

    def execute(self, action):
        self.actions.append(action)
        self.value = action.get("text", self.value)
        return {"submitted_to_environment": True}

    def verify(self):
        self.verifications += 1
        if isinstance(self.score, Exception):
            raise self.score
        return self.score


class UnknownOutcome(Environment):
    """A UI action whose outcome is unknown. The screen after it shows other pixels, or cannot be read."""

    def __init__(self, after_error=None):
        super().__init__()
        self.after_error, self.last = after_error, None

    def observe(self):
        if self.actions and self.after_error:
            raise self.after_error
        observation = super().observe()
        observation.image_bytes = b"after" if self.actions else b"before"
        self.last = observation
        return observation

    def execute(self, action):
        self.actions.append(action)
        raise ActionOutcomeUnknown("unknown")


class SequencePolicy:
    real_model = False

    def __init__(self, actions):
        self.actions, self.history = iter(actions), []

    def decide(self, goal, observation, history, status=None):
        self.history.append(history)
        return next(self.actions), {"name": "fixture"}


class RuntimeTests(unittest.TestCase):
    def test_both_model_variants_receive_identical_observation_history(self):
        seen = {}
        for variant in ("baseline", "evidence_state"):

            class Backend:
                name, model = "fixture", "fixture-model"
                kind = variant

                def complete(self, messages, schema, image, metadata):
                    context = json.loads(messages[-1]["content"])
                    if len(messages) > 2:
                        # The observed side of the transcript: replayed user turns and the current context
                        # (previous_evidence aside, which only evidence_state fills). Answers differ by design.
                        replayed = [m["content"] for m in messages[1:-1] if m["role"] == "user"]
                        current = {key: value for key, value in context.items() if key != "previous_evidence"}
                        seen[self.kind] = (replayed, current)
                    action = {key: None for key in schema["properties"]}
                    action["action_type"] = "wait"
                    if self.kind == "evidence_state":
                        action["evidence_state"] = {
                            "observation_id": context["observation_id"],
                            "observed_element_indices": [0],
                            "reason": "Visible value",
                            "expected_postcondition": "Screen remains available",
                            "previous_postcondition": "unknown"
                            if context.get("previous_evidence")
                            else "not_applicable",
                            "previous_postcondition_reason": "Fixture assessment",
                            "resolved_issues": [],
                            "completion_checklist": [],
                        }
                    metadata["request_count"] = 1
                    metadata["actual_model"] = self.model
                    return json.dumps(action)

            with tempfile.TemporaryDirectory(dir=TEST_TMP) as tmp:
                env = Environment()
                result = evaluate_episode(
                    GuiAgent(env, ModelPolicy(Backend(), variant=variant, images=False), tmp, max_steps=2),
                    "goal",
                )
                self.assertEqual(result["errors"], 0)
                self.assertEqual(result["ui_actions"], 2)
        self.assertEqual(seen["baseline"], seen["evidence_state"])
        self.assertIn("first", json.loads(seen["baseline"][0][0])["observation_text"])

    def test_history_retains_bounded_prior_observation_and_identity(self):
        for variant in ("baseline", "evidence_state"):
            with self.subTest(variant=variant), tempfile.TemporaryDirectory(dir=TEST_TMP) as tmp:
                env = Environment()
                policy = SequencePolicy(
                    [
                        {"action_type": "input_text", "index": 0, "text": "second"},
                        {"action_type": "status", "goal_status": "complete"},
                    ]
                )
                result = evaluate_episode(GuiAgent(env, policy, tmp), "goal")
                self.assertTrue(result["agent_claimed_complete"])
                previous = policy.history[1][0]
                self.assertIn("first", previous["observation_text"])
                self.assertEqual(len(previous["observation_id"]), 64)
                # The model's own answer is replayed in place of the parsed action (None for this fixture).
                self.assertIn("answer", previous)
                self.assertNotIn("action", previous)
                self.assertEqual(previous["result"]["submitted_to_environment"], True)
                self.assertNotIn("screenshot", previous)

    def test_refusals_cost_refusal_slots_and_real_errors_cost_error_slots(self):
        # In the OsmAndTrack runs, stale-screen refusals, an uncited coordinate tap and an issue resolved
        # twice ended episodes whose route was complete (docs/osmand-exploration.md). Nothing of these
        # reached the device, so they get their own, larger budget.
        class StaleTarget(Environment):
            def execute(self, action):
                raise ActionRefused("The screen changed since this observation, so the action was not sent.")

        class Refusing:
            real_model = False

            def decide(self, *args):
                raise InvalidAnswer("Provider action was malformed or invalid: index 900", {})

        class Failing:
            real_model = False

            def decide(self, *args):
                raise ProviderResponseError("HTTP 400: the endpoint rejected the request", {})

        click = {"action_type": "click", "index": 0}
        disabled = Environment()
        disabled.observe = lambda: Observation([{"text": "Save", "enabled": False}], 100, 100)
        refusing_cases = [
            ("stale target", StaleTarget(), SequencePolicy([click] * 9)),
            ("invalid answer", Environment(), Refusing()),
            ("disabled target", disabled, SequencePolicy([click] * 9)),
        ]
        for name, env, policy in refusing_cases:
            with self.subTest(name), tempfile.TemporaryDirectory(dir=TEST_TMP) as tmp:
                # max_no_progress above the refusal budget, so the repeated click is not stopped first.
                agent = GuiAgent(env, policy, tmp, max_errors=3, max_refusals=4, max_no_progress=9)
                result = evaluate_episode(agent, "goal")
                trace = [json.loads(line) for line in (Path(tmp) / "trace.jsonl").read_text().splitlines()]
                self.assertEqual(
                    (result["stop_reason"], result["refusals"], result["errors"]), ("refusal_budget", 4, 0)
                )
                self.assertTrue(all(step["result"]["refused"] for step in trace))
                self.assertEqual(env.actions, [])
        with tempfile.TemporaryDirectory(dir=TEST_TMP) as tmp:
            agent = GuiAgent(Environment(), Failing(), tmp, max_errors=3, max_refusals=4)
            result = evaluate_episode(agent, "goal")
            self.assertEqual(
                (result["stop_reason"], result["refusals"], result["errors"]), ("error_budget", 0, 3)
            )
        with self.assertRaises(ValueError):
            GuiAgent(Environment(), Failing(), TEST_TMP, max_refusals=0)

    def test_provider_error_retains_response_metadata_and_physical_count(self):
        class BadPolicy:
            real_model = True

            def decide(self, *args):
                raise ProviderResponseError(
                    "malformed",
                    {
                        "raw_output": "{bad",
                        "usage": {"input_tokens": 4},
                        "actual_model": "actual",
                        "request_count": 1,
                    },
                )

        with tempfile.TemporaryDirectory(dir=TEST_TMP) as tmp:
            env = Environment()
            result = evaluate_episode(GuiAgent(env, BadPolicy(), tmp, max_errors=1), "goal")
            trace = json.loads((Path(tmp) / "trace.jsonl").read_text(encoding="utf-8"))
            self.assertEqual(trace["model"]["raw_output"], "{bad")
            self.assertEqual(result["real_model_calls"], 1)
            self.assertEqual(result["stop_reason"], "error_budget")

    def test_an_exception_the_step_does_not_record_still_leaves_its_trace_line(self):
        # Only ValueError, OSError, RuntimeError, KeyError and TypeError become recorded errors. Anything
        # else (a bug, say) leaves step() unchanged, but the step's trace line and checkpoint are written
        # first, so the in-flight state survives.
        class Bug(Exception):
            pass

        class BrokenPolicy:
            real_model = False

            def decide(self, *args):
                raise Bug("unexpected")

        with tempfile.TemporaryDirectory(dir=TEST_TMP) as tmp:
            agent = GuiAgent(Environment(), BrokenPolicy(), tmp)
            with self.assertRaises(Bug):
                agent.step("goal")
            lines = (Path(tmp) / "trace.jsonl").read_text(encoding="utf-8").splitlines()
            checkpoint = json.loads((Path(tmp) / "step_in_progress.json").read_text(encoding="utf-8"))
        self.assertEqual(len(lines), 1)
        record = json.loads(lines[0])
        self.assertEqual(record["status"], "deciding")
        self.assertIn("wall_seconds", record)
        self.assertEqual(checkpoint, record)
        self.assertEqual(agent.errors, 0)

    def test_verifier_is_independent_of_claim_and_preserves_partial_or_unknown(self):
        complete = [{"action_type": "status", "goal_status": "complete"}]
        for score, expected in (
            (0.5, False),
            (1, True),
            (float("nan"), None),
            (RuntimeError("unavailable"), None),
        ):
            with self.subTest(score=score), tempfile.TemporaryDirectory(dir=TEST_TMP) as tmp:
                env = Environment(score)
                result = evaluate_episode(GuiAgent(env, SequencePolicy(complete), tmp), "goal")
                self.assertEqual(result["verifier_success"], expected)
                self.assertEqual(result["success"], expected)
                self.assertEqual(env.verifications, 1)
                self.assertEqual(result["verifier_score"], score if score in (0.5, 1) else None)

    def test_model_ui_and_time_budgets_stop_without_replay(self):
        class Model:
            real_model = True

            def decide(self, *args):
                time.sleep(0.05)  # a real request takes time; Windows clocks tick every ~16 ms
                return {"action_type": "wait"}, {"request_count": 1}

        for limits, reason in (
            ({"max_model_requests": 1}, "model_request_budget"),
            ({"max_ui_actions": 1}, "ui_action_budget"),
            ({"max_episode_seconds": 0.000001}, "episode_time_budget"),
        ):
            with self.subTest(reason=reason), tempfile.TemporaryDirectory(dir=TEST_TMP) as tmp:
                env = Environment()
                result = evaluate_episode(GuiAgent(env, Model(), tmp, **limits), "goal")
                self.assertEqual(result["stop_reason"], reason)
                self.assertLessEqual(len(env.actions), 1)

    def test_budgets_crossed_during_the_model_call_stop_before_acting(self):
        # The pre-step checks pass; the model call itself uses up the budget, so nothing may run.
        clock = [0.0]

        class Model:
            real_model = True

            def __init__(self, requests, seconds):
                self.requests, self.seconds = requests, seconds

            def decide(self, *args):
                clock[0] += self.seconds
                return {"action_type": "wait"}, {"request_count": self.requests}

        fake_time = types.SimpleNamespace(monotonic=lambda: clock[0], perf_counter=time.perf_counter)
        for model, limits, reason in (
            (Model(2, 0), {"max_model_requests": 1}, "model_request_budget"),
            (Model(1, 10), {"max_episode_seconds": 5}, "episode_time_budget"),
        ):
            clock[0] = 0.0
            with (
                self.subTest(reason=reason),
                tempfile.TemporaryDirectory(dir=TEST_TMP) as tmp,
                patch("gui_agent.agent.time", fake_time),
            ):
                env = Environment()
                result = evaluate_episode(GuiAgent(env, model, tmp, **limits), "goal")
                self.assertEqual(result["stop_reason"], reason)
                self.assertEqual(env.actions, [])

    def test_unknown_submission_stops_without_replaying(self):
        with tempfile.TemporaryDirectory(dir=TEST_TMP) as tmp:
            env = UnknownOutcome()
            policy = SequencePolicy([{"action_type": "wait"}, {"action_type": "wait"}])
            result = evaluate_episode(GuiAgent(env, policy, tmp), "goal")
            self.assertEqual(result["stop_reason"], "action_outcome_unknown")
            self.assertEqual(len(env.actions), 1)
            self.assertEqual(result["ui_actions"], 1)
            trace = json.loads((Path(tmp) / "trace.jsonl").read_text(encoding="utf-8"))
            # The screen after the possibly submitted action is kept as evidence, apart from the one before.
            self.assertEqual(trace["post_unknown_observation_id"], observation_id(env.last))
            self.assertNotEqual(trace["post_unknown_observation_id"], trace["observation_id"])
            self.assertEqual(trace["post_unknown_screenshot"], "screen_001_after_unknown.png")
            self.assertEqual((Path(tmp) / "screen_001_after_unknown.png").read_bytes(), b"after")
            self.assertEqual((Path(tmp) / "screen_001.png").read_bytes(), b"before")

    def test_a_failed_observation_after_an_unknown_submission_is_recorded_by_class_name(self):
        # The unknown outcome is the finding. Failing to look at the screen afterwards must not hide it.
        with tempfile.TemporaryDirectory(dir=TEST_TMP) as tmp:
            env = UnknownOutcome(after_error=OSError("adb offline"))
            policy = SequencePolicy([{"action_type": "wait"}, {"action_type": "wait"}])
            result = evaluate_episode(GuiAgent(env, policy, tmp), "goal")
            self.assertEqual(result["stop_reason"], "action_outcome_unknown")
            self.assertEqual(len(env.actions), 1)
            trace = json.loads((Path(tmp) / "trace.jsonl").read_text(encoding="utf-8"))
            self.assertEqual(trace["post_unknown_observation_error"], "OSError")
            for key in ("post_unknown_observation", "post_unknown_observation_id", "post_unknown_screenshot"):
                self.assertNotIn(key, trace)
            self.assertFalse(list(Path(tmp).glob("*_after_unknown.*")))

    def test_count_limits_must_be_positive_integers(self):
        # bool is a subclass of int and 2.0 == 2: a looser check would take either for a budget.
        required = ("max_steps", "max_errors", "max_no_progress")
        optional = ("max_model_requests", "max_ui_actions")  # None means "no limit"
        with tempfile.TemporaryDirectory(dir=TEST_TMP) as tmp:
            for name in required + optional:
                for bad in (0, -1, True, 2.0, "3", *([None] if name in required else [])):
                    with (
                        self.subTest(name=name, value=bad),
                        self.assertRaisesRegex(ValueError, "positive integers"),
                    ):
                        GuiAgent(Environment(), SequencePolicy([]), tmp, **{name: bad})
            smallest = dict.fromkeys(required + optional, 1)
            agent = GuiAgent(Environment(), SequencePolicy([]), tmp, **smallest)
            self.assertEqual({name: getattr(agent, name) for name in smallest}, smallest)
            unlimited = GuiAgent(
                Environment(), SequencePolicy([]), tmp, max_model_requests=None, max_ui_actions=None
            )
            self.assertEqual((unlimited.max_model_requests, unlimited.max_ui_actions), (None, None))

    def test_episode_time_limit_must_be_finite_and_positive(self):
        nan, inf = float("nan"), float("inf")
        with tempfile.TemporaryDirectory(dir=TEST_TMP) as tmp:
            for bad in (0, -1, True, nan, inf, -inf, "5"):
                with self.subTest(value=bad), self.assertRaisesRegex(ValueError, "finite and positive"):
                    GuiAgent(Environment(), SequencePolicy([]), tmp, max_episode_seconds=bad)
            for good in (None, 0.5, 5):
                with self.subTest(value=good):
                    agent = GuiAgent(Environment(), SequencePolicy([]), tmp, max_episode_seconds=good)
                    self.assertEqual(agent.max_episode_seconds, good)

    def test_action_bounds_and_types(self):
        observation = Observation(
            [
                {"text": "Name", "editable": True, "enabled": True},
                {"text": "Save", "clickable": True, "enabled": True},
                {"text": "Read-only label", "enabled": True},
            ]
        )
        for action in [
            {"action_type": "click", "index": -1},
            {"action_type": "click", "index": True},
            {"action_type": "click", "x": 1080, "y": 0},
            {"action_type": "input_text", "index": 2, "text": "bad"},
            {"action_type": "open_app", "app_name": "Bank"},
            {"action_type": "click", "index": 1, "x": 2},
            {"action_type": "status", "goal_status": "complete", "unexpected": True},
            {"action_type": "remember_number", "index": 0, "slot": 1},
        ]:
            with self.subTest(action=action), self.assertRaises(ValueError):
                validate_action(action, observation)

    def test_each_action_type_is_accepted_when_valid(self):
        observation = Observation(
            [{"text": "Name", "editable": True, "enabled": True, "bounds": [0, 0, 10, 10]}]
        )
        for action in [
            {"action_type": "click", "index": 0},
            {"action_type": "click", "x": 5, "y": 5},
            {"action_type": "input_text", "index": 0, "text": "Ada"},
            {"action_type": "open_app", "app_name": "Simple SMS Messenger"},
            {"action_type": "scroll", "direction": "down"},
            {"action_type": "navigate_back"},
            {"action_type": "navigate_home"},
            {"action_type": "keyboard_enter"},
            {"action_type": "wait"},
            {"action_type": "status", "goal_status": "infeasible"},
        ]:
            with self.subTest(action=action):
                self.assertEqual(validate_action(action, observation), action)

    def test_each_rejection_names_its_reason(self):
        observation = Observation(
            [
                {"text": "Off", "enabled": False, "bounds": [0, 0, 10, 10]},
                {"text": "Hidden", "enabled": True, "editable": True, "bounds": None},
                {"text": "Name", "enabled": True, "editable": True, "bounds": [0, 0, 10, 10]},
            ]
        )
        cases = [
            ("not a dict", ["click"], "JSON object"),
            ("disabled target", {"action_type": "click", "index": 0}, "disabled"),
            ("no on-screen bounds", {"action_type": "click", "index": 1}, "no on-screen bounds"),
            (
                "typing into no bounds",
                {"action_type": "input_text", "index": 1, "text": "x"},
                "no on-screen bounds",
            ),
            ("text too long", {"action_type": "input_text", "index": 2, "text": "x" * 4001}, "1 to 4000"),
            ("bad direction", {"action_type": "scroll", "direction": "sideways"}, "direction"),
            ("bad goal status", {"action_type": "status", "goal_status": "done"}, "goal_status"),
            ("non-string action type", {"action_type": ["click"]}, "Unknown action type"),
            ("non-string direction", {"action_type": "scroll", "direction": ["up"]}, "direction"),
            ("non-string goal status", {"action_type": "status", "goal_status": {"x": 1}}, "goal_status"),
            ("app outside the project", {"action_type": "open_app", "app_name": "Chrome"}, "project's apps"),
        ]
        for name, action, reason in cases:
            with self.subTest(name), self.assertRaisesRegex(ValueError, reason):
                validate_action(action, observation)

    def test_claiming_done_does_not_create_success(self):
        with tempfile.TemporaryDirectory(dir=TEST_TMP) as tmp:
            policy = SequencePolicy([{"action_type": "status", "goal_status": "complete"}])
            result = evaluate_episode(GuiAgent(Environment(score=0), policy, tmp), "goal")
            self.assertTrue(result["agent_claimed_complete"])
            self.assertEqual(result["verifier_score"], 0)
            self.assertFalse(result["success"])

    def test_no_progress_stops_repeated_identical_action(self):
        with tempfile.TemporaryDirectory(dir=TEST_TMP) as tmp:
            policy = SequencePolicy([{"action_type": "wait"}] * 5)
            result = evaluate_episode(GuiAgent(Environment(), policy, tmp), "goal")
            self.assertEqual(result["stop_reason"], "no_progress")
            self.assertEqual(result["steps"], 3)

    def test_step_budget_is_a_failure_when_task_remains_unfinished(self):
        with tempfile.TemporaryDirectory(dir=TEST_TMP) as tmp:
            policy = SequencePolicy([{"action_type": "wait"}])
            result = evaluate_episode(GuiAgent(Environment(), policy, tmp, max_steps=1), "goal")
            self.assertEqual(result["stop_reason"], "step_budget")
            self.assertFalse(result["success"])

    def test_simple_sms_messenger_is_allowed(self):
        action = {"action_type": "open_app", "app_name": "Simple SMS Messenger"}
        self.assertEqual(validate_action(action, Environment().observe()), action)


def element(text):
    """A stand-in for AndroidWorld's UIElement with the fields serialize_elements reads."""
    box = types.SimpleNamespace(x_min=0, y_min=0, x_max=10, y_max=10)
    return types.SimpleNamespace(
        bbox_pixels=box,
        text=text,
        content_description=None,
        hint_text=None,
        class_name="android.widget.Button",
        is_editable=False,
        is_clickable=True,
        is_enabled=True,
        is_focused=False,
        resource_id=text.lower(),
    )


class AdapterTests(unittest.TestCase):
    def test_an_unlabeled_element_shows_its_short_view_id_name(self):
        # Simple SMS Messenger's check mark: no text, no description, only a view ID.
        icon = element("")
        icon.resource_name = "com.simplemobiletools.smsmessenger:id/new_conversation_confirm"
        labeled = element("Save")
        labeled.resource_name = "net.gsantner.markor:id/save"
        described = element("")
        described.content_description, described.resource_name = "Add", "com.arduia.expense:id/fb_main_add"
        bare = element("")
        bare.resource_name = None
        odd = element("")
        odd.resource_name = "no-id-separator"
        rows = serialize_elements([icon, labeled, described, bare, odd])
        self.assertEqual(
            [row["resource_id"] for row in rows], ["new_conversation_confirm", None, None, None, None]
        )
        self.assertNotIn("com.simplemobiletools.smsmessenger:id/", json.dumps(rows))

    def test_full_view_ids_are_recorded_beside_the_observation_not_shown_to_the_model(self):
        class Image:
            width, height = 100, 100

            def convert(self, mode):
                return self

            def save(self, stream, format):
                stream.write(b"image")

        named = element("Save")
        named.resource_name, named.resource_id = "net.gsantner.markor:id/ext", None
        unnamed = element("Back")
        unnamed.resource_name, unnamed.resource_id = None, None
        pixels = types.SimpleNamespace(tobytes=lambda: b"px", shape=(100, 100, 3))
        native = types.SimpleNamespace(
            get_state=lambda **kwargs: types.SimpleNamespace(ui_elements=[named, unnamed], pixels=pixels),
            controller="controller",
        )
        # AndroidWorld's adb helpers, faked: the foreground activity of Markor's editor.
        adb_utils = types.ModuleType("android_world.env.adb_utils")
        adb_utils.get_current_activity = lambda controller, **kw: (
            "net.gsantner.markor/.activity.DocumentActivity",
            None,
        )
        adb_utils.extract_package_name = lambda activity: activity.split("/")[0]
        aw_env = types.ModuleType("android_world.env")
        aw_env.adb_utils = adb_utils
        aw = types.ModuleType("android_world")
        aw.env = aw_env
        pil, pil_image = types.ModuleType("PIL"), types.ModuleType("PIL.Image")
        pil_image.fromarray = lambda pixels: Image()
        pil.Image = pil_image
        modules = {"PIL": pil, "PIL.Image": pil_image, "android_world": aw, "android_world.env": aw_env}
        modules["android_world.env.adb_utils"] = adb_utils
        with patch.dict(sys.modules, modules):
            observation = AndroidWorldEnvironment(native, None).observe()
        self.assertEqual(observation.element_ids, ["net.gsantner.markor:id/ext", None])
        self.assertEqual(observation.foreground_package, "net.gsantner.markor")
        self.assertNotIn("foreground_package", observation.as_dict())
        self.assertNotIn("element_ids", observation.as_dict())
        self.assertNotIn("net.gsantner.markor:id/ext", json.dumps(observation.as_dict()))

    def test_coordinate_click_rejects_changed_pixels_or_dimensions(self):
        class Pixels:
            def __init__(self, data, shape=(100, 100, 3)):
                self.data, self.shape = data, shape

            def tobytes(self):
                return self.data

        class Image:
            width, height = 100, 100

            def convert(self, mode):
                return self

            def save(self, stream, format):
                stream.write(b"image")

        class Native:
            def __init__(self):
                self.pixels, self.actions, self.elements = Pixels(b"original"), [], []

            def get_state(self, **kwargs):
                return types.SimpleNamespace(ui_elements=self.elements, pixels=self.pixels)

            def execute_action(self, action):
                self.actions.append(action)

        native = Native()
        adapter = AndroidWorldEnvironment(native, None)
        modules = {
            "android_world": types.ModuleType("android_world"),
            "android_world.env": types.ModuleType("android_world.env"),
            "android_world.env.json_action": types.ModuleType("json_action"),
        }
        modules["android_world.env.json_action"].JSONAction = lambda **kwargs: kwargs
        # Fake Pillow too: the offline suite must not need any third-party package.
        pil, pil_image = types.ModuleType("PIL"), types.ModuleType("PIL.Image")
        pil_image.fromarray = lambda pixels: Image()
        pil.Image = pil_image
        modules.update({"PIL": pil, "PIL.Image": pil_image})
        with patch.dict(sys.modules, modules):
            adapter.observe()
            native.pixels = Pixels(b"changed")
            # ActionRefused: nothing was sent, so it costs a refusal slot, not an error slot.
            with self.assertRaisesRegex(ActionRefused, "stale"):
                adapter.execute({"action_type": "click", "x": 1, "y": 1})
            self.assertEqual(native.actions, [])
            native.pixels = Pixels(b"original", (101, 100, 3))
            with self.assertRaisesRegex(ValueError, "dimensions"):
                adapter.execute({"action_type": "click", "x": 1, "y": 1})
            native.pixels = Pixels(b"original")
            adapter.execute({"action_type": "click", "x": 1, "y": 1})
            self.assertEqual(len(native.actions), 1)
            with self.assertRaisesRegex(ValueError, "No current observation"):
                adapter.execute({"action_type": "click", "x": 1, "y": 1})
            # An index target must still be the same element, and still exist, when the action runs.
            for changed in ([element("Delete")], []):
                native.elements = [element("Save")]
                adapter.observe()
                native.elements = changed
                with (
                    self.subTest(changed=len(changed)),
                    self.assertRaisesRegex(ActionRefused, "screen changed"),
                ):
                    adapter.execute({"action_type": "click", "index": 0})
            native.elements = [element("Save")]
            adapter.observe()
            adapter.execute({"action_type": "click", "index": 0})
            self.assertEqual(len(native.actions), 2)

    def test_typed_text_loses_its_accents_and_the_result_says_so(self):
        self.assertEqual(device_typed("Schönberg"), "Schonberg")
        self.assertEqual(device_typed("Café №5 ✓"), "Cafe No5 ")
        self.assertEqual(device_typed("plain ASCII"), "plain ASCII")

        class Native:
            def __init__(self):
                self.actions = []
                self.pixels = types.SimpleNamespace(shape=(100, 100, 3), tobytes=lambda: b"same")
                field = element("")
                field.is_editable = True
                self.elements = [field]

            def get_state(self, **kwargs):
                return types.SimpleNamespace(ui_elements=self.elements, pixels=self.pixels)

            def execute_action(self, action):
                self.actions.append(action)

        native = Native()
        adapter = AndroidWorldEnvironment(native, None)
        modules = {
            "android_world": types.ModuleType("android_world"),
            "android_world.env": types.ModuleType("android_world.env"),
            "android_world.env.json_action": types.ModuleType("json_action"),
        }
        modules["android_world.env.json_action"].JSONAction = lambda **kwargs: kwargs

        class Image:
            width, height = 100, 100

            def convert(self, mode):
                return self

            def save(self, stream, format):
                stream.write(b"image")

        pil, pil_image = types.ModuleType("PIL"), types.ModuleType("PIL.Image")
        pil_image.fromarray = lambda pixels: Image()
        pil.Image = pil_image
        modules.update({"PIL": pil, "PIL.Image": pil_image})
        with patch.dict(sys.modules, modules):
            adapter.observe()
            result = adapter.execute({"action_type": "input_text", "index": 0, "text": "Schönberg"})
            self.assertEqual(result["typed_as"], "Schonberg")
            # The harness sends the goal's text unchanged; only the device loses the accent.
            self.assertEqual(native.actions[-1]["text"], "Schönberg")
            adapter.observe()
            result = adapter.execute({"action_type": "input_text", "index": 0, "text": "Schaanwald"})
            self.assertNotIn("typed_as", result)


if __name__ == "__main__":
    unittest.main()
