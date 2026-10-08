"""The opt-in exploration task ExpenseAddMultipleFromMarkor: selectable by name, never by default."""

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

    def test_pro_expense_may_be_opened_and_ends_the_task(self):
        self.assertIn("Pro Expense", APP_NAMES)
        self.assertEqual(APP_PACKAGES["Pro Expense"], "com.arduia.expense")
        self.assertIn("Pro Expense", SYSTEM)
        self.assertEqual(goal_final_app(GOAL), "Pro Expense")


if __name__ == "__main__":
    unittest.main()
