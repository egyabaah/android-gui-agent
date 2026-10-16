"""The opt-in exploration tasks ExpenseAddMultipleFromMarkor and OsmAndTrack: selectable by name, never by default."""

import importlib.util
import sys
import unittest
from pathlib import Path

sys.path.insert(
    0, str(Path(__file__).resolve().parent)
)  # so "python -m unittest tests.<module>" finds support
from support import ROOT

sys.path.insert(0, str(ROOT / "src"))
from gui_agent.agent import APP_NAMES, APP_PACKAGES, goal_final_app  # noqa: E402
from gui_agent.policy import SYSTEM  # noqa: E402
from gui_agent.tasks import TASKS, make_plan, resolve_tasks  # noqa: E402

GOAL = "Go through the transactions in my_expenses.txt in Markor. Log the reimbursable transactions in the pro expense."


import dataclasses  # noqa: E402
import json  # noqa: E402

from gui_agent import runner  # noqa: E402


@dataclasses.dataclass(frozen=True)
class Row:
    """Stands in for AndroidWorld's sqlite_schema_utils.Expense."""

    name: str
    amount: int
    note: str = ""


class ParamsTests(unittest.TestCase):
    def test_dataclass_params_round_trip_through_json(self):
        params = {"row_objects": [Row("Cafe", 1250, "Reimbursable.")], "count": 2, "pair": ("a", "b")}
        stored = runner.params_to_json(params)
        text = json.dumps(stored)  # a manifest can hold it
        self.assertEqual(stored["row_objects"][0]["__dataclass__"], f"{__name__}:Row")
        back = runner.params_from_json(json.loads(text), allowed_modules=(__name__,))
        self.assertEqual(back["row_objects"], [Row("Cafe", 1250, "Reimbursable.")])
        self.assertEqual(back["count"], 2)

    def test_plain_params_are_unchanged_so_published_hashes_hold(self):
        params = {"name": "b98q_clever_cat.md", "text": "Hi", "nested": {"n": [1, 2]}}
        self.assertEqual(runner.params_to_json(params), params)
        self.assertEqual(runner.canonical_hash(runner.params_to_json(params)), runner.canonical_hash(params))

    def test_only_android_world_classes_are_rebuilt(self):
        with self.assertRaisesRegex(ValueError, "android_world"):
            runner.params_from_json({"__dataclass__": "os:system"})
        with self.assertRaisesRegex(ValueError, "android_world"):
            runner.params_from_json({"__dataclass__": "android_world_evil:Row"})

    def test_a_name_that_walks_to_a_non_dataclass_is_refused(self):
        # An allowed module that imports json: "json.dumps" resolves, but it is no dataclass of that module.
        for name in ("json.dumps", "dataclasses.dataclass", "Row.__init__"):
            with self.subTest(name=name), self.assertRaisesRegex(ValueError, "dataclass"):
                runner.params_from_json({"__dataclass__": f"{__name__}:{name}"}, allowed_modules=(__name__,))


class ExplorationTaskTests(unittest.TestCase):
    def test_the_default_plan_keeps_the_three_course_tasks(self):
        self.assertEqual(TASKS, ("ContactsAddContact", "MarkorCreateNote", "MarkorCreateNoteAndSms"))
        self.assertEqual({row["task"] for row in make_plan()}, set(TASKS))

    def test_the_expense_task_runs_when_named(self):
        rows = make_plan(tasks="ExpenseAddMultipleFromMarkor", trials="1", phase="development")
        self.assertEqual({row["task"] for row in rows}, {"ExpenseAddMultipleFromMarkor"})
        self.assertEqual({row["seed"] for row in rows}, {101})

    def test_its_apps_match_the_installed_task(self):
        class Installed:
            app_names = ("pro expense", "markor")

        self.assertEqual(
            resolve_tasks({"ExpenseAddMultipleFromMarkor": Installed}, "ExpenseAddMultipleFromMarkor"),
            {"ExpenseAddMultipleFromMarkor": Installed},
        )

    def test_the_prompt_asks_to_keep_values_and_fill_every_field(self):
        self.assertIn("record them in progress notes", SYSTEM)
        self.assertIn("fill every field the source gives", SYSTEM)
        # Seed 103 writes each record as running text, and both variants left its notes empty.
        self.assertIn("a note that follows a record's other values in a sentence", " ".join(SYSTEM.split()))

    def test_the_prompt_says_a_selection_marker_is_not_a_value(self):
        # AndroidWorld writes "<note>. Reimbursable." in the Markor file; the expected note has no marker.
        self.assertIn("the marker only selects them", " ".join(SYSTEM.split()))
        # Seed 102 Baseline dropped the marker but kept the full stop before it, and the note was wrong.
        self.assertIn("the punctuation that joins it to a value", " ".join(SYSTEM.split()))

    def test_pro_expense_may_be_opened_and_ends_the_task(self):
        self.assertIn("Pro Expense", APP_NAMES)
        self.assertEqual(APP_PACKAGES["Pro Expense"], "com.arduia.expense")
        self.assertIn("Pro Expense", SYSTEM)
        self.assertEqual(goal_final_app(GOAL), "Pro Expense")


class OsmAndTaskTests(unittest.TestCase):
    GOAL = (
        "Save a track with waypoints Balzers, Liechtenstein, Schaan, Liechtenstein in the OsmAnd maps app "
        "in the same order as listed."
    )

    def test_the_track_task_runs_when_named(self):
        rows = make_plan(tasks="OsmAndTrack", trials="1", phase="development")
        self.assertEqual({row["task"] for row in rows}, {"OsmAndTrack"})

    def test_its_app_matches_the_installed_task(self):
        class Installed:
            app_names = ("osmand",)

        self.assertEqual(resolve_tasks({"OsmAndTrack": Installed}, "OsmAndTrack"), {"OsmAndTrack": Installed})

    def test_osmand_may_be_opened_and_ends_the_task(self):
        self.assertIn("OsmAnd", APP_NAMES)
        self.assertEqual(APP_PACKAGES["OsmAnd"], "net.osmand")
        self.assertIn("OsmAnd", SYSTEM)
        self.assertEqual(goal_final_app(self.GOAL), "OsmAnd")


class VisualProgressTests(unittest.TestCase):
    """Issue #29: a change that shows only in pixels (a panned map) is progress; a blinking cursor is not."""

    def test_the_same_elements_with_another_picture_are_progress(self):
        import tempfile

        from support import TEST_TMP

        from gui_agent.agent import GuiAgent, Observation

        class Map:
            def __init__(self):
                self.position = 0

            def observe(self):
                # Each pan changes every cell by at least 3 levels (0, 3, 6, 1, 4, 7).
                return Observation([{"text": "Map"}], visual_key=str(3 * self.position % 8) * 171)

            def execute(self, action):
                self.position += 1  # each swipe pans the map: same elements, other pixels
                return {"submitted_to_environment": True}

        class Swipes:
            def decide(self, goal, observation, history, status=None):
                return {"action_type": "scroll", "direction": "left"}, {"request_count": 1}

        with tempfile.TemporaryDirectory(dir=TEST_TMP) as tmp:
            agent = GuiAgent(Map(), Swipes(), tmp, max_steps=5)
            results = [agent.step("goal") for _ in range(5)]
        self.assertNotIn("no_progress", [r.data.get("stop_reason") for r in results])

        # The same picture (one cell off by one level, a blinking cursor) is still no progress.
        class Still(Map):
            def observe(self):
                cells = list("3" * 171)
                cells[40] = "4" if self.position % 2 else "3"
                return Observation([{"text": "Map"}], visual_key="".join(cells))

        with tempfile.TemporaryDirectory(dir=TEST_TMP) as tmp:
            agent = GuiAgent(Still(), Swipes(), tmp, max_steps=5)
            results = [agent.step("goal") for _ in range(3)]
        self.assertEqual(results[-1].data.get("stop_reason"), "no_progress")

    def test_the_loop_alert_tells_two_map_views_apart(self):
        from gui_agent.agent import harness_status

        def record(step, key):
            return {"step": step, "action": {"action_type": "wait"}, "observation": {"elements": [{"text": "Map"}]},
                    "visual_key": key, "model": {}}  # fmt: skip

        # The elements never change; only the picture alternates between two map views.
        view_a, view_b, view_c = "0" * 171, "4" * 171, "7" * 171
        trace = [record(n, view_a if n % 2 else view_b) for n in range(1, 5)]
        self.assertEqual(harness_status(trace, record(5, view_c))["alerts"], [])
        alerts = harness_status(trace, record(5, view_a))["alerts"]
        self.assertTrue(any("same as at steps 1, 3" in a for a in alerts), alerts)

    @unittest.skipUnless(importlib.util.find_spec("PIL"), "needs Pillow")
    def test_the_key_ignores_the_status_bar_and_a_cursor_but_not_a_new_view(self):
        from PIL import Image, ImageDraw

        from gui_agent.agent import same_view
        from gui_agent.android_env import visual_key

        def screen(clock="12:00", cursor=False, panned=False):
            # Grey 96 sits on a level boundary: a cursor there moves its cell across it.
            image = Image.new("RGB", (1080, 2400), (96, 96, 96))
            draw = ImageDraw.Draw(image)
            draw.text((40, 40), clock, fill="black")  # inside the status bar
            draw.rectangle((0, 600, 1080, 1400), fill="green" if panned else "blue")
            if cursor:
                draw.rectangle((300, 1600, 305, 1660), fill="black")
            return image

        base = visual_key(screen())
        self.assertEqual(visual_key(screen(clock="12:01")), base)
        self.assertNotEqual(visual_key(screen(cursor=True)), base)  # the cursor does cross a level here
        self.assertTrue(same_view(visual_key(screen(cursor=True)), base))
        self.assertFalse(same_view(visual_key(screen(panned=True)), base))


class CoordinateTapTests(unittest.TestCase):
    """A coordinate tap on a live screen (an animated map) is sent when the picture is the same view."""

    @unittest.skipUnless(
        importlib.util.find_spec("PIL") and importlib.util.find_spec("numpy"), "needs Pillow and numpy"
    )
    def test_a_small_animation_is_not_stale_a_new_view_is(self):
        import types
        from unittest.mock import patch

        import numpy

        from gui_agent.android_env import AndroidWorldEnvironment

        class Native:
            def __init__(self):
                self.pixels, self.actions = numpy.full((2400, 1080, 3), 96, numpy.uint8), []

            def get_state(self, **kwargs):
                return types.SimpleNamespace(ui_elements=getattr(self, "elements", []), pixels=self.pixels)

            def execute_action(self, action):
                self.actions.append(action)

        native = Native()
        adapter = AndroidWorldEnvironment(native, None)
        adapter._foreground_package = lambda: None
        json_action = types.ModuleType("json_action")
        json_action.JSONAction = lambda **kwargs: kwargs
        with patch.dict(sys.modules, {"android_world.env.json_action": json_action}):
            adapter.observe()
            native.pixels = native.pixels.copy()
            native.pixels[1600:1660, 300:306] = 0  # a blinking cursor: other pixels, same view
            adapter.execute({"action_type": "click", "x": 500, "y": 900})
            self.assertEqual(len(native.actions), 1)
            adapter.observe()
            native.pixels = native.pixels.copy()
            native.pixels[600:1400, :] = 200  # the map moved
            with self.assertRaisesRegex(ValueError, "stale"):
                adapter.execute({"action_type": "click", "x": 500, "y": 900})
            self.assertEqual(len(native.actions), 1)
            # A small drawn target drifts 30 px under the finger: the whole picture is the same view,
            # but the window under the tap is not.
            native.pixels = numpy.full((2400, 1080, 3), 96, numpy.uint8)
            native.pixels[880:920, 480:520] = 0
            adapter.observe()
            native.pixels = numpy.full((2400, 1080, 3), 96, numpy.uint8)
            native.pixels[880:920, 510:550] = 0
            with self.assertRaisesRegex(ValueError, "stale"):
                adapter.execute({"action_type": "click", "x": 500, "y": 900})
            # The same picture with other elements is stale too.
            native.pixels = numpy.full((2400, 1080, 3), 96, numpy.uint8)
            adapter.observe()
            native.elements = [types.SimpleNamespace()]  # an element appeared since the observation
            with patch(
                "gui_agent.android_env.serialize_elements", lambda elements: [{"text": "new"}] * len(elements)
            ):
                with self.assertRaisesRegex(ValueError, "stale"):
                    adapter.execute({"action_type": "click", "x": 500, "y": 900})
            self.assertEqual(len(native.actions), 1)

    @unittest.skipUnless(
        importlib.util.find_spec("PIL") and importlib.util.find_spec("numpy"), "needs Pillow and numpy"
    )
    def test_small_moved_target_is_refused_before_submission_with_local_positive_controls(self):
        import types
        from unittest.mock import Mock, patch

        import numpy as np
        from PIL import Image

        from gui_agent.agent import same_view
        from gui_agent.android_env import AndroidWorldEnvironment, visual_key

        for case in (
            "moved",
            "unchanged",
            "distant_cursor",
            "status_bar",
            "edge_moved",
            "edge_unchanged",
            "dimensions",
            "missing_key_moved",
            "missing_key_unchanged",
        ):
            x, y = (2, 2) if case.startswith("edge") else (500, 900)
            before = np.full((2400, 1080, 3), 96, np.uint8)
            top, left = max(0, y - 10), max(0, x - 10)
            before[top : top + 20, left : left + 20] = 0
            after = before.copy()
            reject = case in {"moved", "edge_moved", "dimensions", "missing_key_moved"}
            if case.endswith("moved") and not case.endswith("unchanged"):
                after[top : top + 20, left : left + 20] = 96
                after[top : top + 20, left + 30 : left + 50] = 0
            elif case == "distant_cursor":
                after[1600:1660, 300:306] = 0
            elif case == "status_bar":
                after[20:40, 900:920] = 255
            elif case == "dimensions":
                after = after[:-1]
            native = types.SimpleNamespace(
                get_state=Mock(return_value=types.SimpleNamespace(ui_elements=[], pixels=before)),
                execute_action=Mock(),
            )
            adapter = AndroidWorldEnvironment(native, None)
            adapter._foreground_package = lambda: None
            module = types.ModuleType("android_world.env.json_action")
            module.JSONAction = lambda **kwargs: kwargs
            with self.subTest(case=case), patch.dict(sys.modules, {"android_world.env.json_action": module}):
                adapter.observe()
                native.get_state.return_value = types.SimpleNamespace(ui_elements=[], pixels=after)
                if case.startswith("missing_key"):
                    adapter.last_visual_key = None
                if case == "moved":
                    self.assertTrue(
                        same_view(visual_key(Image.fromarray(before)), visual_key(Image.fromarray(after)))
                    )
                    self.assertEqual(after[y, x].tolist(), [96, 96, 96])  # tap center is background
                if reject:
                    with self.assertRaisesRegex(ValueError, "stale|changed"):
                        adapter.execute({"action_type": "click", "x": x, "y": y})
                    native.execute_action.assert_not_called()
                else:
                    adapter.execute({"action_type": "click", "x": x, "y": y})
                    native.execute_action.assert_called_once()


class SettleAndStatusBarTests(unittest.TestCase):
    """The status bar never makes a tap stale, and observe() waits for a screen that is still changing."""

    @staticmethod
    def ui(text="", description=None, view=None, top=300):
        """A stand-in for AndroidWorld's UIElement, as serialize_elements reads it."""
        import types

        return types.SimpleNamespace(
            bbox_pixels=types.SimpleNamespace(x_min=0, y_min=top, x_max=200, y_max=top + 100),
            text=text, content_description=description, hint_text=None, class_name="android.widget.TextView",
            is_editable=False, is_clickable=True, is_enabled=True, is_focused=False, resource_id=None,
            resource_name=view,
        )  # fmt: skip

    @staticmethod
    def state(elements, name="screen"):
        import types

        class Pixels:
            shape = (2400, 1080, 3)

            def tobytes(self):
                return name.encode()

        return types.SimpleNamespace(ui_elements=elements, pixels=Pixels())

    def adapter(self, states, settle=0.01):
        from gui_agent.android_env import AndroidWorldEnvironment

        class Native:
            def __init__(self):
                self.states, self.actions, self.reads = list(states), [], 0

            def get_state(self, **kwargs):
                self.reads += 1
                return self.states.pop(0) if len(self.states) > 1 else self.states[0]

            def execute_action(self, action):
                self.actions.append(action)

        native = Native()
        adapter = AndroidWorldEnvironment(native, None, settle_seconds=settle)
        adapter._foreground_package = lambda: None
        return adapter, native

    @staticmethod
    def fakes():
        import types
        from unittest.mock import patch

        image = types.SimpleNamespace(width=1080, height=2400, save=lambda stream, format: None)
        image.convert = lambda mode: image
        pil, pil_image = types.ModuleType("PIL"), types.ModuleType("PIL.Image")
        pil_image.fromarray = lambda pixels: image
        pil.Image = pil_image
        json_action = types.ModuleType("json_action")
        json_action.JSONAction = lambda **kwargs: kwargs
        return patch.dict(
            sys.modules, {"PIL": pil, "PIL.Image": pil_image, "android_world.env.json_action": json_action}
        )

    def test_the_status_bar_does_not_make_a_tap_stale_the_app_does(self):
        signal = self.ui(description="Phone three bars.", view="com.android.systemui:id/mobile_signal", top=0)
        screen = self.state([self.ui(description="Map", view="net.osmand:id/map"), signal])
        adapter, native = self.adapter([screen])
        with self.fakes():
            adapter.observe()
            signal.content_description = "Phone signal full."  # a System UI view changes on its own
            screen.ui_elements.append(
                self.ui(description="Android System notification", top=10)
            )  # no view ID
            adapter.execute({"action_type": "click", "x": 50, "y": 900})
            self.assertEqual(len(native.actions), 1)
            adapter.observe()
            screen.ui_elements[0].text = "Nendeln"  # the app changed
            with self.assertRaisesRegex(ValueError, "stale"):
                adapter.execute({"action_type": "click", "x": 50, "y": 900})

    def test_observe_waits_for_a_menu_still_opening_and_keeps_the_newest_read(self):
        import hashlib

        menu = [self.ui("Plan a route", view="net.osmand:id/menu")]
        reads = [
            self.state([self.ui(description="Map")], "map"),
            self.state(menu, "menu-1"),
            self.state(menu, "menu-2"),
        ]
        adapter, native = self.adapter(reads)
        with self.fakes():
            observation = adapter.observe()
        self.assertEqual([e["text"] for e in observation.elements], ["Plan a route"])
        self.assertEqual(adapter.last_pixels_sha256, hashlib.sha256(b"menu-2").hexdigest())
        self.assertEqual(native.reads, 3)

    def test_a_screen_that_keeps_changing_ends_after_the_last_check(self):
        reads = [self.state([self.ui(f"frame {n}")], f"frame-{n}") for n in range(5)]
        adapter, native = self.adapter(reads)
        with self.fakes():
            observation = adapter.observe()
        self.assertEqual(native.reads, 3)  # the stable read and SETTLE_CHECKS more
        self.assertEqual(observation.elements[0]["text"], "frame 2")

    def test_no_check_starts_once_the_observation_has_used_its_budget(self):
        from unittest.mock import patch

        reads = [self.state([self.ui(f"frame {n}")], f"frame-{n}") for n in range(3)]
        adapter, native = self.adapter(reads)
        import itertools

        clock = itertools.chain([0.0], itertools.repeat(5.5))  # AndroidWorld's own wait took 5.5 of 6 s
        with self.fakes(), patch("gui_agent.android_env.time.monotonic", lambda: next(clock)):
            adapter.observe()
        self.assertEqual(native.reads, 1)


class GiveUpAndTypingTests(unittest.TestCase):
    """The first infeasible is returned once; evidence_state is warned about a typed value with no source."""

    @staticmethod
    def agent(answers, tmp, **options):
        from gui_agent.agent import GuiAgent, Observation

        class Screen:
            def __init__(self):
                self.n = 0

            def observe(self):
                self.n += 1
                return Observation([{"text": f"screen {self.n}", "editable": True, "enabled": True}])

            def execute(self, action):
                return {"submitted_to_environment": True}

            def verify(self):
                return 0.0

        class Answers:
            def __init__(self):
                self.statuses = []

            def decide(self, goal, observation, history, status=None):
                self.statuses.append(status)
                return answers.pop(0), {"request_count": 1}

        policy = Answers()
        return GuiAgent(Screen(), policy, tmp, max_steps=10, **options), policy

    def test_the_first_infeasible_is_returned_with_a_request_the_second_stands(self):
        import tempfile

        from support import TEST_TMP

        from gui_agent.agent import INFEASIBLE_REFUSAL, evaluate_episode

        give_up = {"action_type": "status", "goal_status": "infeasible"}
        with tempfile.TemporaryDirectory(dir=TEST_TMP) as tmp:
            agent, _ = self.agent([give_up, give_up], tmp, max_infeasible_refusals=1)
            result = evaluate_episode(agent, "Save a track in the OsmAnd maps app.")
            trace = agent.trace
        self.assertEqual(trace[0]["status"], "infeasible_refused")
        self.assertEqual(trace[0]["result"]["reasons"], [INFEASIBLE_REFUSAL])
        self.assertEqual(result["stop_reason"], "infeasible")
        self.assertEqual(result["infeasible_refusals"], 1)
        self.assertEqual(result["errors"], 0)

    def test_giving_up_again_at_the_step_budget_ends_on_the_budget(self):
        import tempfile

        from support import TEST_TMP

        from gui_agent.agent import evaluate_episode

        give_up = {"action_type": "status", "goal_status": "infeasible"}
        with tempfile.TemporaryDirectory(dir=TEST_TMP) as tmp:
            agent, _ = self.agent([give_up], tmp, max_infeasible_refusals=1)
            agent.max_steps = 1
            result = evaluate_episode(agent, "goal")
        self.assertEqual((result["stop_reason"], result["infeasible_refusals"]), ("step_budget", 1))

    def test_without_the_check_infeasible_ends_at_once(self):
        import tempfile

        from support import TEST_TMP

        from gui_agent.agent import evaluate_episode

        with tempfile.TemporaryDirectory(dir=TEST_TMP) as tmp:
            agent, _ = self.agent([{"action_type": "status", "goal_status": "infeasible"}], tmp)
            result = evaluate_episode(agent, "goal")
        self.assertEqual(
            (result["stop_reason"], result["steps"], result["infeasible_refusals"]), ("infeasible", 1, 0)
        )

    @staticmethod
    def typed(step, text, screen=(), note=None):
        return {"step": step, "status": "executed", "observation": {"elements": [{"text": t} for t in screen]},
                "action": {"action_type": "input_text", "index": 0, "text": text},
                "model": {"progress_note": note}}  # fmt: skip

    def test_a_value_from_memory_raises_an_alert_one_from_the_goal_or_a_screen_does_not(self):
        from gui_agent.agent import unsourced_typing_alerts

        goal = "Save a track with waypoints Nendeln, Liechtenstein, Schaan, Liechtenstein in the OsmAnd maps app."
        (alert,) = unsourced_typing_alerts(goal, [self.typed(5, "47.21667", screen=["Search"])])
        self.assertIn("'47.21667'", alert)
        self.assertEqual(unsourced_typing_alerts(goal, [self.typed(5, "nendeln")]), [])  # case and part
        read = [
            self.typed(4, "Schaan", screen=["Planken 47.1858882, 9.5452201"]),
            self.typed(5, "47.1858882"),
        ]
        self.assertEqual(unsourced_typing_alerts(goal, read), [])
        planned = [self.typed(4, "Search", note="Next: search the capital Vaduz"), self.typed(5, "Vaduz")]
        self.assertEqual(unsourced_typing_alerts(goal, planned), [])  # a note from an earlier step

    def test_a_note_on_the_typing_step_itself_does_not_silence_the_alert(self):
        from gui_agent.agent import unsourced_typing_alerts

        trace = [self.typed(5, "47.21667", note="Typing Nendeln's coordinates 47.21667, 9.56667")]
        self.assertEqual(len(unsourced_typing_alerts("Save a track.", trace)), 1)

    def test_a_typing_step_that_failed_raises_no_alert(self):
        from gui_agent.agent import unsourced_typing_alerts

        failed = self.typed(5, "47.21667")
        failed["status"] = "error"
        self.assertEqual(unsourced_typing_alerts("Save a track.", [failed]), [])

    def test_refused_typing_does_not_cut_off_a_later_value_read(self):
        from gui_agent.agent import unsourced_typing_alerts

        for status, result, expected_alerts in (
            ("error", {}, 0),
            ("executed", {"submitted_to_environment": False}, 0),
            ("error", {"submitted_to_environment": True}, 1),
            ("error", {"submitted_to_environment": None}, 1),
            ("outcome_unknown", {"action_outcome_unknown": True}, 1),
            ("executed", {}, 1),
            (None, {}, 1),
        ):
            refused = self.typed(1, "Rent")
            refused.update(status=status, result=result)
            read = {"step": 2, "observation": {"elements": [{"text": "Rent"}]}}
            with self.subTest(status=status, result=result):
                alerts = unsourced_typing_alerts("Copy the records.", [refused, read, self.typed(3, "Rent")])
                self.assertEqual(len(alerts), expected_alerts)

    def test_a_typed_value_cannot_vouch_for_itself_later(self):
        from gui_agent.agent import unsourced_typing_alerts

        trace = [self.typed(3, "Vaduz", screen=["Search"]), self.typed(4, "Vaduz", screen=["Vaduz"])]
        self.assertEqual(len(unsourced_typing_alerts("Save a track.", trace)), 1)

    def test_only_evidence_state_gets_the_typing_alert(self):
        import tempfile

        from support import TEST_TMP

        answers = [{"action_type": "input_text", "index": 0, "text": "47.21667"}, {"action_type": "wait"}]
        for gate in (False, True):
            with tempfile.TemporaryDirectory(dir=TEST_TMP) as tmp:
                agent, policy = self.agent(list(answers), tmp, completion_gate=gate)
                agent.step("Save a track.")
                agent.step("Save a track.")
            alerts = policy.statuses[1]["alerts"]
            self.assertEqual(any("47.21667" in a for a in alerts), gate)

    def test_the_prompt_asks_to_keep_partial_work_and_explains_the_infeasible_check(self):
        flat = " ".join(SYSTEM.split())
        self.assertIn("save it as soon as it holds part of what the goal asks for", flat)
        self.assertIn("never confirm Exit or Discard while such unsaved work is on screen", flat)
        self.assertIn(
            "Never confirm a form or dialog before every field the goal names in it holds its exact value",
            flat,
        )
        self.assertIn("The first infeasible is returned once", flat)


class AppSkillTests(unittest.TestCase):
    """App skills reach the prompt only when the goal names the app, and hold no task values."""

    OSMAND_GOAL = (
        "Save a track with waypoints Nendeln, Liechtenstein, Schaan, Liechtenstein in the OsmAnd maps app "
        "in the same order as listed."
    )

    def test_the_osmand_goal_gets_the_osmand_notes_in_both_variants(self):
        from gui_agent.policy import system_prompt

        for variant in ("baseline", "evidence_state"):
            prompt = system_prompt(variant, self.OSMAND_GOAL)
            self.assertIn("App notes (how these apps work, not what this task needs):\nOsmAnd:", prompt)
            self.assertIn("INCREASE SEARCH RADIUS", prompt)

    def test_the_course_prompts_are_unchanged(self):
        from gui_agent.policy import EVIDENCE_INSTRUCTION, system_prompt

        for goal in (
            "Create a new contact for Emilia Wang. Their number is +18570839347.",
            "Create a new note in Markor named kind_tiger_arUR.txt with the following text: Hi.",
            "Create a new note in Markor named a.md with the following text: Hi.. Share the entire content of "
            "the note with the phone number +14969908898 via SMS using Simple SMS Messenger",
        ):
            self.assertEqual(system_prompt("baseline", goal), SYSTEM)
            self.assertEqual(system_prompt("evidence_state", goal), SYSTEM + "\n" + EVIDENCE_INSTRUCTION)
        # The Expense exploration task names Pro Expense, so it gets that app's skill.
        self.assertIn("rv_category", system_prompt("baseline", GOAL))

    def test_a_skill_holds_no_task_values(self):
        # The policy never gets task parameters: none of the 12 towns OsmAndTrack draws from (AndroidWorld's
        # osmand.py) may appear in a skill.
        import re

        from gui_agent.skills import SKILLS

        towns = ("Balzers", "Bendern", "Malbun", "Nendeln", "Oberplanken", "Planken", "Rotenboden", "Ruggell",
                 "Schaan", "Schaanwald", "Schönberg", "Triesen", "Liechtenstein")  # fmt: skip
        # Nor any note ExpenseAddMultipleFromMarkor draws from (AndroidWorld's expense.py _NOTES), the
        # "Reimbursable." marker, or an amount; Pro Expense's fixed category labels are app UI, not task values.
        notes = ("Paid by card", "Urgent", "Monthly recurring", "Want to have", "A need",
                 "Remember to transfer funds", "I may repeat this", "Reimbursable")  # fmt: skip
        for app, note in SKILLS.items():
            self.assertFalse([town for town in towns if town in note], app)
            self.assertFalse([value for value in notes if value.lower() in note.lower()], app)
            self.assertIsNone(
                re.search(r"\d+\.\d{3,}", note), app
            )  # no coordinates, no 0.001 degree tolerance
            # No amounts: AndroidWorld writes them as f"${amount / 100}", so "$224.8" as well as "$31.25".
            self.assertIsNone(re.search(r"\$\d|\d+\.\d{1,2}\b", note), app)

    def test_each_skill_is_a_folder_with_a_skill_md(self):
        from gui_agent.skills import SKILLS, SKILLS_DIR, parse_skill

        folders = sorted(path.parent.name for path in SKILLS_DIR.glob("*/SKILL.md"))
        self.assertEqual(folders, ["osmand", "pro_expense"])
        fields, notes = parse_skill((SKILLS_DIR / "osmand" / "SKILL.md").read_text(encoding="utf-8"))
        self.assertEqual((fields["name"], fields["app"]), ("osmand", "OsmAnd"))
        self.assertTrue(fields["description"])
        self.assertEqual(SKILLS["OsmAnd"], notes)
        fields, notes = parse_skill((SKILLS_DIR / "pro_expense" / "SKILL.md").read_text(encoding="utf-8"))
        self.assertEqual((fields["name"], fields["app"]), ("pro_expense", "Pro Expense"))
        self.assertEqual(SKILLS["Pro Expense"], notes)

    def test_a_malformed_skill_is_refused(self):
        import tempfile

        from support import TEST_TMP

        from gui_agent.skills import load_skills

        cases = {
            "no front matter": "- just notes\n",
            "lacks app": "---\nname: maps\ndescription: d\n---\n- notes\n",
            "wrong name": "---\nname: other\ndescription: d\napp: Maps\n---\n- notes\n",
            "no notes": "---\nname: maps\ndescription: d\napp: Maps\n---\n",
        }
        for label, text in cases.items():
            with self.subTest(label), tempfile.TemporaryDirectory(dir=TEST_TMP) as tmp:
                (Path(tmp) / "maps").mkdir()
                (Path(tmp) / "maps" / "SKILL.md").write_text(text, encoding="utf-8")
                with self.assertRaises(ValueError):
                    load_skills(Path(tmp))

    def test_a_crlf_skill_reads_like_an_lf_one(self):
        from gui_agent.skills import parse_skill

        lf = "---\nname: maps\ndescription: How: it works - well\napp: Maps\n---\n- notes\n"
        self.assertEqual(parse_skill(lf.replace("\n", "\r\n")), parse_skill(lf))
        self.assertEqual(parse_skill(lf)[0]["description"], "How: it works - well")

    def test_the_source_hash_covers_the_skills(self):
        import tempfile
        from unittest.mock import patch

        from support import TEST_TMP

        from gui_agent import runner

        with tempfile.TemporaryDirectory(dir=TEST_TMP) as tmp:
            package = Path(tmp) / "gui_agent"
            (package / "skills" / "maps").mkdir(parents=True)
            (package / "agent.py").write_text("x = 1\n")
            with patch.object(runner, "PACKAGE", package):
                without = runner.source_hash()
                (package / "skills" / "maps" / "SKILL.md").write_text("---\nname: maps\n---\nA\n")
                first = runner.source_hash()
                (package / "skills" / "maps" / "SKILL.md").write_text("---\nname: maps\n---\nB\n")
                second = runner.source_hash()
        self.assertEqual(len({without, first, second}), 3)

    @unittest.skipUnless(
        (ROOT / "scripts" / "trajectory.py").exists(), "the Docker image leaves out scripts/"
    )
    def test_the_trajectory_dump_rebuilds_the_prompt_with_the_skill(self):
        from unittest.mock import patch

        from gui_agent.policy import system_prompt

        with patch.object(sys, "path", [str(ROOT / "scripts"), *sys.path]):
            import trajectory

        status = {"current_step": 1, "progress": [], "open_issues": [], "alerts": []}
        trace = [{"step": 1, "observation": {"elements": []}, "observation_id": "o1", "harness_status": status,
                  "model": {"request_count": 1, "answer_text": "{}"}}]  # fmt: skip
        for variant in ("baseline", "evidence_state"):
            (messages,) = trajectory.rebuild_requests(trace, self.OSMAND_GOAL, variant, images=False).values()
            self.assertEqual(messages[0]["content"], system_prompt(variant, self.OSMAND_GOAL))
            self.assertIn("App notes", messages[0]["content"])


class SameViewTests(unittest.TestCase):
    def test_a_few_cells_one_level_apart_are_the_same_view_more_are_not(self):
        from gui_agent.agent import same_view

        base = "3" * 171
        two = "44" + base[2:]
        three = "444" + base[3:]
        jump = "5" + base[1:]
        self.assertTrue(same_view(base, two))
        self.assertFalse(same_view(base, three))  # a small pan over plain ground
        self.assertFalse(same_view(base, jump))  # one cell two levels off
        self.assertFalse(same_view(base, base[:-1]))
        self.assertFalse(same_view(base, "x" * 171))
        self.assertTrue(same_view(None, base))  # no key: elements alone decide, as before issue #29


class ScrollTargetTests(unittest.TestCase):
    """scroll may swipe inside one element (a row of options) instead of the whole screen."""

    def setUp(self):
        from gui_agent.agent import Observation

        row = {"text": "", "enabled": True, "bounds": [21, 762, 1059, 882]}
        self.observation = Observation([{"text": "Expense Entry", "enabled": True}, row], 1080, 2400)

    def test_scroll_may_name_an_element(self):
        from gui_agent.agent import validate_action

        action = {"action_type": "scroll", "direction": "right", "index": 1}
        self.assertEqual(validate_action(action, self.observation), action)
        plain = {"action_type": "scroll", "direction": "down"}
        self.assertEqual(validate_action(plain, self.observation), plain)

    def test_index_zero_is_refused_because_android_world_would_scroll_the_screen(self):
        from gui_agent.agent import validate_action

        with self.assertRaisesRegex(ValueError, "index 0"):
            validate_action({"action_type": "scroll", "direction": "right", "index": 0}, self.observation)

    def test_the_prompt_explains_the_element_scroll(self):
        self.assertIn("With index, it swipes inside that element", SYSTEM)


class LoopAlertTests(unittest.TestCase):
    """The harness names loops the no-progress guard cannot see (A, B, A, B ...)."""

    @staticmethod
    def record(step, action, screen="s"):
        return {"step": step, "action": action, "observation": {"elements": [{"text": screen}]}, "model": {}}

    def test_switching_between_two_apps_raises_an_alert(self):
        from gui_agent.agent import harness_status

        trace = []
        for step in range(1, 9):
            app = "Markor" if step % 2 else "Pro Expense"
            trace.append(self.record(step, {"action_type": "open_app", "app_name": app}, screen=app))
        (alert,) = [a for a in harness_status(trace)["alerts"] if "opened" in a]
        self.assertIn("Markor", alert)
        self.assertIn("Pro Expense", alert)

    def test_returning_to_the_same_screen_raises_an_alert(self):
        from gui_agent.agent import harness_status

        trace = [self.record(n, {"action_type": "wait"}, screen="A" if n % 2 else "B") for n in range(1, 7)]
        current = self.record(7, None, screen="A")  # the step being decided: back on screen A again
        alerts = harness_status(trace, current)["alerts"]
        self.assertTrue(any("same as at steps 1, 3, 5" in a for a in alerts), alerts)
        self.assertEqual(harness_status(trace, self.record(7, None, screen="C"))["alerts"], [])

    def test_the_status_bar_clock_does_not_hide_a_repeated_screen(self):
        from gui_agent.agent import harness_status

        def at(step, clock):
            record = self.record(step, {"action_type": "wait"}, screen="A")
            record["observation"]["elements"].append({"text": clock})
            record["element_ids"] = ["app:id/a", "com.android.systemui:id/clock"]
            return record

        trace = [at(1, "15:34"), at(2, "15:35")]
        self.assertTrue(harness_status(trace, at(3, "15:36"))["alerts"])

    def test_app_names_are_compared_without_case(self):
        from gui_agent.agent import loop_alerts

        names = ["Markor", "markor", "Pro Expense"]
        trace = [self.record(n, {"action_type": "open_app", "app_name": names[n % 3]}) for n in range(1, 9)]
        (alert,) = loop_alerts(trace)
        self.assertIn("Markor and Pro Expense", alert)

    def test_ordinary_progress_raises_none(self):
        from gui_agent.agent import harness_status

        trace = [
            self.record(n, {"action_type": "click", "index": 1}, screen=f"screen {n}") for n in range(1, 11)
        ]
        self.assertEqual(harness_status(trace)["alerts"], [])

    def test_the_model_sees_alerts_in_both_variants(self):
        self.assertIn("harness_status.alerts", SYSTEM)


if __name__ == "__main__":
    unittest.main()
