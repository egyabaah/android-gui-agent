"""GUI agent core: observation, action contract, step loop and episode evaluation.

runner.py runs one GuiAgent per episode through evaluate_episode; policy.py (model side) and
android_env.py (emulator side) import the contract and the Observation type from here.
Imports only the standard library and the project's own supervisor module; no third-party packages.
"""

import hashlib
import json
import math
import os
import re
import time
from dataclasses import dataclass, field
from pathlib import Path

from .supervisor import atomic_json


@dataclass
class Observation:
    """What the agent sees at one step: accessibility elements, screen size and an optional screenshot.

    `elements` are the dicts built by android_env.serialize_elements; the model names one by its list
    index. `image_bytes` is not part of as_dict(): it is saved with the trace and, when images are on,
    sent to the model.
    """

    elements: list[dict]
    width: int = 1080
    height: int = 2400
    screen: str = ""
    image_bytes: bytes | None = None
    image_format: str = "png"

    def as_dict(self):
        return {"elements": self.elements, "width": self.width, "height": self.height, "screen": self.screen}


@dataclass
class StepResult:
    """What GuiAgent.step returns; `done` ends the episode.

    `data["stop_reason"]` is "continue" while the episode runs and names the cause once it is done;
    then `data["claimed_complete"]` holds the agent's own claim, never the verifier's score.
    """

    done: bool
    data: dict = field(default_factory=dict)


def observation_fingerprint(observation):
    """Fingerprint of the accessible UI (elements and size, not the screenshot).

    Unlike observation_id it covers neither the `screen` label nor the image bytes, so a blinking cursor
    (the pixels change, the elements do not) leaves it stable. Used only for `before_observation_sha256`
    in a step's result.
    """
    visible = {"elements": observation.elements, "width": observation.width, "height": observation.height}
    return hashlib.sha256(json.dumps(visible, sort_keys=True, ensure_ascii=False).encode()).hexdigest()


def observation_id(observation):
    """Same identity supplied to both model-policy variants: it covers everything the model is shown.

    That is the elements, the size, the `screen` label and the screenshot bytes. evidence_state must
    cite this ID, so an evidence register written for another observation is rejected.
    """
    payload = json.dumps(observation.as_dict(), ensure_ascii=False, sort_keys=True).encode("utf-8")
    return hashlib.sha256(payload + (observation.image_bytes or b"")).hexdigest()


def observation_text(observation):
    """Bounded, canonical visible UI text for historical context (no old screenshots)."""
    lines = [f"screen={str(observation.screen)[:180]} size={observation.width}x{observation.height}"]
    for index, element in enumerate(observation.elements[:30]):
        fields = ("text", "description", "hint", "resource_id", "bounds")
        details = " ".join(f"{key}={str(element[key])[:120]}" for key in fields if element.get(key))
        lines.append(f"[{index}] {details}"[:300])
    if len(observation.elements) > 30:
        lines.append(f"... {len(observation.elements) - 30} more elements")
    return "\n".join(lines)[:6000]


ELEMENT_TEXT_FIELDS = ("text", "description", "hint")
# A value made only of a leading +, digits and phone punctuation (spaces, dashes, brackets), with at least
# PHONE_MIN_DIGITS digits. Apps display such numbers formatted: Contacts shows "+18570839347" as
# "+1 857-083-9347".
PHONE_LIKE = re.compile(r"\+?[\d\s()\-]*\d[\d\s()\-]*")
PHONE_MIN_DIGITS = 7
# One run of a number on screen: digits joined only by phone punctuation. A dot, comma, colon or word ends
# the run, so "$345.67" holds the runs "345" and "67", never "34567".
NUMBER_RUN = re.compile(r"\+?\d[\d\s()\-]*\d|\d")


def _digits(text):
    """Only the digits of `text`: "+1 857-083-9347" -> "18570839347"."""
    return "".join(ch for ch in text if ch.isdigit())


def element_shows(element, value):
    """Whether one of the element's visible strings (text, description, hint) shows `value`.

    Each field is checked on its own, so a value cannot match across the boundary of two fields. The match
    is verbatim, except for a phone-like value (PHONE_LIKE, at least PHONE_MIN_DIGITS digits): its digits
    must appear within one number run on screen (NUMBER_RUN), whatever the display formatting. A dot, a
    letter or an underscore is never dropped, so "b98q_clever_catmd" still does not show
    "b98q_clever_cat.md", and "$345.67" does not show "34567".
    """
    digits = _digits(value)
    phone = PHONE_LIKE.fullmatch(value) is not None and len(digits) >= PHONE_MIN_DIGITS
    for key in ELEMENT_TEXT_FIELDS:
        shown = str(element.get(key) or "")
        if value in shown:
            return True
        if phone and any(digits in _digits(run) for run in NUMBER_RUN.findall(shown)):
            return True
    return False


# The transcript the policy replays is bounded by its size, not by a step count. About 200,000 characters
# of JSON is roughly 60k tokens, which keeps a request under 80k tokens with the system prompt, the
# current observation and the screenshot; Claude Haiku 5.5's price rises above 100k-token prompts.
TRANSCRIPT_CHAR_BUDGET = 200_000
# Steps are dropped 10 at a time, so the start of the transcript, and with it every cached prefix,
# changes rarely instead of on every step.
TRANSCRIPT_DROP_CHUNK = 10


def transcript_history(trace, *, budget=TRANSCRIPT_CHAR_BUDGET, chunk=TRANSCRIPT_DROP_CHUNK):
    """Every earlier step as the policy replays it: step, observation text, the model's answer, the result.

    Only fields the policy sends are kept, so the size budget measures what a request carries.

    `answer` is the reply text the transport returned (cut to its JSON object in the prompt and
    json_object modes, key-redacted; None when no reply arrived), so the
    policy can replay it unchanged as an assistant turn. Old screenshots are never included. When the
    entries exceed `budget` characters as JSON, the oldest are dropped `chunk` at a time; the harness
    status keeps the progress notes and open issues of dropped steps.
    """
    entries = [
        {
            "step": r.get("step"),
            "observation_id": r.get("observation_id"),
            "observation_text": r.get("observation_text"),
            "answer": (r.get("model") or {}).get("answer_text"),
            "result": r.get("result"),
        }
        for r in trace
    ]
    sizes = [len(json.dumps(entry, ensure_ascii=False)) for entry in entries]
    start = 0
    while sum(sizes[start:]) > budget and start + chunk < len(entries):
        start += chunk
    return entries[start:]


def harness_status(trace):
    """The status the harness keeps across the whole episode, rebuilt from the trace (not from the model).

    `progress`: every non-empty `progress_note` the model wrote, with its step. Unlike the transcript,
    which drops its oldest steps past a size budget, this list is never cut. (Up to v1.1.0 the history
    held only the last 12 steps, and v1.0.0 composite seed 203 re-sent an SMS it had sent 16 steps
    earlier.) `open_issues` (evidence_state only): one entry per `not_met` verdict, naming the
    expectation that failed, until a later register lists it under `resolved_issues`. A verdict on a
    refused `complete` opens nothing (the refusal reasons already reach the model as that step's result),
    and neither does a step whose action failed before it ran: its expectation was never tested. Steps
    without an accepted answer have no note and no register, so they add nothing.
    """
    progress, issues, previous = [], {}, None
    for record in trace:
        model = record.get("model") or {}
        note = model.get("progress_note")
        if isinstance(note, str) and note.strip():
            progress.append({"step": record["step"], "note": note.strip()})
        evidence = model.get("evidence_state")
        if not isinstance(evidence, dict):
            continue
        if evidence.get("previous_postcondition") == "not_met" and previous is not None:
            expected, kind, ran = previous
            if kind != "status" and ran:
                issues[record["step"]] = {
                    "step": record["step"],
                    "expected": expected,
                    "observed": evidence.get("previous_postcondition_reason"),
                }
        for resolved in evidence.get("resolved_issues") or []:
            issues.pop(resolved.get("issue_step"), None)
        previous = (
            evidence.get("expected_postcondition"),
            (record.get("action") or {}).get("action_type"),
            record.get("status") != "error",
        )
    return {"progress": progress, "open_issues": list(issues.values())}


def completion_gate_problems(goal, checklist, trace, open_issues):
    """Why a `complete` claim cannot be accepted yet; an empty list means the claim passes the gate.

    Checked in code, never by the model: no issue may be open, the checklist may not be empty, and each
    item must cite an element of an observation in this episode's trace (by step and index). An item
    with a `required_value` must quote that value verbatim from the goal, and the cited element must show
    it (element_shows: verbatim, or for a phone number its digits in one number run), so
    "b98q_clever_catmd" on screen cannot stand in for "b98q_clever_cat.md". The goal is
    the text the agent is given anyway; task parameters and verifier state are never read.
    Known limits: the model chooses the requirements, so an item it leaves out is not checked, and an
    item with `required_value: null` (a fact without a value, e.g. "SMS sent") is checked only for a
    valid citation. The gate makes a false claim harder and visible in the trace; it is not a verifier.
    """
    problems = [
        f"The issue from step {issue['step']} is still open: expected {issue['expected']!r}, observed "
        f"{issue['observed']!r}. Fix it, or list it under resolved_issues with the evidence."
        for issue in open_issues
    ]
    if not checklist:
        problems.append(
            "completion_checklist is empty: list each requirement of the goal with the step and element "
            "that shows it."
        )
    observations = {record["step"]: record.get("observation") for record in trace}
    for item in checklist:
        step, index, value = item["step"], item["element_index"], item.get("required_value")
        elements = (observations.get(step) or {}).get("elements")
        if elements is None:
            problems.append(f"{item['requirement']}: step {step} has no observation in this episode.")
            continue
        if not 0 <= index < len(elements):
            problems.append(f"{item['requirement']}: step {step} has no element {index}.")
            continue
        if value is None:
            continue
        if value not in goal:
            problems.append(f"{item['requirement']}: required_value {value!r} does not appear in the goal.")
        elif not element_shows(elements[index], value):
            shown = " | ".join(str(elements[index].get(key) or "") for key in ELEMENT_TEXT_FIELDS)
            problems.append(
                f"{item['requirement']}: step {step} element {index} shows {shown[:120]!r}, which does not "
                f"contain {value!r}."
            )
    return problems


class ActionOutcomeUnknown(RuntimeError):
    """The UI transport may have submitted an action; never replay it blindly."""


# The only apps the agent may open. The prompt and the response schema in policy.py
# import this tuple, so the model is told exactly what the validator accepts.
APP_NAMES = ("Contacts", "Markor", "Simple SMS Messenger")

# The subset of AndroidWorld's JSONAction the agent may send: action_type -> (allowed, required fields).
# The sets are exactly the fields the model may send. Anything else (for example clear_text) is added
# by android_env or rejected by validate_action. `status` is the terminal action: step() ends the
# episode on it and never sends it to the device.
ACTION_CONTRACTS = {
    "click": ({"index", "x", "y"}, set()),
    "input_text": ({"index", "text"}, {"index", "text"}),
    "open_app": ({"app_name"}, {"app_name"}),
    "scroll": ({"direction"}, {"direction"}),
    "navigate_back": (set(), set()),
    "navigate_home": (set(), set()),
    "keyboard_enter": (set(), set()),
    "wait": (set(), set()),
    "status": ({"goal_status"}, {"goal_status"}),
}


def validate_action(action, observation):
    """Strict contract before an action may run; a bool never counts as an int."""
    if not isinstance(action, dict):
        raise ValueError("The action must be a JSON object.")
    kind = action.get("action_type")
    # isinstance first: a list or dict from a prompt-mode reply is unhashable and would raise
    # TypeError in the lookup, which loses the provider metadata that ValueError keeps.
    if not isinstance(kind, str) or kind not in ACTION_CONTRACTS:
        raise ValueError(f"Unknown action type: {kind}.")
    allowed, required = ACTION_CONTRACTS[kind]
    keys = set(action) - {"action_type"}
    if not required <= keys:
        raise ValueError(f"{kind} requires {', '.join(sorted(required - keys))}.")
    if not keys <= allowed:
        raise ValueError(f"{kind} does not take {', '.join(sorted(keys - allowed))}.")
    if kind == "click" and keys not in ({"index"}, {"x", "y"}):
        raise ValueError("click requires index or both x and y.")
    if "index" in action:
        index = action["index"]
        if type(index) is not int or not 0 <= index < len(observation.elements):
            raise ValueError("index is not an element of the current observation.")
        element = observation.elements[index]
        if element.get("enabled") is False:
            raise ValueError("The target element is disabled.")
        # AndroidWorld refuses an index target without a bounding box. Rejecting it here keeps
        # that a normal, recorded error instead of an "action outcome unknown" stop.
        if "bounds" in element and element["bounds"] is None:
            raise ValueError("The target element has no on-screen bounds; choose another element.")
        if kind == "input_text" and element.get("editable") is not True:
            raise ValueError("input_text needs an editable element.")
    for axis, limit in [("x", observation.width), ("y", observation.height)]:
        if axis in action and (type(action[axis]) is not int or not 0 <= action[axis] < limit):
            raise ValueError("Coordinate is outside the screen.")
    if "text" in action and (not isinstance(action["text"], str) or not 1 <= len(action["text"]) <= 4000):
        raise ValueError("text must be a string of 1 to 4000 characters.")
    if kind == "open_app" and (
        not isinstance(action["app_name"], str)
        or action["app_name"].casefold() not in {name.casefold() for name in APP_NAMES}
    ):
        raise ValueError("app_name is not one of the project's apps.")
    if kind == "scroll" and (
        not isinstance(action["direction"], str) or action["direction"] not in {"up", "down", "left", "right"}
    ):
        raise ValueError("direction must be up, down, left or right.")
    if kind == "status" and (
        not isinstance(action["goal_status"], str) or action["goal_status"] not in {"complete", "infeasible"}
    ):
        raise ValueError("goal_status must be complete or infeasible.")
    return action


class GuiAgent:
    """step(goal): observe -> decide -> validate -> execute -> report done.

    The benchmark verifier belongs to the evaluator and is never shown to the model. With
    `completion_gate` (evidence_state runs), a `complete` claim must first pass completion_gate_problems;
    a refused claim becomes that step's result and the episode goes on, at most
    `max_completion_refusals` times, after which the next claim stands and is marked "overridden".
    """

    def __init__(
        self,
        env,
        policy,
        output_dir,
        *,
        max_steps=50,
        max_model_requests=None,
        max_ui_actions=None,
        max_episode_seconds=None,
        max_errors=3,
        max_no_progress=3,
        completion_gate=False,
        max_completion_refusals=2,
    ):
        limits = (max_steps, max_errors, max_no_progress, max_completion_refusals)
        optional_limits = (max_model_requests, max_ui_actions)
        if type(completion_gate) is not bool:
            raise ValueError("completion_gate must be a boolean.")
        if any(type(value) is not int or value < 1 for value in limits) or any(
            value is not None and (type(value) is not int or value < 1) for value in optional_limits
        ):
            raise ValueError("Episode count limits must be positive integers.")
        if max_episode_seconds is not None and (
            isinstance(max_episode_seconds, bool)
            or not isinstance(max_episode_seconds, (int, float))
            or not math.isfinite(max_episode_seconds)
            or max_episode_seconds <= 0
        ):
            raise ValueError("Episode time limit must be finite and positive.")
        self.env, self.policy = env, policy
        self.output_dir = Path(output_dir)
        self.output_dir.mkdir(parents=True, exist_ok=True)
        self.max_steps = max_steps
        self.max_model_requests, self.max_ui_actions = max_model_requests, max_ui_actions
        self.max_episode_seconds = max_episode_seconds
        self.max_errors, self.max_no_progress = max_errors, max_no_progress
        self.episode_started = None
        self.trace, self.previous_signatures = [], []
        self.model_calls, self.ui_actions, self.errors = 0, 0, 0
        self.completion_gate, self.max_completion_refusals = completion_gate, max_completion_refusals
        self.completion_refusals = 0

    def step(self, goal):
        """One step: observe, decide, validate, execute. Returns a StepResult; `done` ends the episode.

        `done` is True when a budget is spent, the model declares `status`, the same state and action
        repeat, an action's outcome is unknown, or the error budget runs out. Any other failure is
        recorded as an error and the episode goes on. A budget already spent at the start returns at once
        and records nothing.

        Writes to output_dir: the screenshot (screen_NNN.<format>), step_in_progress.json (rewritten as
        the step advances) and one appended line in trace.jsonl.
        """
        if self.episode_started is None:
            self.episode_started = time.monotonic()
        step = len(self.trace) + 1
        for exhausted, reason in (
            (step > self.max_steps, "step_budget"),
            (
                self.max_model_requests is not None and self.model_calls >= self.max_model_requests,
                "model_request_budget",
            ),
            (self.max_ui_actions is not None and self.ui_actions >= self.max_ui_actions, "ui_action_budget"),
            (
                self.max_episode_seconds is not None
                and time.monotonic() - self.episode_started >= self.max_episode_seconds,
                "episode_time_budget",
            ),
        ):
            if exhausted:
                return StepResult(True, {"stop_reason": reason, "claimed_complete": False})
        record = {"step": step, "goal": goal, "status": "observing"}
        self.trace.append(record)
        started = time.perf_counter()
        try:
            observation = self.env.observe()
            record["observation"] = observation.as_dict()
            record["observation_id"] = observation_id(observation)
            record["observation_text"] = observation_text(observation)
            if observation.image_bytes:
                image_path = self.output_dir / f"screen_{step:03d}.{observation.image_format}"
                image_path.write_bytes(observation.image_bytes)
                record["screenshot"] = image_path.name
            # The history becomes the transcript the policy replays: every earlier step as text (no old
            # screenshots) with the model's own answer. Only past the size budget are the oldest steps
            # dropped, and the harness status, rebuilt from the whole trace, keeps what they held.
            context = transcript_history(self.trace[:-1])
            record["transcript_first_step"] = context[0]["step"] if context else None
            status = {"current_step": step, **harness_status(self.trace[:-1])}
            record["harness_status"] = status
            # step_in_progress.json is rewritten at each stage ("deciding", "action_validated") and when the
            # step ends. trace.jsonl only gets finished steps, so after a crash or a watchdog kill the last
            # file shows the in-flight state: "deciding" means the model request was pending,
            # "action_validated" that the action may already have reached the device.
            record["status"] = "deciding"
            atomic_json(self.output_dir / "step_in_progress.json", record)
            try:
                action, metadata = self.policy.decide(goal, observation, context, status)
            except (ValueError, OSError, RuntimeError, KeyError, TypeError) as exc:
                # A failed request still used budget and may carry evidence (raw output, usage): keep both,
                # then re-raise for the handler below to record the error.
                metadata = getattr(exc, "metadata", None)
                if isinstance(metadata, dict):
                    record["model"] = metadata
                self._count_model_requests(metadata)
                raise
            self._count_model_requests(metadata)
            record.update(action=action, model=metadata)
            # The count comes from the policy's metadata. The built-in providers send exactly one request
            # per decision; this guard stops a policy that reports more from exceeding the budget.
            if self.max_model_requests is not None and self.model_calls > self.max_model_requests:
                record.update(status="stopped", result={"stop_reason": "model_request_budget"})
                return StepResult(True, {"stop_reason": "model_request_budget", "claimed_complete": False})
            validate_action(action, observation)
            record["status"] = "action_validated"
            atomic_json(self.output_dir / "step_in_progress.json", record)
            # No-progress check. State and action are hashed before the action runs, so a repeat that the
            # environment then refuses (a stale target, say) still counts, and the max_no_progress-th
            # identical pair stops the episode before that action is sent. The screenshot is not part of the
            # state (tracked as issue #29): a change that shows only in pixels looks like no change.
            # A status action never reaches the device, and a refused `complete` may be repeated on purpose,
            # so only UI actions count.
            if action["action_type"] != "status":
                signature = json.dumps({"state": observation.as_dict(), "action": action}, sort_keys=True)
                self.previous_signatures.append(hashlib.sha256(signature.encode()).hexdigest())
            if (
                action["action_type"] != "status"
                and len(self.previous_signatures) >= self.max_no_progress
                and len(set(self.previous_signatures[-self.max_no_progress :])) == 1
            ):
                record.update(status="stopped", result={"stop_reason": "no_progress"})
                return StepResult(True, {"stop_reason": "no_progress", "claimed_complete": False})
            kind = action["action_type"]
            # The model call can take long enough to use up the episode time: check again before acting.
            # (The UI-action budget needs no re-check: no action ran since the check at the top.)
            if (
                self.max_episode_seconds is not None
                and time.monotonic() - self.episode_started >= self.max_episode_seconds
            ):
                record.update(status="stopped", result={"stop_reason": "episode_time_budget"})
                return StepResult(True, {"stop_reason": "episode_time_budget", "claimed_complete": False})
            if kind == "status":
                gate = None
                if self.completion_gate and action["goal_status"] == "complete":
                    evidence = (record.get("model") or {}).get("evidence_state") or {}
                    problems = completion_gate_problems(
                        goal,
                        evidence.get("completion_checklist") or [],
                        self.trace,
                        harness_status(self.trace)["open_issues"],
                    )
                    if problems and self.completion_refusals < self.max_completion_refusals:
                        # Not an error: the claim is refused, the reasons reach the model as this step's
                        # result in the next history, and the episode goes on.
                        self.completion_refusals += 1
                        record.update(
                            status="completion_refused",
                            result={"completion_refused": True, "reasons": problems},
                        )
                        return StepResult(False, {"stop_reason": "continue"})
                    gate = "overridden" if problems else "passed"
                record.update(
                    status="finished", result={"agent_claim": action["goal_status"], "completion_gate": gate}
                )
                return StepResult(
                    True,
                    {
                        "stop_reason": "agent_done" if action["goal_status"] == "complete" else "infeasible",
                        "claimed_complete": action["goal_status"] == "complete",
                        "completion_gate": gate,
                    },
                )
            else:
                result = self._execute_ui(action)
                result = {**result, "before_observation_sha256": observation_fingerprint(observation)}
            record.update(status="executed", result=result)
            return StepResult(False, {"stop_reason": "continue"})
        except ActionOutcomeUnknown as exc:
            record.update(
                status="outcome_unknown",
                result={"error": str(exc), "error_type": type(exc).__name__, "action_outcome_unknown": True},
            )
            try:
                current = self.env.observe()
                record["post_unknown_observation"] = current.as_dict()
                record["post_unknown_observation_id"] = observation_id(current)
                if current.image_bytes:
                    image_path = self.output_dir / f"screen_{step:03d}_after_unknown.{current.image_format}"
                    image_path.write_bytes(current.image_bytes)
                    record["post_unknown_screenshot"] = image_path.name
            except Exception as observation_error:
                record["post_unknown_observation_error"] = type(observation_error).__name__
            return StepResult(True, {"stop_reason": "action_outcome_unknown", "claimed_complete": False})
        except (ValueError, OSError, RuntimeError, KeyError, TypeError) as exc:
            # A rejected or failed decision or action (a malformed answer, a stale target, a provider or
            # I/O error) becomes a recorded error that costs one slot of the error budget, not a crash:
            # an exception leaving step() would skip the verifier. ActionOutcomeUnknown is a RuntimeError,
            # so its handler above has to stay first.
            self.errors += 1
            record.update(status="error", result={"error": str(exc), "error_type": type(exc).__name__})
            return StepResult(
                self.errors >= self.max_errors,
                {
                    "stop_reason": "error_budget" if self.errors >= self.max_errors else "continue",
                    "claimed_complete": False,
                },
            )
        finally:
            # Every way out of the step, an escaping exception included, appends this step's trace line.
            # It is flushed and fsynced so that a crash in the next step cannot lose it.
            record["wall_seconds"] = time.perf_counter() - started
            with (self.output_dir / "trace.jsonl").open("a", encoding="utf-8") as handle:
                handle.write(json.dumps(record, ensure_ascii=False) + "\n")
                handle.flush()
                os.fsync(handle.fileno())
            atomic_json(self.output_dir / "step_in_progress.json", record)

    def _count_model_requests(self, metadata):
        """Add this decision's physical request count to model_calls (real-model policies only).

        A missing or invalid count reserves one request, so a failed decision still uses budget.
        """
        if not getattr(self.policy, "real_model", False):
            return
        count = metadata.get("request_count") if isinstance(metadata, dict) else None
        # Legacy policies have no physical request count; reserve one attempt.
        self.model_calls += count if type(count) is int and count >= 0 else 1

    def _execute_ui(self, action):
        """Run one action on the device; it counts toward max_ui_actions once it was, or may have been, sent.

        An action the environment refuses before sending (a stale target, say) raises without counting.
        """
        try:
            result = self.env.execute(action)
        except ActionOutcomeUnknown:
            self.ui_actions += 1  # Submitted or possibly submitted; reserve the physical budget.
            raise
        self.ui_actions += 1
        return result


def evaluate_episode(agent, goal):
    """Run `agent` on `goal` until it stops, ask the official verifier once, and return the result row.

    Three facts stay apart: `agent_claimed_complete` (what the agent said), `verifier_score` (what the
    benchmark measured) and `success`, true only when the claim and a perfect score agree.
    A verifier that raises, or returns anything but a finite number in [0, 1], leaves `verifier_score`,
    `verifier_success` and `success` at None and names the cause in `verification_error`. None is
    deliberate: False would count a run nobody could check as a failure. The report lists such a run as
    UNVERIFIED, apart from PASS, PARTIAL and FAIL.
    """
    started = time.perf_counter()
    response = StepResult(False)
    for _ in range(agent.max_steps):
        response = agent.step(goal)
        if response.done:
            break
    stop = response.data.get("stop_reason") if response.done else "step_budget"
    # The verifier is independent of the policy and is queried exactly once, at the end.
    score, verification_error = None, None
    try:
        raw_score = agent.env.verify()
        if (
            isinstance(raw_score, (int, float))
            and not isinstance(raw_score, bool)
            and math.isfinite(raw_score)
            and 0 <= raw_score <= 1
        ):
            score = float(raw_score)
        else:
            verification_error = "non_finite_or_non_numeric_score"
    except Exception as exc:
        verification_error = type(exc).__name__
    claimed = response.data.get("claimed_complete", False)
    verified = None if score is None else score == 1.0
    return {
        "agent_claimed_complete": claimed,
        "verifier_score": score,
        "verifier_success": verified,
        "success": None if verified is None else claimed and verified,
        "verification_error": verification_error,
        "stop_reason": stop,
        "steps": len(agent.trace),
        "ui_actions": agent.ui_actions,
        # One number under two names, on purpose: the plan rows, the frozen manifests and results.csv call
        # it real_model_calls, while report.py reads model_requests. Both stay so neither side must change.
        "real_model_calls": agent.model_calls,
        "model_requests": agent.model_calls,
        "errors": agent.errors,
        # The gate's verdict on the final claim (None without a gate or a final `complete`) and how many
        # claims it refused before; both describe the agent, never the verifier's score.
        "completion_gate": response.data.get("completion_gate") if response.done else None,
        "completion_refusals": agent.completion_refusals,
        "wall_seconds": time.perf_counter() - started,
    }
