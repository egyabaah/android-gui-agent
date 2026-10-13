"""The opt-in exploration tasks ExpenseAddMultipleFromMarkor and OsmAndTrack: selectable by name, never by default."""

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
