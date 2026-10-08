"""AndroidWorld adapter: accessibility tree + screenshot in, validated JSONAction out.

runner.py wraps one AndroidWorldEnvironment per episode (adding phase deadlines) and hands it to GuiAgent;
it imports this module only inside the worker. Pillow and AndroidWorld are imported inside the methods,
so the module loads without them and the offline tests can fake both.
"""

import hashlib
import io

from .agent import ActionOutcomeUnknown, Observation


def serialize_elements(elements):
    """AndroidWorld's UI elements as plain dicts; `index` is the position in the list.

    AndroidWorld resolves a JSONAction index against the same order, so (while the screen is unchanged,
    which execute() checks) the index the model picks is the element it was shown. Missing text fields
    become "" and `bounds` is [x_min, y_min, x_max, y_max] in pixels, or None when the element has no box.
    """
    rows = []
    for i, e in enumerate(elements):
        bbox = e.bbox_pixels
        rows.append(
            {
                "index": i,
                "text": e.text or "",
                "description": e.content_description or "",
                "hint": e.hint_text or "",
                "class_name": e.class_name or "",
                "editable": bool(e.is_editable),
                "clickable": bool(e.is_clickable),
                "enabled": e.is_enabled,
                "focused": e.is_focused,
                "resource_id": e.resource_id,
                "bounds": [bbox.x_min, bbox.y_min, bbox.x_max, bbox.y_max] if bbox else None,
            }
        )
    return rows


class AndroidWorldEnvironment:
    """One episode's AndroidWorld env and task behind the observe / execute / verify calls the agent uses.

    It keeps a snapshot of the last observation (elements, screen size, pixel hash) so that execute() can
    refuse an action chosen on a screen that has since changed. Only verify() touches `task`; the policy
    never sees it.
    """

    def __init__(self, env, task):
        self.env, self.task = env, task
        self.last_elements = None
        self.last_dimensions = None
        self.last_pixels_sha256 = None

    @staticmethod
    def _pixels_sha256(pixels):
        return hashlib.sha256(pixels.tobytes()).hexdigest()

    def observe(self):
        """Read the screen into an Observation (PNG screenshot, elements) and remember it for execute()."""
        # Deferred imports: the offline suite needs neither Pillow nor AndroidWorld.
        from PIL import Image

        # wait_to_stabilize=True is slow (AndroidWorld polls until the UI tree stops changing, 6 s at most),
        # but it returns one state, so the screenshot and the element tree come from the same moment.
        state = self.env.get_state(wait_to_stabilize=True)
        elements = serialize_elements(state.ui_elements)
        self.last_elements = elements
        image = Image.fromarray(state.pixels).convert("RGB")
        self.last_dimensions = (image.width, image.height)
        self.last_pixels_sha256 = self._pixels_sha256(state.pixels)
        stream = io.BytesIO()
        image.save(stream, format="PNG")
        # View IDs for the completion gate's stale-evidence check, kept beside the elements so the model's
        # input does not change. AndroidWorld fills resource_name from the accessibility tree; resource_id
        # only when it parses XML.
        element_ids = [
            getattr(e, "resource_name", None) or getattr(e, "resource_id", None) for e in state.ui_elements
        ]
        return Observation(
            elements,
            image.width,
            image.height,
            "AndroidWorld live test emulator",
            stream.getvalue(),
            "png",
            element_ids=element_ids,
            foreground_package=self._foreground_package(),
        )

    def _foreground_package(self):
        """The package of the app in front, for the completion gate; None if adb cannot tell."""
        try:
            from android_world.env import adb_utils

            # 2 s, not adb_utils' default 10 s: the whole observation has a 10 s phase deadline, and
            # get_state above may already use 6 of it.
            activity, _ = adb_utils.get_current_activity(self.env.controller, timeout_sec=2)
            return adb_utils.extract_package_name(activity) if activity else None
        except Exception:  # A missing answer only skips the gate's app check; it must not fail the step.
            return None

    def execute(self, action):
        """Send one validated action to the emulator; the result only says that it was submitted.

        Raises ValueError before anything is sent when there is no current observation or the target is
        stale (a recorded, budgeted error for the agent). Raises ActionOutcomeUnknown when AndroidWorld
        failed while executing the action: it may or may not have reached the device, so never replay it.
        """
        from android_world.env.json_action import JSONAction

        if self.last_elements is None:
            raise ValueError("No current observation; observe before acting.")
        indexed = "index" in action
        by_coordinates = action.get("action_type") == "click" and "x" in action
        if indexed or by_coordinates:
            # Re-read the screen just before acting, so a target chosen on an old screen is refused
            # (a normal, budgeted error). This narrows the window but cannot close it: AndroidWorld
            # takes its own snapshot inside execute_action and resolves the index there.
            state = self.env.get_state(wait_to_stabilize=True)
            current = serialize_elements(state.ui_elements)
            dimensions = (int(state.pixels.shape[1]), int(state.pixels.shape[0]))
            if dimensions != self.last_dimensions:
                raise ValueError("Screen dimensions changed since observation; observe again.")
            index = action.get("index")
            if indexed and (index >= len(current) or current[index] != self.last_elements[index]):
                raise ValueError(
                    "The screen changed since this observation, so the action was not sent; "
                    "decide again from the new observation."
                )
            # A coordinate names no element, so the whole screen must be unchanged, pixels included.
            # A ticking clock or blinking cursor therefore also counts as a change; that rejection
            # costs one error slot, which is accepted because a tap on a moved target costs more.
            if by_coordinates and (
                current != self.last_elements or self._pixels_sha256(state.pixels) != self.last_pixels_sha256
            ):
                raise ValueError("Coordinate target is stale; observe again before clicking.")
        kwargs = dict(action)
        if kwargs["action_type"] == "input_text":
            # The prompt promises that input_text replaces the field's content, so clear it first.
            kwargs["clear_text"] = True
        prepared = JSONAction(**kwargs)
        # An action requires a new observation before the next one: the snapshot is cleared (before the
        # call, so also when the outcome is unknown) and execute() refuses to run until observe() ran again.
        self.last_elements = None
        # Typing is best effort. AndroidWorld's type_text types word by word, only logs a word that fails,
        # and types a newline in the text as Enter. None of that raises, so "submitted" never proves the
        # text arrived: the next observation shows it, and the verifier is the only truth.
        try:
            self.env.execute_action(prepared)
        except Exception as exc:
            raise ActionOutcomeUnknown(
                "Android action submission outcome is unknown; observe before any retry."
            ) from exc
        return {"submitted_to_environment": True, "goal_verified": False}

    def verify(self):
        """The official AndroidWorld score for this task: 1.0 on success, lower for partial credit.

        Called only by the evaluator, once, after the episode; the model never sees it.
        """
        return float(self.task.is_successful(self.env))
