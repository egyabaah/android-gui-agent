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
    sent to the model. `element_ids` (one Android view ID or None per element) and `foreground_package`
    (the app in front) are not part of as_dict() either: the trace keeps them for the completion gate,
    and the model never sees the full IDs (it sees only the short name of an element with no text and no
    description, as that element's `resource_id`). `visual_key` (android_env.
    visual_key: the screenshot below the status bar as coarse grey cells) lets the no-progress guard and the
    loop alerts see a change that shows only in pixels, such as a panned map (issue #29; same_view).
    """

    elements: list[dict]
    width: int = 1080
    height: int = 2400
    screen: str = ""
    image_bytes: bytes | None = None
    image_format: str = "png"
    element_ids: list | None = None
    foreground_package: str | None = None
    visual_key: str | None = None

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


# What an element shows. Not its hint: a hint is placeholder text that stays the same whatever the field
# holds (Markor's extension field has hint ".md" also when it holds "md").
ELEMENT_TEXT_FIELDS = ("text", "description")
# A value made only of a leading +, digits and phone punctuation (spaces, dashes, brackets), with at least
# PHONE_MIN_DIGITS digits. Apps display such numbers formatted: Contacts shows "+18570839347" as
# "+1 857-083-9347".
PHONE_LIKE = re.compile(r"\+?[\d\s()\-]*\d[\d\s()\-]*")
PHONE_MIN_DIGITS = 7
# One run of a number on screen: digits joined only by phone punctuation. A dot, comma, colon or word ends
# the run, so "$345.67" holds the runs "345" and "67", never "34567".
NUMBER_RUN = re.compile(r"\+?\d[\d\s()\-]*\d|\d")


# Values with a shape that can be found in a goal without knowing the task: a file name (name, dot, an
# extension that starts with a letter, so "3.50", "e.g." and "Thursday.." are not file names) and a phone number
# written with a leading +. The checklist must cover each one (completion_gate_problems).
GOAL_FILE_NAME = re.compile(r"(?<![\w.-])[\w-]{2,}\.[A-Za-z][A-Za-z0-9]{0,4}(?![\w-])")
GOAL_PHONE = re.compile(r"\+\d[\d\s()\-]{5,}\d")


def goal_values(goal):
    """File names and +phone numbers named in `goal`, in order, without duplicates.

    Only these two shapes: arbitrary values such as a note's text cannot be cut out of a goal reliably.
    The extension must start with a letter and the name must have 2+ characters, so "3.50", "e.g." and
    "Thursday.." are skipped, while a name that ends a sentence ("named x1.md.") is still found.
    Known limits: one-letter names ("a.md") and phone numbers without + are missed; bare domains
    ("example.com") count as file names; "x.tar.gz" yields "x.tar".
    """
    found = [m.group() for m in GOAL_FILE_NAME.finditer(goal)] + [
        m.group() for m in GOAL_PHONE.finditer(goal)
    ]
    found.sort(key=goal.index)
    return list(dict.fromkeys(found))


def goal_final_app(goal):
    """The project app the goal names last (by its full name, any case), or None if it names none.

    For "Create a note in Markor … via SMS using Simple SMS Messenger" that is Simple SMS Messenger: the
    task ends there, and AndroidWorld's SMS check requires that app in front. A goal that names no app
    ("Create a new contact for …") gets no constraint.
    """
    found = [
        (m.start(), name) for name in APP_NAMES for m in re.finditer(rf"\b{re.escape(name)}\b", goal, re.I)
    ]
    return max(found)[1] if found else None


def _digits(text):
    """Only the digits of `text`: "+1 857-083-9347" -> "18570839347"."""
    return "".join(ch for ch in text if ch.isdigit())


def _whole(value):
    """A pattern that finds `value` only as a whole token, never as part of a longer name or word.

    A value that starts with a letter, digit or underscore may not be preceded by one, nor by a dot or a
    hyphen ("my_meeting.txt" and "old-meeting.txt" do not show "meeting.txt"); one that starts with a dot
    (an extension) may not follow a letter, digit or underscore ("other.txt" does not show ".txt"). A
    value that ends with a letter, digit or underscore may not be followed by one, by a hyphen, or by a
    dot and another one ("Thiagos" does not show "Thiago", "meeting.txt.bak" not "meeting.txt",
    "meeting.md" not "meeting"). So the halves of a file name split for Markor count only where each
    stands alone, the name in the editor title and the extension in its field, and never come from two
    different files' names. A dot that ends a sentence may follow. Spaces and other punctuation around
    the value are labels, and are allowed.
    """
    left = r"(?<![\w.\-])" if re.match(r"\w", value) else r"(?<!\w)" if value.startswith(".") else ""
    right = r"(?![\w\-])(?!\.\w)" if re.search(r"\w$", value) else ""
    return re.compile(left + re.escape(value) + right)


def element_shows(element, value):
    """Whether one of the element's visible strings (text, description; never the hint) shows `value`.

    Each field is checked on its own, so a value cannot match across the boundary of two fields. A
    phone-like value (PHONE_LIKE, at least PHONE_MIN_DIGITS digits) must equal the digits of one whole
    number run on screen (NUMBER_RUN), whatever the display formatting: "+1 857-083-9347" shows
    "+18570839347", "+1 857-083-93470" does not. Any other value must appear verbatim as a whole token
    (_whole), so "File meeting.txt.bak" does not show "meeting.txt". A dot, a letter or an underscore is
    never dropped, so "b98q_clever_catmd" still does not show "b98q_clever_cat.md", and "$345.67" does
    not show "34567".
    """
    digits = _digits(value)
    phone = PHONE_LIKE.fullmatch(value) is not None and len(digits) >= PHONE_MIN_DIGITS
    pattern = None if phone else _whole(value)
    for key in ELEMENT_TEXT_FIELDS:
        shown = str(element.get(key) or "")
        if phone:
            # No substring shortcut first: "+185708393470" contains "+18570839347" but is another number.
            if any(_digits(run) == digits for run in NUMBER_RUN.findall(shown)):
                return True
        elif pattern.search(shown):
            return True
    return False


# The transcript the policy replays is bounded by its size, not by a step count. About 200,000 characters
# of JSON is roughly 60k tokens, which aims to keep a request under 80k tokens with the system prompt, the
# current observation and the screenshot; Claude Haiku 5.5's price rises above 100k-token prompts. It is a
# soft character budget, not a token guard: the newest steps are kept whatever their size (issue #41).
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


# Loop alerts look at the last LOOP_WINDOW steps that chose an action. The no-progress guard stops only
# the same action on the same screen 3 times in a row; these catch cycles such as Markor, Pro Expense,
# Markor, Pro Expense (seen live: 40 switches without logging anything, 8 Oct 2026).
LOOP_WINDOW = 10
LOOP_APP_SWITCHES = 6
LOOP_SCREEN_REPEATS = 3


# Two screenshots show the same view when at most this many of their visual_key cells differ, each by
# one level: a blinking cursor near a level boundary moves one cell, sometimes two, across it (about 1
# screen in 8). More would hide a small map pan over plain ground, which changes only a few cells.
VISUAL_CELL_TOLERANCE = 2


def same_view(first, second):
    """Whether two visual keys (android_env.visual_key) show the same view; True when either is missing.

    Without a key the guard and the alerts compare the elements alone, as before issue #29.
    """
    if first is None or second is None:
        return True
    if len(first) != len(second):
        return False
    try:
        differences = [abs(int(a, 16) - int(b, 16)) for a, b in zip(first, second, strict=True) if a != b]
    except ValueError:  # not a visual_key: count it as a change, never stop an episode on it
        return False
    return len(differences) <= VISUAL_CELL_TOLERANCE and all(d <= 1 for d in differences)


def _screen_key(record):
    """A record's screen for loop detection: its elements without the status bar, whose clock ticks.

    loop_alerts compares the screenshots too (same_view), so a map panned to a new place is a new screen
    although its elements did not change.
    """
    elements = (record.get("observation") or {}).get("elements") or []
    ids = record.get("element_ids") or [None] * len(elements)
    kept = [
        element
        for element, view in zip(elements, ids, strict=False)
        if not str(view or "").startswith("com.android.systemui:")
    ]
    return json.dumps(kept, sort_keys=True, ensure_ascii=False)


def loop_alerts(trace, current=None):
    """Plain-language alerts for loops in the recent steps; an empty list when there are none.

    `trace` holds the earlier steps; `current` is the step being decided, whose screen is compared with
    the recent ones (the same screen 3 times in the window, the current one included, raises the alert).
    """
    recent = [record for record in trace if record.get("action")][-LOOP_WINDOW:]
    alerts = []
    opened = [
        str(r["action"].get("app_name")).casefold()
        for r in recent
        if r["action"].get("action_type") == "open_app"
    ]
    if len(opened) >= LOOP_APP_SWITCHES and len(set(opened)) <= 2:
        names = {name.casefold(): name for name in APP_NAMES}
        apps = " and ".join(sorted(names.get(app, app) for app in set(opened)))
        alerts.append(
            f"In the last {len(recent)} steps you opened {apps} {len(opened)} times. Switching back and forth "
            "is not making progress: use what your progress notes already hold and act on it."
        )
    if current is not None and current.get("observation"):
        screen = _screen_key(current)
        view = current.get("visual_key")
        steps = [
            r["step"] for r in recent if _screen_key(r) == screen and same_view(r.get("visual_key"), view)
        ]
        if len(steps) + 1 >= LOOP_SCREEN_REPEATS:
            alerts.append(
                f"This screen is the same as at steps {', '.join(map(str, steps))}: you are going in a circle. "
                "Change your approach."
            )
    return alerts


def harness_status(trace, current=None):
    """The status the harness keeps across the whole episode, rebuilt from the trace (not from the model).

    `progress`: every non-empty `progress_note` the model wrote, with its step. Unlike the transcript,
    which drops its oldest steps past a size budget, this list is never cut. (Up to v1.3.1 the history
    held only the last 12 steps, and v1.0.0 composite seed 203 re-sent an SMS it had sent 16 steps
    earlier.) `open_issues` (evidence_state only): one entry per `not_met` verdict, naming the
    expectation that failed, until a later register lists it under `resolved_issues`. A verdict on a
    refused `complete` opens nothing (the refusal reasons already reach the model as that step's result),
    and neither does a step whose action failed before it ran: its expectation was never tested. Steps
    without an accepted answer have no note and no register, so they add nothing. `closed_issue_steps`:
    the issues already resolved, so a register that lists one again is not refused for it; the policy
    reads it, but it is not part of what the model is shown.
    """
    progress, issues, closed, previous = [], {}, set(), None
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
            if issues.pop(resolved.get("issue_step"), None) is not None:
                closed.add(resolved["issue_step"])
        previous = (
            evidence.get("expected_postcondition"),
            (record.get("action") or {}).get("action_type"),
            record.get("status") != "error",
        )
    return {
        "progress": progress,
        "open_issues": list(issues.values()),
        "closed_issue_steps": sorted(closed - set(issues)),
        "alerts": loop_alerts(trace, current),
    }


def _unique_field(record, field_id):
    """The element with view ID `field_id` on this record's screen, if exactly one element has it."""
    ids = record.get("element_ids") or []
    if not field_id or ids.count(field_id) != 1:
        return None
    elements = (record.get("observation") or {}).get("elements") or []
    position = ids.index(field_id)
    return elements[position] if position < len(elements) else None


def _later_change(trace, step, index, value):
    """Why the cited element's value is stale, or None.

    Followed: an editable field whose view ID (the trace's element_ids) is unique on the cited screen.
    If the last later screen with that field, again unique there, no longer shows `value`, the citation
    is stale, as an extension field that held ".md" before the agent typed "md" over it. List rows (one
    ID shared by many elements, such as SMS bubbles) and read-only text are not followed.
    """
    cited = next((record for record in trace if record.get("step") == step), None)
    ids = (cited or {}).get("element_ids") or []
    if index >= len(ids) or not (cited["observation"]["elements"][index].get("editable")):
        return None
    if _unique_field(cited, ids[index]) is None:
        return None
    later = None
    for record in trace:
        if (record.get("step") or 0) > step:
            field = _unique_field(record, ids[index])
            if field is not None:
                later = (record["step"], field)
    if later is None or element_shows(later[1], value):
        return None
    shown = " | ".join(str(later[1].get(key) or "") for key in ELEMENT_TEXT_FIELDS)
    return f"but the same field shows {shown[:80]!r} at later step {later[0]}; cite the current value."


def completion_gate_problems(goal, checklist, trace, open_issues):
    """Why a `complete` claim cannot be accepted yet; an empty list means the claim passes the gate.

    Checked in code, never by the model: no issue may be open, the checklist may not be empty, and each
    item must cite an element of an observation in this episode's trace (by step and index). An item
    with a `required_value` must quote that value verbatim from the goal, or have been read in another app
    before the agent typed anything and not already shown in the cited step's app then (_read_elsewhere: a
    task that copies records from a note into a form; a mistyped value such as "b98q_clever_catmd" appears
    only after typing, a row the form app already listed cannot vouch for itself), and the cited element
    must show it (element_shows: verbatim, or for a phone number its digits in one number run), so
    "b98q_clever_catmd" on screen cannot stand in for "b98q_clever_cat.md". The goal is
    the text the agent is given anyway; task parameters and verifier state are never read.
    Every file name and +phone number in the goal (goal_values) must also be part of some item's
    required_value, so the model cannot leave out the value most likely to be wrong, such as a file
    name without its extension (seen live on 8 Oct 2026). A file name may instead be two items, its
    name and its extension with the dot, since Markor shows them in separate elements. Evidence must be
    current: a cited editable field (by view ID) that a later screen shows with other content is
    refused (_later_change).
    The app the goal names last (goal_final_app) must also be in front, when the trace records it.
    Known limits: other requirements are chosen by the model, so one it leaves out is not checked, and
    an item with `required_value: null` (a fact without a value, e.g. "SMS sent") is checked only for a
    valid citation. A goal that names a file only to read it would still demand it in the checklist.
    A value shown is not a value saved: text typed into an editor and never saved passes. A later,
    unrelated screen with the same field view ID (a second dialog) can make an earlier citation stale.
    The gate makes a false claim harder and visible in the trace; it is not a verifier.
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
        if value not in goal and not _read_elsewhere(trace, value, step):
            problems.append(
                f"{item['requirement']}: required_value {value!r} is not in the goal, and was not read in "
                "another app before you started typing (or that app already showed it)."
            )
        elif not element_shows(elements[index], value):
            shown = " | ".join(str(elements[index].get(key) or "") for key in ELEMENT_TEXT_FIELDS)
            problems.append(
                f"{item['requirement']}: step {step} element {index} shows {shown[:120]!r}, which does not "
                f"contain {value!r}."
            )
        else:
            stale = _later_change(trace, step, index, value)
            if stale:
                problems.append(
                    f"{item['requirement']}: step {step} element {index} showed {value!r}, {stale}"
                )
    listed = [item.get("required_value") or "" for item in checklist]
    # A file name may be two items, its name and its extension with the dot: Markor never shows name.ext
    # in one element. Each item is checked against its own element above, so they may cite different steps.
    for value in goal_values(goal):
        stem, dot, extension = value.rpartition(".")
        split = bool(dot) and {stem, dot + extension} <= set(listed)
        if not split and not any(value in required for required in listed):
            problems.append(
                f"The goal names {value!r}, but no completion_checklist item has it in its required_value. "
                "Add an item with it and the element that shows it; a file name may also be two items, its "
                "name and its extension with the dot."
            )
    # Finish where the task ends. Series-3 composite 201 (Mac, 8 Oct 2026) sent the SMS, went back to Markor
    # for evidence and claimed done there; AndroidWorld's SMS check needs Simple SMS Messenger in front.
    final_app = goal_final_app(goal)
    in_front = (trace[-1] if trace else {}).get("foreground_package")
    if final_app and in_front and in_front != APP_PACKAGES[final_app]:
        shown = next((name for name, package in APP_PACKAGES.items() if package == in_front), in_front)
        problems.append(
            f"The task ends in {final_app}, but {shown} is in front. Return to {final_app} and claim "
            "complete there; cite screens already seen instead of navigating back for evidence."
        )
    return problems


def _typing_may_have_run(record):
    """Use the trace's result, not just the proposed action, to establish a typing cutoff.

    GuiAgent records a pre-submission refusal as error, a possible submission as outcome_unknown,
    and the adapter confirms submission in result.submitted_to_environment. Legacy executed records
    (including those without status/result) still count. An explicit uncertain result counts too;
    this is provenance accounting, never permission to replay an action.
    """
    if (record.get("action") or {}).get("action_type") != "input_text":
        return False
    result = record.get("result") or {}
    if record.get("status") == "outcome_unknown" or result.get("action_outcome_unknown"):
        return True
    if "submitted_to_environment" in result:
        return result["submitted_to_environment"] is not False
    return record.get("status") not in {"error", "stopped"}


def _read_elsewhere(trace, value, cited_step):
    """Whether `value` was read in another app than the cited step's, before the agent typed anything.

    Only screens up to the first submitted or possibly submitted input_text count (a step's observation
    is taken before its action runs); confirmed pre-submission refusals are excluded,
    so a value the agent produced (a file name typed in two parts, saved as "b98q_clever_catmd") cannot
    vouch for itself; with no typing at all nothing counts. The value must also not be shown in the cited
    step's app before typing: ExpenseAddMultipleFromMarkor loads its 100 noise rows into Pro Expense as well
    as into the Markor note, so only a row read in Markor and new in Pro Expense passes. Screens of an
    unknown app (foreground lookup failed) count for neither. element_shows matches whole tokens, so
    "155.29" is read from "Pest Control|$155.29|Housing". Known limits: a value the form app offers
    before typing (a category chip such as "Housing") is refused, so null is the way to list it, as is a
    target name that a longer noise name on screen contains ("Charity" in "Charity Donations"); typing
    first in a search field before reading the source makes every non-goal value fail. A noise row that
    the form app shows only after typing started (scrolled into view later), or that was on a screen
    whose app lookup failed, can still vouch for itself; the gate cannot check which rows were selected.
    """
    typed = [r.get("step") for r in trace if _typing_may_have_run(r)]
    cited_app = next((r.get("foreground_package") for r in trace if r.get("step") == cited_step), None)
    if not typed or cited_app is None:
        return False
    read = False
    for record in trace:
        if record.get("step") > min(typed):
            break
        elements = (record.get("observation") or {}).get("elements") or []
        app = record.get("foreground_package")
        if app is None or not any(element_shows(element, value) for element in elements):
            continue
        if app == cited_app:
            return False
        read = True
    return read


INFEASIBLE_REFUSAL = (
    "infeasible is not accepted yet: the task may still be possible. In your progress note, list what you "
    "tried and what is still untried (other screens and menus, search options, scrolling, the other apps the "
    "goal names). If nothing is left, answer infeasible again."
)


def unsourced_typing_alerts(goal, trace):
    """An alert when the last step typed a value found in neither the goal, nor a screen, nor a progress note.

    The screens that count are those up to the step that first typed this text (each observation is taken
    before its action runs), and the progress notes of the steps before it, so a value cannot vouch for
    itself once typed, nor through a note that only announces it. Matching ignores case and
    accepts a part of a longer text ("Nendeln" in the goal's "Nendeln, Liechtenstein"). Seen live on
    13 Oct 2026: evidence_state typed coordinates "from memory", 2.8 km from the town the goal named. An
    alert, not a refusal: a search word the agent tries is legitimate typing.
    """
    if not trace:
        return []
    last, action = trace[-1], trace[-1].get("action") or {}
    text = str(action.get("text") or "").strip()
    if not _typing_may_have_run(last) or last.get("status") != "executed" or not text:
        return []
    folded = text.casefold()
    first = min(
        r["step"]
        for r in trace
        if _typing_may_have_run(r)
        and str((r.get("action") or {}).get("text") or "").strip().casefold() == folded
    )
    sources = [goal]
    for record in trace:
        note = (record.get("model") or {}).get("progress_note")
        if isinstance(note, str) and record.get("step") < first:
            sources.append(note)
        if record.get("step") <= first:
            for element in (record.get("observation") or {}).get("elements") or []:
                sources.extend(str(element.get(key) or "") for key in ELEMENT_TEXT_FIELDS)
    if any(folded in source.casefold() for source in sources):
        return []
    return [
        f"At step {last['step']} you typed {text!r}, which is in neither the goal, nor a screen you saw before, "
        "nor an earlier progress note. Take values from the goal or a screen, never from memory."
    ]


class ActionOutcomeUnknown(RuntimeError):
    """The UI transport may have submitted an action; never replay it blindly."""


class ActionRefused(ValueError):
    """The harness refused the model's answer or action before anything reached the device.

    A malformed or invalid answer, an action the observation does not allow (a disabled target, an index
    that names no element) or a target that went stale before the tap. Nothing changed on the device and
    the reason reaches the model as the step's result, so it costs a slot of the larger refusal budget,
    not of the error budget. In the OsmAndTrack runs such refusals ended every Evidence State failure with
    the OsmAnd skill and most of the local small-model failures (docs/osmand-exploration.md).
    """


# The only apps the agent may open. The validator and the response schema in policy.py read this tuple;
# the prompt (policy.SYSTEM) writes the names out, and a test keeps it naming exactly these apps.
APP_NAMES = ("Contacts", "Markor", "Simple SMS Messenger", "Pro Expense", "OsmAnd")
# Their Android packages, for the completion gate's check of the app in front.
APP_PACKAGES = {
    "Contacts": "com.google.android.contacts",
    "Markor": "net.gsantner.markor",
    "Simple SMS Messenger": "com.simplemobiletools.smsmessenger",
    # The exploration tasks only (tasks.EXPLORATION_TASK_SPECS).
    "Pro Expense": "com.arduia.expense",
    "OsmAnd": "net.osmand",
}

# The subset of AndroidWorld's JSONAction the agent may send: action_type -> (allowed, required fields).
# The sets are exactly the fields the model may send. Anything else (for example clear_text) is added
# by android_env or rejected by validate_action. `status` is the terminal action: step() ends the
# episode on it and never sends it to the device.
ACTION_CONTRACTS = {
    "click": ({"index", "x", "y"}, set()),
    "input_text": ({"index", "text"}, {"index", "text"}),
    "open_app": ({"app_name"}, {"app_name"}),
    # With index, AndroidWorld swipes inside that element's box (a list or a row of options).
    "scroll": ({"direction", "index"}, {"direction"}),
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
    if kind == "scroll" and action.get("index") == 0:
        # AndroidWorld reads index 0 as "no index" and would swipe the whole screen instead.
        raise ValueError("scroll cannot target index 0; leave index null to scroll the whole screen.")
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
    The first `max_infeasible_refusals` answers of `infeasible` are returned the same way, with
    INFEASIBLE_REFUSAL as the reason (runner passes 1: evidence_state gave up twice on a feasible
    OsmAndTrack, 13 Oct 2026); the step and action budgets still end an episode that only gives up.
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
        max_refusals=10,
        max_no_progress=3,
        completion_gate=False,
        max_completion_refusals=2,
        max_infeasible_refusals=0,
    ):
        limits = (max_steps, max_errors, max_refusals, max_no_progress, max_completion_refusals)
        optional_limits = (max_model_requests, max_ui_actions)
        if type(completion_gate) is not bool:
            raise ValueError("completion_gate must be a boolean.")
        if type(max_infeasible_refusals) is not int or max_infeasible_refusals < 0:
            raise ValueError("max_infeasible_refusals must be a non-negative integer.")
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
        self.max_refusals, self.refusals = max_refusals, 0
        self.episode_started = None
        self.trace, self.previous_signatures = [], []
        self.model_calls, self.ui_actions, self.errors = 0, 0, 0
        self.completion_gate, self.max_completion_refusals = completion_gate, max_completion_refusals
        self.completion_refusals = 0
        self.max_infeasible_refusals, self.infeasible_refusals = max_infeasible_refusals, 0

    def step(self, goal):
        """One step: observe, decide, validate, execute. Returns a StepResult; `done` ends the episode.

        `done` is True when a budget is spent, the model declares `status`, the same state and action
        repeat, an action's outcome is unknown, or the error or refusal budget runs out. An ActionRefused
        (nothing reached the device) is recorded as a refused error and costs a refusal slot; any other
        ValueError, OSError, RuntimeError, KeyError or TypeError is recorded as an error and costs an error
        slot; either way the episode goes on until its budget is spent. Any other exception leaves step()
        after its trace line is written. A budget already spent at the start
        returns at once and records nothing.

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
            if observation.element_ids is not None:
                record["element_ids"] = observation.element_ids
            if observation.foreground_package is not None:
                record["foreground_package"] = observation.foreground_package
            if observation.visual_key is not None:
                record["visual_key"] = observation.visual_key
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
            status = {"current_step": step, **harness_status(self.trace[:-1], current=record)}
            if self.completion_gate:  # evidence_state: a code check next to the model's own assessment
                status["alerts"] = status["alerts"] + unsourced_typing_alerts(goal, self.trace[:-1])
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
            try:
                validate_action(action, observation)
            except ValueError as exc:
                raise ActionRefused(str(exc)) from None
            record["status"] = "action_validated"
            atomic_json(self.output_dir / "step_in_progress.json", record)
            # No-progress check. State and action are hashed before the action runs, so a repeat that the
            # environment then refuses (a stale target, say) still counts, and the max_no_progress-th
            # identical pair stops the episode before that action is sent. The screenshots must also show
            # the same view (same_view on visual_key), so a change that shows only in pixels (a panned map)
            # is progress (issue #29), while the status bar and a blinking cursor are not.
            # A status action never reaches the device, and a refused `complete` may be repeated on purpose,
            # so only UI actions count.
            if action["action_type"] != "status":
                signature = json.dumps({"state": observation.as_dict(), "action": action}, sort_keys=True)
                digest = hashlib.sha256(signature.encode()).hexdigest()
                self.previous_signatures.append((digest, observation.visual_key))
            recent = self.previous_signatures[-self.max_no_progress :]
            if (
                action["action_type"] != "status"
                and len(recent) >= self.max_no_progress
                and len({digest for digest, _ in recent}) == 1
                and all(same_view(view, recent[-1][1]) for _, view in recent)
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
                if (
                    action["goal_status"] == "infeasible"
                    and self.infeasible_refusals < self.max_infeasible_refusals
                ):
                    # Not an error: like a refused `complete`, the reason reaches the model as this step's result.
                    self.infeasible_refusals += 1
                    record.update(
                        status="infeasible_refused",
                        result={"infeasible_refused": True, "reasons": [INFEASIBLE_REFUSAL]},
                    )
                    return StepResult(False, {"stop_reason": "continue"})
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
        except ActionRefused as exc:
            # Refused before anything reached the device (a malformed answer, a stale target): the reason
            # is this step's result, and the episode ends only when the refusal budget is spent.
            self.refusals += 1
            record.update(
                status="error", result={"error": str(exc), "error_type": type(exc).__name__, "refused": True}
            )
            spent = self.refusals >= self.max_refusals
            return StepResult(
                spent, {"stop_reason": "refusal_budget" if spent else "continue", "claimed_complete": False}
            )
        except (ValueError, OSError, RuntimeError, KeyError, TypeError) as exc:
            # A failed decision or action (a provider or I/O error, a refused credential) becomes a recorded
            # error that costs one slot of the error budget, not a crash: an exception leaving step() would
            # skip the verifier. ActionOutcomeUnknown is a RuntimeError and ActionRefused a ValueError, so
            # their handlers above have to stay first.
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
        # Answers and actions refused before anything reached the device (ActionRefused), counted apart.
        "refusals": agent.refusals,
        # The gate's verdict on the final claim (None without a gate or a final `complete`) and how many
        # claims it refused before; both describe the agent, never the verifier's score.
        "completion_gate": response.data.get("completion_gate") if response.done else None,
        "completion_refusals": agent.completion_refusals,
        "infeasible_refusals": agent.infeasible_refusals,
        "wall_seconds": time.perf_counter() - started,
    }
