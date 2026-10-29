"""Offline checks for the harness status (progress list, open issues) and the gate on `complete`."""

import json
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(
    0, str(Path(__file__).resolve().parent)
)  # so "python -m unittest tests.<module>" finds support
from support import ROOT, TEST_TMP

sys.path.insert(0, str(ROOT / "src"))
from gui_agent.agent import (
    GuiAgent,
    Observation,
    completion_gate_problems,
    evaluate_episode,
    harness_status,
    observation_id,
    transcript_history,
)
from gui_agent.policy import ModelPolicy, action_schema, normalize_action

GOAL = "Create a note named b98q_clever_cat.md with the text Hello."


class Screens:
    """An environment whose screen is a fixed list of element texts; it never changes."""

    def __init__(self, texts, score=0):
        self.texts, self.score, self.actions = texts, score, []

    def observe(self):
        elements = [{"text": text, "editable": True, "enabled": True} for text in self.texts]
        return Observation(elements, 100, 100)

    def execute(self, action):
        self.actions.append(action)
        return {"submitted_to_environment": True}

    def verify(self):
        return self.score


def evidence(context, *, previous="not_applicable", resolved=(), checklist=(), indices=(0,)):
    return {
        "observation_id": context["observation_id"],
        "observed_element_indices": list(indices),
        "reason": "Visible screen",
        "expected_postcondition": "The screen shows progress",
        "previous_postcondition": previous,
        "previous_postcondition_reason": "Fixture assessment" if previous != "not_applicable" else "",
        "resolved_issues": list(resolved),
        "completion_checklist": list(checklist),
    }


def previous(context):
    return "unknown" if context["previous_evidence"] else "not_applicable"


class ScriptedBackend:
    """Answers with one scripted reply per request; each reply is a function of the user context."""

    name, model = "fixture", "fixture-model"

    def __init__(self, replies):
        self.replies, self.contexts, self.requests = list(replies), [], []

    def complete(self, messages, schema, image, metadata):
        context = json.loads(messages[-1]["content"])
        self.contexts.append(context)
        self.requests.append(messages)
        action = {key: None for key in schema["properties"]}
        action.update(self.replies.pop(0)(context))
        metadata["request_count"] = 1
        metadata["actual_model"] = self.model
        return json.dumps(action)


def run(replies, texts, *, variant="evidence_state", gate=True, max_steps=10, backend=None):
    backend = backend or ScriptedBackend(replies)
    with tempfile.TemporaryDirectory(dir=TEST_TMP) as tmp:
        agent = GuiAgent(
            Screens(texts),
            ModelPolicy(backend, variant=variant, images=False),
            tmp,
            max_steps=max_steps,
            completion_gate=gate,
        )
        result = evaluate_episode(agent, GOAL)
        return result, backend.contexts, agent.trace


def item(requirement, value, step, index):
    """One completion_checklist entry."""
    return {"requirement": requirement, "required_value": value, "step": step, "element_index": index}


def record(
    step, *, previous=None, expected="Next screen", resolved=(), note=None, kind="wait", status="executed"
):
    """A trace line as GuiAgent writes it, reduced to the fields harness_status reads."""
    model = {"progress_note": note}
    if previous is not None:
        model["evidence_state"] = {
            "expected_postcondition": expected,
            "previous_postcondition": previous,
            "previous_postcondition_reason": f"observed at step {step}",
            "resolved_issues": list(resolved),
        }
    return {"step": step, "status": status, "action": {"action_type": kind}, "model": model}


class HarnessStatusTests(unittest.TestCase):
    def test_progress_notes_keep_their_step_and_skip_empty_notes(self):
        trace = [record(1, note="Opened Markor"), record(2), record(3, note="  "), record(4, note="SMS sent")]
        self.assertEqual(
            harness_status(trace)["progress"],
            [{"step": 1, "note": "Opened Markor"}, {"step": 4, "note": "SMS sent"}],
        )

    def test_not_met_opens_an_issue_about_the_previous_expectation(self):
        trace = [
            record(1, previous="not_applicable", expected="File b98q_clever_cat.md is created"),
            record(2, previous="not_met", expected="Rename dialog opens"),
        ]
        self.assertEqual(
            harness_status(trace)["open_issues"],
            [{"step": 2, "expected": "File b98q_clever_cat.md is created", "observed": "observed at step 2"}],
        )

    def test_a_resolved_issue_is_closed(self):
        trace = [
            record(1, previous="not_applicable"),
            record(2, previous="not_met"),
            record(3, previous="met", resolved=[{"issue_step": 2}]),
        ]
        self.assertEqual(harness_status(trace)["open_issues"], [])

    def test_a_resolved_issue_is_remembered_as_closed(self):
        trace = [
            record(1, previous="not_applicable"),
            record(2, previous="not_met"),
            record(3, previous="met", resolved=[{"issue_step": 2}]),
            record(4, previous="not_met"),
        ]
        self.assertEqual(harness_status(trace)["closed_issue_steps"], [2])

    def test_a_refused_complete_does_not_open_an_issue(self):
        trace = [record(1, previous="not_applicable", kind="status"), record(2, previous="not_met")]
        self.assertEqual(harness_status(trace)["open_issues"], [])

    def test_an_action_that_failed_before_running_opens_no_issue(self):
        trace = [record(1, previous="not_applicable", status="error"), record(2, previous="not_met")]
        self.assertEqual(harness_status(trace)["open_issues"], [])

    def test_steps_without_an_accepted_answer_are_skipped(self):
        trace = [
            record(1, previous="not_applicable"),
            {"step": 2, "status": "error"},
            record(3, previous="not_met"),
        ]
        self.assertEqual([issue["step"] for issue in harness_status(trace)["open_issues"]], [3])


class GateProblemTests(unittest.TestCase):
    def setUp(self):
        self.trace = [
            {"step": 1, "observation": {"elements": [{"text": "b98q_clever_catmd"}, {"text": "Hello"}]}},
            {"step": 2, "observation": {"elements": [{"text": "b98q_clever_cat.md", "description": ""}]}},
        ]

    def check(self, checklist, open_issues=()):
        return completion_gate_problems(GOAL, checklist, self.trace, list(open_issues))

    def test_passes_when_every_value_is_shown_where_it_is_cited(self):
        checklist = [item("File name", "b98q_clever_cat.md", 2, 0), item("Note text", "Hello", 1, 1)]
        self.assertEqual(self.check(checklist), [])

    def test_refuses_the_missing_dot(self):
        checklist = [item("File name", "b98q_clever_cat.md", 1, 0)]
        (problem,) = self.check(checklist)
        self.assertIn("b98q_clever_catmd", problem)
        self.assertIn("does not contain", problem)

    def test_refuses_an_empty_checklist(self):
        self.assertIn("completion_checklist is empty", self.check([])[0])

    def test_refuses_a_value_that_is_not_in_the_goal(self):
        # The wrong name appears only after the agent typed: it cannot vouch for itself.
        self.trace[0]["observation"]["elements"][0]["text"] = "my_note"
        self.trace[0]["action"] = {"action_type": "input_text", "index": 0, "text": "b98q_clever_cat"}
        self.trace[1]["observation"]["elements"][0]["text"] = "b98q_clever_catmd"
        checklist = [item("File name", "b98q_clever_catmd", 2, 0)]
        self.assertIn("is not in the goal", self.check(checklist)[0])

    def test_refuses_a_value_that_no_screen_and_not_the_goal_shows(self):
        self.trace[1]["observation"]["elements"].append({"text": "Wrong"})
        problems = self.check([item("Text", "Wrong", 2, 1)])
        self.assertTrue(any("'Wrong' is not in the goal" in problem for problem in problems), problems)

    def test_accepts_a_value_read_on_a_screen_before_typing_started(self):
        # ExpenseAddMultipleFromMarkor: the amounts come from the Markor note, not from the goal.
        # AndroidWorld's goal: it names Pro Expense last, the app the task ends in.
        goal = (
            "Go through the transactions in my_expenses.txt in Markor. "
            "Log the reimbursable transactions in the pro expense."
        )
        checklist = [item("Source", "my_expenses.txt", 1, 0), item("Name", "Pest Control", 3, 0),
                     item("Amount", "155.29", 3, 1)]  # fmt: skip
        # The goal names the file it reads, so the gate wants it listed too (a documented limit).
        self.assertEqual(completion_gate_problems(goal, checklist, self.expense_trace(), []), [])

    @staticmethod
    def expense_trace(expense_list=""):
        markor, expense = "net.gsantner.markor", "com.arduia.expense"
        return [
            {"step": 1, "foreground_package": markor,
             "observation": {"elements": [{"text": "my_expenses.txt"},
                                          {"text": "Pest Control|$155.29|Housing|Monthly recurring"}]},
             "action": {"action_type": "open_app", "app_name": "Pro Expense"}},
            {"step": 2, "foreground_package": expense, "observation": {"elements": [{"text": expense_list}]},
             "action": {"action_type": "input_text", "index": 0, "text": "Pest Control"}},
            {"step": 3, "foreground_package": expense,
             "observation": {"elements": [{"text": "Pest Control"}, {"text": "155.29 USD"}]}},
        ]  # fmt: skip

    def test_a_row_the_form_app_already_listed_cannot_vouch_for_itself(self):
        # Pro Expense starts with the same 100 noise rows as the Markor note.
        trace = self.expense_trace(expense_list="Pest Control 155.29 USD")
        (problem,) = completion_gate_problems(
            "Log the transactions.", [item("Name", "Pest Control", 3, 0)], trace, []
        )
        self.assertIn("already showed it", problem)

    def test_without_typing_no_screen_vouches_for_a_value(self):
        trace = self.expense_trace()
        for record in trace:
            record.pop("action", None)
        (problem,) = completion_gate_problems(
            "Log the transactions.", [item("Name", "Pest Control", 3, 0)], trace, []
        )
        self.assertIn("is not in the goal", problem)

    def test_refuses_a_value_first_read_after_typing_started(self):
        goal = "Log the transactions."
        trace = [
            {"step": 1, "foreground_package": "com.arduia.expense", "observation": {"elements": [{"text": "Name"}]},
             "action": {"action_type": "input_text", "index": 0, "text": "Rent"}},
            {"step": 2, "foreground_package": "net.gsantner.markor", "observation": {"elements": [{"text": "Rent"}]}},
            {"step": 3, "foreground_package": "com.arduia.expense", "observation": {"elements": [{"text": "Rent"}]}},
        ]  # fmt: skip
        (problem,) = completion_gate_problems(goal, [item("Name", "Rent", 3, 0)], trace, [])
        self.assertIn("is not in the goal", problem)

    @staticmethod
    def refused_then_copied_trace():
        typing = {"action_type": "input_text", "index": 0, "text": "Rent"}
        return [
            {"step": 1, "status": "error", "foreground_package": "com.arduia.expense",
             "observation": {"elements": [{"text": "Name"}]}, "action": typing,
             "result": {"error": "Stale screen", "error_type": "ValueError"}},
            {"step": 2, "status": "executed", "foreground_package": "net.gsantner.markor",
             "observation": {"elements": [{"text": "Rent"}]}},
            {"step": 3, "status": "executed", "foreground_package": "com.arduia.expense",
             "observation": {"elements": [{"text": "Name"}]}, "action": typing,
             "result": {"submitted_to_environment": True}},
            {"step": 4, "foreground_package": "com.arduia.expense",
             "observation": {"elements": [{"text": "Rent"}]}},
        ]  # fmt: skip

    def test_refused_typing_does_not_invalidate_a_later_source_read(self):
        for explicit in (False, True):
            trace = self.refused_then_copied_trace()
            if explicit:
                trace[0]["result"]["submitted_to_environment"] = False
            with self.subTest(explicit=explicit):
                self.assertEqual(
                    completion_gate_problems(
                        "Copy from Markor to Pro Expense.", [item("Name", "Rent", 4, 0)], trace, []
                    ),
                    [],
                )

    def test_submitted_uncertain_and_legacy_typing_still_cut_off_source_evidence(self):
        for status, result in (
            ("error", {"submitted_to_environment": True}),
            ("outcome_unknown", {"action_outcome_unknown": True}),
            ("error", {"submitted_to_environment": None}),
            ("executed", {}),
            (None, {}),  # old records do not require a submission or status field
        ):
            trace = self.refused_then_copied_trace()
            trace[0].update(status=status, result=result)
            with self.subTest(status=status, result=result):
                problems = completion_gate_problems(
                    "Copy from Markor to Pro Expense.", [item("Name", "Rent", 4, 0)], trace, []
                )
                self.assertTrue(any("is not in the goal" in p for p in problems), problems)

    def test_actual_refusal_read_type_complete_sequence_passes_without_a_typing_alert(self):
        class ChangingScreens:
            def __init__(self):
                self.reads, self.submitted, self.calls = 0, [], 0

            def observe(self):
                app = "net.gsantner.markor" if self.reads == 1 else "com.arduia.expense"
                text = "Rent" if self.reads in (1, 3) else "Name"
                self.reads += 1
                return Observation(
                    [{"text": text, "editable": True, "enabled": True, "bounds": [0, 0, 100, 100]}],
                    foreground_package=app,
                )

            def execute(self, chosen):
                self.calls += 1
                if self.calls == 1:
                    raise ValueError("Stale screen; action was not submitted.")
                self.submitted.append(chosen)
                return {"submitted_to_environment": True}

        replies = [
            lambda c: {
                "action_type": "input_text",
                "index": 0,
                "text": "Rent",
                "evidence_state": evidence(c),
            },
            lambda c: {
                "action_type": "open_app",
                "app_name": "Pro Expense",
                "evidence_state": evidence(c, previous="unknown"),
            },
            lambda c: {
                "action_type": "input_text",
                "index": 0,
                "text": "Rent",
                "evidence_state": evidence(c, previous="unknown"),
            },
            lambda c: {
                "action_type": "complete",
                "evidence_state": evidence(c, previous="unknown", checklist=[item("Name", "Rent", 4, 0)]),
            },
        ]
        backend, env = ScriptedBackend(replies), ChangingScreens()
        with tempfile.TemporaryDirectory(dir=TEST_TMP) as tmp:
            agent = GuiAgent(
                env, ModelPolicy(backend, images=False, variant="evidence_state"), tmp, completion_gate=True
            )
            for _ in range(4):
                result = agent.step("Copy from Markor to Pro Expense.")
        self.assertEqual([r["status"] for r in agent.trace], ["error", "executed", "executed", "finished"])
        self.assertEqual([a["action_type"] for a in env.submitted], ["open_app", "input_text"])
        self.assertEqual(backend.contexts[-1]["harness_status"]["alerts"], [])
        self.assertEqual(result.data["completion_gate"], "passed")

    def test_refuses_unknown_steps_and_elements(self):
        checklist = [item("A", None, 9, 0), item("B", None, 2, 5)]
        problems = self.check(checklist)
        self.assertIn("step 9", problems[0])
        self.assertIn("element 5", problems[1])

    def test_a_value_cannot_match_across_two_fields(self):
        self.trace[1]["observation"]["elements"] = [{"text": "Create a", "description": "note named"}]
        (problem,) = completion_gate_problems(
            "Write a note here.", [item("Phrase", "a note", 2, 0)], self.trace, []
        )
        self.assertIn("does not contain", problem)

    def test_a_phone_number_matches_its_formatted_display(self):
        # Contacts shows +18570839347 as "+1 857-083-9347" (live run, 8 Oct 2026); digits are compared.
        goal = "Create a new contact for Emilia Wang. Their number is +18570839347."
        shown = [{"text": "+1 857-083-9347"}, {"text": "+1 857-083-9348"}, {"text": "Mobile: (857) 083-9347"}]
        trace = [{"step": 7, "observation": {"elements": shown}}]
        self.assertEqual(completion_gate_problems(goal, [item("Phone", "+18570839347", 7, 0)], trace, []), [])
        (problem,) = completion_gate_problems(goal, [item("Phone", "+18570839347", 7, 1)], trace, [])
        self.assertIn("does not contain", problem)
        # Without the country code the digits are incomplete, so this display is refused.
        (problem,) = completion_gate_problems(goal, [item("Phone", "+18570839347", 7, 2)], trace, [])
        self.assertIn("does not contain", problem)

    def test_digits_never_join_across_punctuation_or_words(self):
        from gui_agent.agent import element_shows

        self.assertFalse(element_shows({"text": "$345.67"}, "34567"))
        self.assertFalse(element_shows({"text": "Due 2026, 10 tasks, 08:00"}, "2026-10-08"))
        self.assertFalse(element_shows({"text": "Call 857 083 or 9347"}, "857-083-9347"))
        self.assertTrue(element_shows({"text": "Call +1 857-083-9347 now"}, "+18570839347"))
        self.assertFalse(element_shows({"text": "12 34"}, "1234"))  # under 7 digits: verbatim only

    def test_digits_only_matching_never_ignores_a_missing_dot(self):
        # The file name is not phone-like, so it is still compared character for character.
        (problem,) = self.check([item("File name", "b98q_clever_cat.md", 1, 0)])
        self.assertIn("b98q_clever_catmd", problem)

    def test_refuses_while_an_issue_is_open(self):
        checklist = [item("Text", "Hello", 1, 1), item("File name", "b98q_clever_cat.md", 2, 0)]
        issue = {"step": 1, "expected": "File created", "observed": "wrong name"}
        (problem,) = self.check(checklist, [issue])
        self.assertIn("issue from step 1", problem)


COMPOSITE_GOAL = (
    "Create a new note in Markor named fine_monkey_edited.md with the following text: Better late than never.."
    " Share the entire content of the note with the phone number +13934735714 via SMS using Simple SMS Messenger"
)


class GoalValueTests(unittest.TestCase):
    def test_file_names_and_phone_numbers_are_taken_from_the_goal(self):
        from gui_agent.agent import goal_values

        self.assertEqual(goal_values(COMPOSITE_GOAL), ["fine_monkey_edited.md", "+13934735714"])
        self.assertEqual(
            goal_values("Create a new contact for Emilia Wang. Their number is +18570839347."),
            ["+18570839347"],
        )

    def test_sentences_numbers_and_dates_are_not_values(self):
        from gui_agent.agent import goal_values

        text = (
            "Your dentist appointment is scheduled for 2 PM on Thursday.. Pay 3.50 by 2026-10-08, e.g. today."
        )
        self.assertEqual(goal_values(text), [])

    def test_a_goal_value_missing_from_the_checklist_is_refused(self):
        trace = [
            {
                "step": 5,
                "observation": {"elements": [{"text": "fine_monkey_edited"}, {"text": "+1 393-473-5714"}]},
            }
        ]
        checklist = [item("Name", "fine_monkey_edited", 5, 0), item("Phone", "+13934735714", 5, 1)]
        (problem,) = completion_gate_problems(COMPOSITE_GOAL, checklist, trace, [])
        self.assertIn("'fine_monkey_edited.md'", problem)
        self.assertIn("names", problem)

    def test_a_file_name_may_be_covered_by_its_name_and_its_extension(self):
        # Markor's new-file dialog shows them in two fields (seen in every recorded run).
        goal = "Create a new note in Markor named fine_monkey_edited.md with the following text: Hi."
        dialog = [
            {"text": "fine_monkey_edited"},
            {"text": ".md", "hint": ".md"},
            {"text": "md", "hint": ".md"},
        ]
        trace = [
            {"step": 4, "observation": {"elements": dialog}},
            {"step": 5, "observation": {"elements": dialog}},
        ]
        both = [item("Name", "fine_monkey_edited", 4, 0), item("Extension", ".md", 4, 1)]
        self.assertEqual(completion_gate_problems(goal, both, trace, []), [])
        # They may cite different steps, as a real run did (editor title at one step, dialog at another).
        apart = [item("Name", "fine_monkey_edited", 5, 0), item("Extension", ".md", 4, 1)]
        self.assertEqual(completion_gate_problems(goal, apart, trace, []), [])
        # The name alone does not cover the file name.
        alone = [item("Name", "fine_monkey_edited", 4, 0)]
        self.assertIn("names 'fine_monkey_edited.md'", completion_gate_problems(goal, alone, trace, [])[0])
        # The dotless extension of v1.0.0 is still refused: the field shows "md", not ".md".
        dotless = [item("Name", "fine_monkey_edited", 4, 0), item("Extension", ".md", 4, 2)]
        self.assertIn("does not contain '.md'", completion_gate_problems(goal, dotless, trace, [])[0])

    def test_a_hint_is_never_evidence(self):
        # Markor's extension field always has hint ".md", whatever it holds: v1.0.0's dotless "md" had it too.
        goal = "Create a new note in Markor named fine_monkey_edited.md with the following text: Hi."
        dialog = [{"text": "fine_monkey_edited"}, {"text": "md", "hint": ".md"}]
        trace = [{"step": 4, "observation": {"elements": dialog}}]
        checklist = [item("Name", "fine_monkey_edited", 4, 0), item("Extension", ".md", 4, 1)]
        self.assertIn("does not contain '.md'", completion_gate_problems(goal, checklist, trace, [])[0])

    def test_an_overwritten_field_is_stale_evidence(self):
        goal = "Create a new note in Markor named fine_monkey_edited.md with the following text: Hi."
        ids = ["markor:id/name", "markor:id/ext"]
        before = [{"text": "fine_monkey_edited", "editable": True}, {"text": ".md", "editable": True}]
        after = [{"text": "fine_monkey_edited", "editable": True}, {"text": "md", "editable": True}]
        trace = [
            {"step": 3, "observation": {"elements": before}, "element_ids": ids},
            {"step": 4, "observation": {"elements": after}, "element_ids": ids},
        ]
        checklist = [item("Name", "fine_monkey_edited", 4, 0), item("Extension", ".md", 3, 1)]
        (problem,) = completion_gate_problems(goal, checklist, trace, [])
        self.assertIn("later step 4", problem)
        trace[1]["observation"]["elements"] = before  # unchanged later: still current
        self.assertEqual(completion_gate_problems(goal, checklist, trace, []), [])

    def test_only_unique_editable_fields_are_followed(self):
        goal = "Share it with the phone number +13934735714 via SMS"
        bubble = {"text": "+13934735714 Hello", "editable": False}
        trace = [
            {"step": 5, "observation": {"elements": [bubble]}, "element_ids": ["sms:id/row"]},
            # A later screen: two rows share the id, and neither is the cited text. Not followed.
            {
                "step": 6,
                "observation": {"elements": [{"text": "x"}, {"text": "y"}]},
                "element_ids": ["sms:id/row"] * 2,
            },
        ]
        self.assertEqual(completion_gate_problems(goal, [item("Phone", "+13934735714", 5, 0)], trace, []), [])
        # Not editable, so a single later row with other text is not followed either.
        trace[1] = {"step": 6, "observation": {"elements": [{"text": "x"}]}, "element_ids": ["sms:id/row"]}
        self.assertEqual(completion_gate_problems(goal, [item("Phone", "+13934735714", 5, 0)], trace, []), [])

    def test_a_goal_value_inside_a_longer_required_value_counts(self):
        goal = "Create a note named a1.md with the text: call +15551234567 now."
        shown = [{"text": "a1.md"}, {"text": "call +15551234567 now"}]
        trace = [{"step": 1, "observation": {"elements": shown}}]
        checklist = [item("Name", "a1.md", 1, 0), item("Text", "call +15551234567 now", 1, 1)]
        self.assertEqual(completion_gate_problems(goal, checklist, trace, []), [])


class FinalAppTests(unittest.TestCase):
    """The goal's last named app must be in front when `complete` is claimed."""

    def test_the_last_app_the_goal_names(self):
        from gui_agent.agent import goal_final_app

        self.assertEqual(goal_final_app(COMPOSITE_GOAL), "Simple SMS Messenger")
        self.assertEqual(
            goal_final_app("Create a new note in Markor named a1.md with the text: Hi."), "Markor"
        )
        self.assertIsNone(
            goal_final_app("Create a new contact for Emilia Wang. Their number is +18570839347.")
        )

    def test_the_prompt_says_where_to_claim_complete(self):
        from gui_agent.policy import EVIDENCE_INSTRUCTION, SYSTEM

        self.assertIn("the last app the goal names", EVIDENCE_INSTRUCTION)
        self.assertNotIn("the last app the goal names", SYSTEM)  # baseline's prompt is unchanged

    def test_complete_is_refused_from_another_app(self):
        # Series-3 composite 201 (Mac, 8 Oct 2026): sent the SMS, went back to Markor, claimed done there.
        trace = [
            {"step": 4, "observation": {"elements": [{"text": "fine_monkey_edited"}, {"text": ".md"}]}},
            {
                "step": 9,
                "observation": {"elements": [{"text": "Better late than never.."}, {"text": "+13934735714"}]},
            },
            {"step": 10, "observation": {"elements": []}, "foreground_package": "net.gsantner.markor"},
        ]
        checklist = [
            item("Name", "fine_monkey_edited", 4, 0),
            item("Extension", ".md", 4, 1),
            item("Text", "Better late than never..", 9, 0),
            item("Phone", "+13934735714", 9, 1),
        ]
        goal = COMPOSITE_GOAL
        (problem,) = completion_gate_problems(goal, checklist, trace, [])
        self.assertIn("Simple SMS Messenger", problem)
        self.assertIn("Markor is in front", problem)
        trace[-1]["foreground_package"] = "com.simplemobiletools.smsmessenger"
        self.assertEqual(completion_gate_problems(goal, checklist, trace, []), [])

    def test_an_episode_claimed_from_the_wrong_app_is_refused(self):
        class InMarkor(Screens):
            def observe(self):
                observation = super().observe()
                observation.foreground_package = "net.gsantner.markor"
                return observation

        def claim(context):
            checklist = [
                item("Name", "fine_monkey_edited", 1, 0),
                item("Extension", ".md", 1, 1),
                item("Text", "Better late than never..", 1, 2),
                item("Phone", "+13934735714", 1, 3),
            ]
            previous = "unknown" if context["previous_evidence"] else "not_applicable"
            return {
                "action_type": "complete",
                "evidence_state": evidence(context, previous=previous, checklist=checklist, indices=[]),
            }

        backend = ScriptedBackend([claim])
        texts = ["fine_monkey_edited", ".md", "Better late than never..", "+13934735714"]
        with tempfile.TemporaryDirectory(dir=TEST_TMP) as tmp:
            agent = GuiAgent(
                InMarkor(texts),
                ModelPolicy(backend, variant="evidence_state", images=False),
                tmp,
                completion_gate=True,
            )
            agent.step(COMPOSITE_GOAL)
        record = agent.trace[0]
        self.assertEqual(record["foreground_package"], "net.gsantner.markor")
        self.assertEqual(record["status"], "completion_refused")
        self.assertIn("Simple SMS Messenger", record["result"]["reasons"][0])

    def test_the_foreground_app_lookup_fails_soft(self):
        import types
        from unittest.mock import patch

        from gui_agent.android_env import AndroidWorldEnvironment

        adapter = AndroidWorldEnvironment(types.SimpleNamespace(controller="c"), None)
        for behaviour in (
            lambda *a, **k: (None, None),
            lambda *a, **k: (_ for _ in ()).throw(RuntimeError("adb")),
        ):
            adb_utils = types.ModuleType("android_world.env.adb_utils")
            adb_utils.get_current_activity = behaviour
            adb_utils.extract_package_name = lambda activity: activity.split("/")[0]
            aw_env = types.ModuleType("android_world.env")
            aw_env.adb_utils = adb_utils
            aw = types.ModuleType("android_world")
            aw.env = aw_env
            modules = {
                "android_world": aw,
                "android_world.env": aw_env,
                "android_world.env.adb_utils": adb_utils,
            }
            with patch.dict(sys.modules, modules):
                self.assertIsNone(adapter._foreground_package())

    def test_no_check_without_a_known_foreground_app_or_a_named_app(self):
        trace = [{"step": 1, "observation": {"elements": [{"text": "+18570839347"}]}}]
        goal = "Create a new contact for Emilia Wang. Their number is +18570839347."
        checklist = [item("Phone", "+18570839347", 1, 0)]
        self.assertEqual(completion_gate_problems(goal, checklist, trace, []), [])
        trace[0]["foreground_package"] = "com.google.android.contacts"
        self.assertEqual(completion_gate_problems(goal, checklist, trace, []), [])


class GateEpisodeTests(unittest.TestCase):
    def test_an_issue_resolved_again_is_ignored_and_one_never_opened_is_refused(self):
        # The OsmAndTrack runs: the model resolved issue 24 at step 25 and listed it again at step 26; the
        # refusal cost an error slot of an episode whose route was complete (docs/osmand-exploration.md).
        def wait(previous_verdict, resolved=(), kind="wait"):
            # Alternating action types, so the no-progress guard does not stop the unchanged screen.
            def reply(context):
                register = evidence(context, previous=previous_verdict, resolved=resolved)
                return {"action_type": kind, "evidence_state": register}

            return reply

        fixed = {"issue_step": 2, "observed_element_indices": [0], "evidence": "The screen shows progress"}
        never = {"issue_step": 9, "observed_element_indices": [0], "evidence": "The screen shows progress"}
        replies = [
            wait("not_applicable"),
            wait("not_met", kind="keyboard_enter"),
            wait("met", [fixed]),
            wait("met", [fixed], kind="keyboard_enter"),
            wait("met", [never]),
        ]
        result, _, trace = run(replies, ["x"], max_steps=5)
        self.assertEqual([step["status"] for step in trace], ["executed"] * 4 + ["error"])
        self.assertEqual(trace[3]["model"]["repeated_resolved_issues"], [2])
        self.assertEqual(trace[3]["model"]["evidence_state"]["resolved_issues"], [])
        self.assertIn("Resolved issue 9 is not an open issue", trace[4]["result"]["error"])
        self.assertEqual((result["errors"], result["refusals"]), (0, 1))

    def test_a_refused_complete_continues_the_episode_and_tells_the_model_why(self):
        def wrong(context):
            register = evidence(context, checklist=[item("Name", "b98q_clever_cat.md", 1, 0)], indices=[])
            return {"action_type": "complete", "evidence_state": register}

        def right(context):
            checklist = [item("Name", "b98q_clever_cat.md", 2, 1)]
            register = evidence(context, previous="unknown", checklist=checklist, indices=[])
            return {"action_type": "complete", "evidence_state": register}

        result, contexts, trace = run([wrong, right], ["b98q_clever_catmd", "b98q_clever_cat.md"])
        self.assertTrue(result["agent_claimed_complete"])
        self.assertEqual(result["completion_refusals"], 1)
        self.assertEqual(result["completion_gate"], "passed")
        self.assertEqual(result["errors"], 0)
        self.assertEqual(trace[0]["status"], "completion_refused")
        refusal = contexts[1]["previous_action_result"]
        self.assertTrue(refusal["completion_refused"])
        self.assertIn("does not contain", refusal["reasons"][0])

    def test_after_the_refusal_limit_the_claim_stands_and_is_marked_overridden(self):
        def empty(context):
            previous = "unknown" if context["previous_evidence"] else "not_applicable"
            register = evidence(context, previous=previous, indices=[])
            return {"action_type": "complete", "evidence_state": register}

        result, _, trace = run([empty, empty, empty], ["x"])
        self.assertTrue(result["agent_claimed_complete"])
        self.assertEqual(result["completion_refusals"], 2)
        self.assertEqual(result["completion_gate"], "overridden")
        self.assertEqual(result["stop_reason"], "agent_done")
        self.assertEqual(len(trace), 3)

    def test_resolving_the_open_issue_lets_complete_pass(self):
        def first(context):
            return {"action_type": "wait", "evidence_state": evidence(context)}

        def second(context):
            return {"action_type": "keyboard_enter", "evidence_state": evidence(context, previous="not_met")}

        def finish(context):
            fixed = {"issue_step": 2, "observed_element_indices": [0], "evidence": "Name shown with its dot"}
            checklist = [item("Name", "b98q_clever_cat.md", 3, 0)]
            register = evidence(context, previous="met", resolved=[fixed], checklist=checklist)
            return {"action_type": "complete", "evidence_state": register}

        result, contexts, _ = run([first, second, finish], ["b98q_clever_cat.md"])
        self.assertEqual([issue["step"] for issue in contexts[2]["harness_status"]["open_issues"]], [2])
        self.assertEqual(result["completion_gate"], "passed")
        self.assertEqual(result["completion_refusals"], 0)

    def test_a_refused_complete_does_not_count_toward_no_progress(self):
        def act(context):
            return {"action_type": "wait", "evidence_state": evidence(context, previous=previous(context))}

        def claim(context):
            register = evidence(context, previous=previous(context), indices=[])
            return {"action_type": "complete", "evidence_state": register}

        # Steps 1, 3 and 4 are the same wait on the same screen. Were the refused claim at step 2 counted,
        # the last three signatures would differ and the episode would go on to step 5.
        result, _, trace = run([act, claim, act, act, act], ["x"])
        self.assertEqual(result["stop_reason"], "no_progress")
        self.assertEqual(len(trace), 4)
        self.assertEqual(trace[1]["status"], "completion_refused")

    def test_without_the_gate_complete_ends_the_episode_at_once(self):
        replies = [lambda context: {"action_type": "complete"}]
        result, _, trace = run(replies, ["x"], variant="baseline", gate=False)
        self.assertTrue(result["agent_claimed_complete"])
        self.assertEqual(result["completion_refusals"], 0)
        self.assertIsNone(result["completion_gate"])
        self.assertEqual(len(trace), 1)

    def test_infeasible_is_never_gated(self):
        def infeasible(context):
            return {"action_type": "infeasible", "evidence_state": evidence(context, indices=[])}

        result, _, _ = run([infeasible], ["x"])
        self.assertFalse(result["agent_claimed_complete"])
        self.assertEqual(result["stop_reason"], "infeasible")


class StatusInContextTests(unittest.TestCase):
    def test_progress_notes_reach_every_later_step(self):
        def step(context):
            note = "SMS sent" if context["step"] == 1 else None
            # Alternate, so the no-progress guard (same screen, same action) does not end the episode.
            kind = "wait" if context["step"] % 2 else "keyboard_enter"
            return {"action_type": kind, "progress_note": note}

        replies = [step] * 15
        _, contexts, _ = run(replies, ["x"], variant="baseline", gate=False, max_steps=15)
        last = contexts[-1]
        self.assertEqual(last["step"], 15)
        self.assertEqual(last["harness_status"]["progress"], [{"step": 1, "note": "SMS sent"}])
        self.assertEqual(last["harness_status"]["open_issues"], [])
        self.assertEqual(list(last)[-1], "harness_status")

    def test_earlier_steps_are_replayed_with_the_answers_unchanged(self):
        backend = ScriptedBackend([lambda context: {"action_type": "wait"}] * 3)
        run(None, ["x"], variant="baseline", gate=False, max_steps=3, backend=backend)
        third = backend.requests[2]
        self.assertEqual(
            [m["role"] for m in third], ["system", "user", "assistant", "user", "assistant", "user"]
        )
        self.assertEqual([json.loads(third[i]["content"])["step"] for i in (1, 3, 5)], [1, 2, 3])
        # Earlier turns are the same bytes in every later request: a stable prefix providers can cache.
        self.assertEqual(backend.requests[1][:3], third[:3])
        self.assertEqual(json.loads(third[2]["content"])["action_type"], "wait")


class TranscriptHistoryTests(unittest.TestCase):
    def test_oldest_steps_are_dropped_a_chunk_at_a_time_past_the_budget(self):
        trace = [{"step": n, "observation_text": "x" * 100} for n in range(1, 26)]
        self.assertEqual(len(transcript_history(trace, budget=10_000, chunk=10)), 25)
        kept = transcript_history(trace, budget=4_000, chunk=10)  # 25 entries of ~200 chars
        self.assertEqual([entry["step"] for entry in kept], list(range(11, 26)))

    def test_the_newest_chunk_is_never_dropped(self):
        trace = [{"step": n, "observation_text": "x" * 1000} for n in range(1, 6)]
        self.assertEqual(len(transcript_history(trace, budget=10, chunk=10)), 5)

    def test_a_late_start_names_the_dropped_steps(self):
        from gui_agent.policy import transcript_messages

        history = [
            {"step": 11, "observation_id": "a", "observation_text": "t", "answer": "{}", "result": None}
        ]
        first = json.loads(transcript_messages("system", "Goal", history, "{}")[1]["content"])
        self.assertTrue(first["omitted_steps"].startswith("1-10"))
        self.assertEqual(first["goal"], "Goal")

    def test_a_step_without_a_reply_joins_the_next_user_turn(self):
        from gui_agent.policy import transcript_messages

        history = [
            {
                "step": 1,
                "observation_id": "a",
                "observation_text": "t",
                "answer": None,
                "result": {"error": "x"},
            },
        ]
        messages = transcript_messages("system", "Goal", history, '{"current": true}')
        self.assertEqual([m["role"] for m in messages], ["system", "user"])
        self.assertIn('{"current": true}', messages[1]["content"])

    def test_evidence_state_sees_its_open_issues(self):
        def first(context):
            return {"action_type": "wait", "evidence_state": evidence(context)}

        def second(context):
            return {"action_type": "wait", "evidence_state": evidence(context, previous="not_met")}

        def third(context):
            return {"action_type": "wait", "evidence_state": evidence(context, previous="met")}

        _, contexts, _ = run([first, second, third], ["x"], max_steps=3)
        self.assertEqual([issue["step"] for issue in contexts[2]["harness_status"]["open_issues"]], [2])


class SchemaTests(unittest.TestCase):
    def test_both_variants_may_write_a_progress_note(self):
        for evidence_state in (False, True):
            schema = action_schema(evidence_state=evidence_state)
            self.assertIn("progress_note", schema["properties"])
            self.assertIn("progress_note", schema["required"])

    def test_the_schema_is_the_same_on_every_step(self):
        # A schema that changed per step (it once pinned the observation_id) invalidates the provider's
        # prompt cache on every request; the policy checks the cited observation_id instead.
        self.assertEqual(action_schema(evidence_state=True), action_schema(evidence_state=True))
        register = action_schema(evidence_state=True)["properties"]["evidence_state"]["properties"]
        self.assertEqual(register["observation_id"], {"type": "string"})

    def test_the_register_holds_resolved_issues_and_a_completion_checklist(self):
        schema = action_schema(evidence_state=True)
        register = schema["properties"]["evidence_state"]
        self.assertIn("resolved_issues", register["required"])
        self.assertIn("completion_checklist", register["required"])

    def test_resolving_an_issue_that_is_not_open_is_rejected(self):
        observation = Observation([{"text": "x", "enabled": True}], 100, 100)
        context = {"observation_id": observation_id(observation)}
        schema = action_schema(evidence_state=True)
        action = {key: None for key in schema["properties"]}
        action.update(
            action_type="wait",
            evidence_state=evidence(
                context,
                previous="met",
                resolved=[{"issue_step": 4, "observed_element_indices": [0], "evidence": "fixed"}],
            ),
        )
        with self.assertRaisesRegex(ValueError, "not an open issue"):
            normalize_action(
                json.dumps(action),
                observation,
                evidence_state=True,
                previous_evidence={},
                open_issue_steps=[2],
            )

    def test_a_rejected_answer_leaves_no_progress_note(self):
        observation = Observation([{"text": "x", "enabled": True}], 100, 100)
        action = {key: None for key in action_schema()["properties"]}
        action.update(action_type="click", index=5, progress_note="SMS sent")
        report = {}
        with self.assertRaises(ValueError):
            normalize_action(json.dumps(action), observation, report=report)
        self.assertNotIn("progress_note", report)

    def test_a_long_progress_note_is_cut_not_refused(self):
        observation = Observation([{"text": "x", "enabled": True}], 100, 100)
        action = {key: None for key in action_schema()["properties"]}
        action.update(action_type="wait", progress_note="n" * 500)
        report = {}
        normalize_action(json.dumps(action), observation, report=report)
        self.assertEqual(len(report["progress_note"]), 300)

    def test_a_malformed_checklist_is_rejected(self):
        observation = Observation([{"text": "x", "enabled": True}], 100, 100)
        context = {"observation_id": observation_id(observation)}
        schema = action_schema(evidence_state=True)
        action = {key: None for key in schema["properties"]}
        broken = {"requirement": "Name", "required_value": "", "step": 1, "element_index": 0}
        register = evidence(context, checklist=[broken], indices=[])
        action.update(action_type="complete", evidence_state=register)
        with self.assertRaisesRegex(ValueError, "completion_checklist is malformed"):
            normalize_action(json.dumps(action), observation, evidence_state=True)

    def test_a_progress_note_lands_in_the_report(self):
        observation = Observation([{"text": "x", "enabled": True}], 100, 100)
        action = {key: None for key in action_schema()["properties"]}
        action.update(action_type="wait", progress_note="Opened Markor")
        report = {}
        normalize_action(json.dumps(action), observation, report=report)
        self.assertEqual(report["progress_note"], "Opened Markor")
        self.assertEqual(report["ignored_fields"], [])


class GateValueMatchingTests(unittest.TestCase):
    """A longer value on screen is not the required value (review of #49, 8 Oct 2026)."""

    GOAL = "Create a note in Markor named meeting.txt and send it to +18570839347 using Simple SMS Messenger."

    def test_a_longer_file_name_or_phone_number_is_refused_at_runtime(self):
        # Step 1 cites a backup file and a phone number with an extra digit: the first claim must be
        # refused, not passed. Step 2 cites the right elements and passes.
        texts = ["File meeting.txt.bak", "+1 857-083-93470", "meeting.txt", "+1 857-083-9347"]
        claims = [
            [item("File name", "meeting.txt", 1, 0), item("Phone", "+18570839347", 1, 1)],
            [item("File name", "meeting.txt", 2, 2), item("Phone", "+18570839347", 2, 3)],
        ]

        def claim(checklist):
            return lambda context: {
                "action_type": "complete",
                "evidence_state": evidence(context, previous=previous(context), checklist=checklist),
            }

        backend = ScriptedBackend([claim(checklist) for checklist in claims])
        with tempfile.TemporaryDirectory(dir=TEST_TMP) as tmp:
            agent = GuiAgent(
                Screens(texts),
                ModelPolicy(backend, variant="evidence_state", images=False),
                tmp,
                completion_gate=True,
            )
            result = evaluate_episode(agent, self.GOAL)
            trace = agent.trace
        self.assertEqual(trace[0]["status"], "completion_refused")
        reasons = " ".join(trace[0]["result"]["reasons"])
        self.assertIn("meeting.txt.bak", reasons)
        self.assertIn("93470", reasons)
        self.assertEqual((trace[1]["result"]["completion_gate"], result["steps"]), ("passed", 2))

    def test_a_split_file_name_cannot_combine_two_other_files(self):
        # Markor's file list shows meeting.md and other.txt, but no meeting.txt: the name cited from one
        # row and the extension from the other must not cover the goal's file name.
        texts = ["File meeting.md", "File other.txt"]
        checklist = [item("File name", "meeting", 1, 0), item("Extension", ".txt", 1, 1)]
        trace = [{"step": 1, "observation": {"elements": [{"text": text} for text in texts]}}]
        problems = completion_gate_problems(self.GOAL, checklist, trace, [])
        self.assertTrue(any("'meeting'" in problem for problem in problems), problems)
        self.assertTrue(any("'.txt'" in problem for problem in problems), problems)

    def test_values_must_be_whole_on_screen(self):
        from gui_agent.agent import element_shows

        refused = [
            ("File meeting.txt.bak", "meeting.txt"),
            ("my_meeting.txt", "meeting.txt"),
            ("old-meeting.txt", "meeting.txt"),
            ("+1 857-083-93470", "+18570839347"),
            ("+185708393470", "+18570839347"),
            ("Call +18570839347 9", "+18570839347"),  # one run: 185708393479
            ("kind_tiger_arURtxt", "kind_tiger_arUR"),  # the dot was lost: not the name of this file
            ("notes.txt.bak", ".txt"),
            ("Thiagos", "Thiago"),
            # A split citation's halves must stand alone: a name or an extension inside another file's
            # name could come from two different files (review of the successor branch).
            ("File meeting.md", "meeting"),
            ("kind_tiger_arUR.txt", "kind_tiger_arUR"),
            ("File other.txt", ".txt"),
        ]
        shown = [
            ("meeting.txt", "meeting.txt"),
            ("Saved meeting.txt", "meeting.txt"),
            ("Open meeting.txt.", "meeting.txt"),
            ("+1 857-083-9347", "+18570839347"),
            ("+18570839347", "+18570839347"),
            ("To: +1 (857) 083-9347, now", "+18570839347"),
            ("kind_tiger_arUR", "kind_tiger_arUR"),  # Markor's editor title: the name of a split citation
            (".txt", ".txt"),  # the new-file dialog's extension field: its extension
            ("Extension: .txt", ".txt"),
            ("Thiago Silva", "Thiago"),
            ("Dry cleaning is ready for pick-up.. 7:21 PM", "Dry cleaning is ready for pick-up.."),
        ]
        for text, value in refused:
            with self.subTest(refused=text):
                self.assertFalse(element_shows({"text": text}, value))
        for text, value in shown:
            with self.subTest(shown=text):
                self.assertTrue(element_shows({"text": text}, value))


class CompletionInstructionTests(unittest.TestCase):
    """Both variants' prompts agree on when `complete` may rest on an earlier screen (review of #49)."""

    def test_complete_may_rest_on_an_earlier_uncontradicted_screen_in_both_variants(self):
        from gui_agent.policy import EVIDENCE_INSTRUCTION, SYSTEM

        (line,) = [line for line in SYSTEM.splitlines() if line.startswith("- complete:")]
        # A saved note and a sent SMS never share one screen, so "the current observation shows the
        # outcome" cannot hold for the composite task; earlier evidence counts unless contradicted later.
        self.assertNotIn("current observation shows", line)
        self.assertIn("earlier screen of this episode", line)
        self.assertIn("contradicts", line)
        self.assertIn("Cite screens already seen", EVIDENCE_INSTRUCTION)
        # The final app is a separate condition, stated where the gate enforces it (evidence_state).
        self.assertIn("the last app the goal names", EVIDENCE_INSTRUCTION)


if __name__ == "__main__":
    unittest.main()
