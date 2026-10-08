"""scripts/trajectory.py: rebuilt requests equal what the policy sent; dumps per attempt."""

import json
import shutil
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(
    0, str(Path(__file__).resolve().parent)
)  # so "python -m unittest tests.<module>" finds support
from support import ROOT, TEST_TMP

sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "scripts"))
import trajectory  # noqa: E402

from gui_agent.agent import GuiAgent, Observation  # noqa: E402
from gui_agent.policy import ModelPolicy, action_schema  # noqa: E402
from gui_agent.runner import source_hash  # noqa: E402

GOAL = "Create a new note in Markor named fine_monkey_edited.md with the following text: Hi."


class Screens:
    """A screen whose first element's text follows what the agent types."""

    def __init__(self):
        self.value = "start"

    def observe(self):
        elements = [{"text": self.value, "editable": True, "enabled": True}, {"text": ".md", "enabled": True}]
        return Observation(elements, 100, 100)

    def execute(self, action):
        self.value = action.get("text", self.value + "+")
        return {"submitted_to_environment": True}

    def verify(self):
        return 1.0


class Recording:
    """A backend that answers from a script and keeps every request it received."""

    name, model = "fixture", "fixture-model"

    def __init__(self, replies):
        self.replies, self.requests = list(replies), []

    def complete(self, messages, schema, image, metadata):
        self.requests.append(json.loads(json.dumps(messages)))
        context = json.loads(messages[-1]["content"].split("\n")[-1])
        metadata.update(request_count=1, actual_model=self.model)
        return self.replies.pop(0)(context, schema)


def register(context, previous, checklist=()):
    return {
        "observation_id": context["observation_id"],
        "observed_element_indices": [0],
        "reason": "visible",
        "expected_postcondition": "the field changes",
        "previous_postcondition": previous,
        "previous_postcondition_reason": "" if previous == "not_applicable" else "seen",
        "resolved_issues": [],
        "completion_checklist": list(checklist),
    }


def answer(schema, **fields):
    action = {key: None for key in schema["properties"]}
    action.update(fields)
    return json.dumps(action)


def episode(variant):
    """Five steps: a typed value with a note, a rejected answer, a not_met, a refused complete, a click."""
    evidence = variant == "evidence_state"

    def typed(context, schema):
        extra = {"evidence_state": register(context, "not_applicable")} if evidence else {}
        return answer(
            schema,
            action_type="input_text",
            index=0,
            text="fine_monkey_edited",
            progress_note="Name typed",
            **extra,
        )

    def rejected(context, schema):
        return answer(schema, action_type="click", index=9)  # no such element: rejected, no register kept

    def not_met(context, schema):
        extra = {"evidence_state": register(context, "not_met")} if evidence else {}
        return answer(schema, action_type="keyboard_enter", **extra)

    def claim(context, schema):
        if not evidence:
            return answer(schema, action_type="wait")
        reg = register(
            context,
            "met",
            [{"requirement": "Name", "required_value": "fine_monkey_edited", "step": 1, "element_index": 0}],
        )
        reg["observed_element_indices"] = []
        return answer(schema, action_type="complete", evidence_state=reg)

    def click(context, schema):
        extra = {"evidence_state": register(context, "unknown")} if evidence else {}
        return answer(schema, action_type="click", index=1, **extra)

    backend = Recording([typed, rejected, not_met, claim, click])
    with tempfile.TemporaryDirectory(dir=TEST_TMP) as tmp:
        agent = GuiAgent(
            Screens(),
            ModelPolicy(backend, variant=variant, images=False),
            tmp,
            completion_gate=evidence,
            max_errors=5,
        )
        for _ in range(5):
            agent.step(GOAL)
        trace = [
            json.loads(line) for line in (Path(tmp) / "trace.jsonl").read_text(encoding="utf-8").splitlines()
        ]
    statuses = [record["status"] for record in trace]
    assert "error" in statuses, statuses  # the fixture must exercise a rejected answer
    return backend.requests, trace


class RebuildTests(unittest.TestCase):
    def test_rebuilt_requests_equal_what_the_policy_sent(self):
        for variant in ("baseline", "evidence_state"):
            with self.subTest(variant=variant):
                sent, trace = episode(variant)
                rebuilt = trajectory.rebuild_requests(trace, GOAL, variant, images=False)
                self.assertEqual(len(sent), 5)
                self.assertEqual([rebuilt[record["step"]] for record in trace], sent)

    def test_a_step_that_sent_nothing_gets_no_request(self):
        _, trace = episode("baseline")
        trace[1]["model"] = {"request_count": 0}  # e.g. a missing key stopped the transport before sending
        rebuilt = trajectory.rebuild_requests(trace, GOAL, "baseline", images=False)
        self.assertNotIn(2, rebuilt)
        self.assertIn(3, rebuilt)

    def test_the_screenshot_is_a_file_reference_on_the_current_turn(self):
        _, trace = episode("baseline")
        trace[2]["screenshot"] = "screen_003.png"
        messages = trajectory.rebuild_requests(trace, GOAL, "baseline")[3]
        self.assertEqual(messages[-1]["attachments"], [{"type": "image", "file": "screen_003.png"}])
        self.assertNotIn("attachments", messages[1])


class DumpTests(unittest.TestCase):
    def collection(self, run_hash):
        _, trace = episode("evidence_state")
        root = Path(tempfile.mkdtemp(dir=TEST_TMP))
        self.addCleanup(shutil.rmtree, root, ignore_errors=True)
        attempt = root / "attempts" / "a1"
        attempt.mkdir(parents=True)
        (attempt / "trace.jsonl").write_text("".join(json.dumps(r) + "\n" for r in trace), encoding="utf-8")
        row = {
            "attempt_id": "a1",
            "run_directory": "attempts/a1",
            "task": "MarkorCreateNote",
            "seed": 201,
            "variant": "evidence_state",
            "goal": GOAL,
            "verifier_score": 1.0,
        }
        metadata = {"code_sha256": run_hash, "preflight": {"image_input_enabled": False}}
        (root / "results.json").write_text(
            json.dumps({"metadata": metadata, "rows": [row]}), encoding="utf-8"
        )
        return root

    def test_a_run_of_this_code_gets_its_requests(self):
        root = self.collection(source_hash())
        out = root / "out"
        (path,) = trajectory.dump(root, out)
        data = json.loads(path.read_text(encoding="utf-8"))
        self.assertEqual(data["format"], "GUI_TRAJECTORY_V1")
        self.assertEqual(data["action_schema"], action_schema(evidence_state=True))
        self.assertEqual(len(data["steps"]), 5)
        self.assertEqual(data["steps"][0]["request"][0]["role"], "system")
        self.assertEqual(data["steps"][0]["progress_note"], "Name typed")
        self.assertTrue(data["steps"][3]["result"]["completion_refused"])
        md = path.with_suffix(".md").read_text(encoding="utf-8")
        self.assertTrue(md.startswith("# MarkorCreateNote · seed 201"))
        self.assertIn('"previous_evidence"', md)  # the context, not cut off by the element list
        self.assertIn("Evidence register:", md)

    def test_the_default_output_is_under_runs_never_next_to_the_collection(self):
        from unittest.mock import patch

        root = self.collection(source_hash())
        repo = root / "repo"  # stands in for the repository root, so the test never writes into the real one
        with patch.object(trajectory, "ROOT", repo):
            (path,) = trajectory.dump(root)
        self.assertEqual(path.parent, repo / "runs" / "trajectories" / root.name)

    def test_a_run_of_other_code_keeps_its_steps_but_not_the_requests(self):
        root = self.collection("0" * 64)
        data = json.loads(trajectory.dump(root, root / "out")[0].read_text(encoding="utf-8"))
        self.assertIsNone(data["steps"][0]["request"])
        self.assertIsNone(data["system_prompt"])
        self.assertIn("source hash differs", data["code"]["requests"])
        self.assertEqual(data["steps"][0]["action"]["text"], "fine_monkey_edited")


if __name__ == "__main__":
    unittest.main()
