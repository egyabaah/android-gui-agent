"""AndroidWorld adapter: accessibility tree + screenshot in, validated JSONAction out.

runner.py wraps one AndroidWorldEnvironment per episode (adding phase deadlines) and hands it to GuiAgent;
it imports this module only inside the worker. Pillow and AndroidWorld are imported inside the methods,
so the module loads without them and the offline tests can fake both.
"""

import hashlib
import io
import time
import unicodedata

from .agent import ActionOutcomeUnknown, ActionRefused, Observation, same_view

# visual_key: the screenshot below the status bar (whose clock ticks) shrunk to 9 x 19 cells of about
# 120 px, each cell's mean grey in 8 levels, one hex digit per cell. agent.same_view tolerates a few cells
# one level apart (a blinking cursor near a level boundary); a panned map or a new screen changes many.
STATUS_BAR_SHARE, VISUAL_GRID, VISUAL_LEVEL_SHIFT = 0.06, (9, 19), 5
# Coordinate taps check both a broad patch and the small target under the finger. Averaging a small
# moved target over 128 x 128 px can hide it, even while the old tap point has become background.
TAP_WINDOW, TAP_CENTER_WINDOW, TAP_WINDOW_TOLERANCE = 128, 16, 8


def tap_window_changed(before, after, x, y):
    """Whether the pixels around (x, y) differ between two screenshots (numpy arrays, height x width x 3)."""
    for size in (TAP_WINDOW, TAP_CENTER_WINDOW):
        half = size // 2
        top, left = max(0, y - half), max(0, x - half)
        old = before[top : y + half, left : x + half].astype("int16")
        new = after[top : y + half, left : x + half].astype("int16")
        if old.shape != new.shape or old.size == 0 or float(abs(old - new).mean()) > TAP_WINDOW_TOLERANCE:
            return True
    return False


# The status bar is drawn by Android's System UI: its clock ticks and its signal icon flips between
# "Phone three bars." and "Phone signal full." on its own, which refused a coordinate tap on 13 Oct 2026.
SYSTEM_UI = "com.android.systemui:"
# After AndroidWorld reports a stable tree, look again up to SETTLE_CHECKS times (settle_seconds apart)
# until the app's elements stop changing, keeping the newest read: a menu opened by the last tap appeared
# only after the observation twice on 13 Oct 2026, so the model decided on a screen that was already gone.
# A check only starts while SETTLE_BUDGET_SECONDS of the observation have not passed: AndroidWorld's own
# wait can take about 7 s, the foreground lookup 2 s more, and the observe phase has 10 s by default.
SETTLE_CHECKS, SETTLE_BUDGET_SECONDS, SETTLE_READ_SECONDS = 2, 6.0, 1.0


def element_ids(ui_elements):
    """One Android view ID (or None) per element: AndroidWorld fills resource_name from the tree."""
    return [getattr(e, "resource_name", None) or getattr(e, "resource_id", None) for e in ui_elements]


def app_elements(elements, ids, height):
    """The elements without the status bar's, which change on their own.

    A status-bar element is a System UI view, or, when it has no view ID (a notification icon), one whose box
    lies inside the top STATUS_BAR_SHARE of a screen `height` px tall.
    """
    ids = ids or [None] * len(elements)
    strip = height * STATUS_BAR_SHARE

    def status_bar(element, view):
        bounds = element.get("bounds")
        return str(view or "").startswith(SYSTEM_UI) or (bool(bounds) and bounds[3] <= strip)

    return [element for element, view in zip(elements, ids, strict=False) if not status_bar(element, view)]


def visual_key(image):
    """A coarse fingerprint of a PIL screenshot for the no-progress guard and the loop alerts (issue #29).

    One hex digit per cell, compared with agent.same_view. None when it cannot be computed; the guard and
    the alerts then compare the elements alone, as before.
    """
    from PIL import Image

    try:
        top = int(image.height * STATUS_BAR_SHARE)
        cells = image.convert("L").crop((0, top, image.width, image.height)).resize(VISUAL_GRID, Image.BOX)
        return "".join(format(value >> VISUAL_LEVEL_SHIFT, "x") for value in cells.getdata())
    except (AttributeError, TypeError, ValueError, OSError):
        return None


def unlabeled_name(element):
    """The short view-ID name ("new_conversation_confirm") of any element that shows no text and no
    description (an icon button, an empty field, a container), else None.

    An icon button such as Simple SMS Messenger's check mark or Pro Expense's add button has nothing
    else to name it, and a small model then makes up an index. The name comes from the app's own
    accessibility tree (AndroidWorld's resource_name, "package:id/name"); the package part and the IDs of
    labeled elements stay out of what the model sees, and the full IDs stay in the trace (element_ids).
    """
    if element.text or element.content_description:
        return None
    _, separator, name = (getattr(element, "resource_name", None) or "").partition(":id/")
    return name if separator and name else None


def serialize_elements(elements):
    """AndroidWorld's UI elements as plain dicts; `index` is the position in the list.

    AndroidWorld resolves a JSONAction index against the same order, so (while the screen is unchanged,
    which execute() checks) the index the model picks is the element it was shown. Missing text fields
    become "" and `bounds` is [x_min, y_min, x_max, y_max] in pixels, or None when the element has no box.
    `resource_id` is the short view-ID name of an element with no text and no description
    (unlabeled_name), else None.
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
                "resource_id": unlabeled_name(e),
                "bounds": [bbox.x_min, bbox.y_min, bbox.x_max, bbox.y_max] if bbox else None,
            }
        )
    return rows


def device_typed(text):
    """What the device types for `text`: AndroidWorld's type_text sends `adb shell input text`, which takes
    ASCII only, so it decomposes the text (NFKD) and drops every non-ASCII part: "Schönberg" arrives as
    "Schonberg", and a character with no ASCII base letter is dropped. Upstream escapes shell characters
    before this step, so the rare character that decomposes into one (a fullwidth semicolon or
    parenthesis, a no-break space) reaches the device shell unescaped and types something else."""
    return unicodedata.normalize("NFKD", text).encode("ascii", "ignore").decode("ascii")


class AndroidWorldEnvironment:
    """One episode's AndroidWorld env and task behind the observe / execute / verify calls the agent uses.

    It keeps a snapshot of the last observation (elements, screen size, pixel hash, visual_key) so that
    execute() can refuse an action chosen on a screen that has since changed. Only verify() touches `task`; the policy
    never sees it.
    """

    def __init__(self, env, task, *, settle_seconds=0.0):
        self.env, self.task, self.settle_seconds = env, task, settle_seconds
        self.last_elements = None
        self.last_element_ids = None
        self.last_dimensions = None
        self.last_pixels_sha256 = None
        self.last_visual_key = None
        self.last_pixels = None

    @staticmethod
    def _pixels_sha256(pixels):
        return hashlib.sha256(pixels.tobytes()).hexdigest()

    def observe(self):
        """Read the screen into an Observation (PNG screenshot, elements) and remember it for execute()."""
        # Deferred imports: the offline suite needs neither Pillow nor AndroidWorld.
        from PIL import Image

        # wait_to_stabilize=True is slow (AndroidWorld polls until the UI tree stops changing, 6 s at most),
        # but it returns one state, so the screenshot and the element tree come from the same moment.
        started = time.monotonic()
        state = self.env.get_state(wait_to_stabilize=True)
        for _ in range(SETTLE_CHECKS if self.settle_seconds > 0 else 0):
            if time.monotonic() - started + self.settle_seconds + SETTLE_READ_SECONDS > SETTLE_BUDGET_SECONDS:
                break
            time.sleep(self.settle_seconds)
            again = self.env.get_state(wait_to_stabilize=False)
            settled = self._app_view(again) == self._app_view(state)
            state = again  # the newest read: a dialog still fading in is further along in it
            if settled:
                break
        elements = serialize_elements(state.ui_elements)
        self.last_elements = elements
        self.last_element_ids = element_ids(state.ui_elements)
        image = Image.fromarray(state.pixels).convert("RGB")
        self.last_dimensions = (image.width, image.height)
        self.last_pixels_sha256 = self._pixels_sha256(state.pixels)
        self.last_visual_key = visual_key(image)
        # A copy, so the tap-window check never compares a reused buffer with itself; only kept when there is
        # a visual key, the only case in which execute() reads it.
        self.last_pixels = state.pixels.copy() if self.last_visual_key is not None else None
        stream = io.BytesIO()
        image.save(stream, format="PNG")
        # Full view IDs (element_ids) for the completion gate's stale-evidence check, kept beside the
        # elements, which carry only the short name of an unlabeled element.
        return Observation(
            elements,
            image.width,
            image.height,
            "AndroidWorld live test emulator",
            stream.getvalue(),
            "png",
            element_ids=self.last_element_ids,
            foreground_package=self._foreground_package(),
            visual_key=self.last_visual_key,
        )

    @staticmethod
    def _app_view(state):
        """A state's elements without the status bar, for comparing two reads of one screen."""
        height = int(state.pixels.shape[0])
        return app_elements(serialize_elements(state.ui_elements), element_ids(state.ui_elements), height)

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

        Raises ActionRefused (a ValueError) before anything is sent when there is no current observation or
        the target is stale (a recorded refusal for the agent). Raises ActionOutcomeUnknown when AndroidWorld
        failed while executing the action: it may or may not have reached the device, so never replay it.
        """
        from android_world.env.json_action import JSONAction

        if self.last_elements is None:
            raise ActionRefused("No current observation; observe before acting.")
        indexed = "index" in action
        by_coordinates = action.get("action_type") == "click" and "x" in action
        if indexed or by_coordinates:
            # Re-read the screen just before acting, so a target chosen on an old screen is refused
            # (ActionRefused, a slot of the refusal budget). This narrows the window but cannot close it: AndroidWorld
            # takes its own snapshot inside execute_action and resolves the index there.
            state = self.env.get_state(wait_to_stabilize=True)
            current = serialize_elements(state.ui_elements)
            dimensions = (int(state.pixels.shape[1]), int(state.pixels.shape[0]))
            if dimensions != self.last_dimensions:
                raise ActionRefused("Screen dimensions changed since observation; observe again.")
            index = action.get("index")
            if indexed and (index >= len(current) or current[index] != self.last_elements[index]):
                raise ActionRefused(
                    "The screen changed since this observation, so the action was not sent; "
                    "decide again from the new observation."
                )
            # A coordinate names no element, so the whole screen must be unchanged: the same elements and
            # the same picture. The picture is compared coarsely (same_view on visual_key: below the status
            # bar, a blinking cursor tolerated), and the window under the finger nearly exactly, so a map
            # still drifting under the tap is refused: OsmAnd's live map and fading dialogs never repeat a
            # pixel, and an exact match refused 4 of 8 coordinate taps there (13 Oct 2026), each an error.
            # Without a visual key (a fake image in the offline tests) the pixels must match exactly.
            if by_coordinates:
                from PIL import Image

                now = visual_key(Image.fromarray(state.pixels).convert("RGB"))
                if self.last_visual_key is not None and now is not None:
                    same_picture = same_view(self.last_visual_key, now) and not tap_window_changed(
                        self.last_pixels, state.pixels, int(action["x"]), int(action["y"])
                    )
                else:
                    same_picture = self._pixels_sha256(state.pixels) == self.last_pixels_sha256
                # The status bar's elements are left out: its clock and signal icon change on their own.
                height = self.last_dimensions[1]
                same_elements = app_elements(current, element_ids(state.ui_elements), height) == app_elements(
                    self.last_elements, self.last_element_ids, height
                )
                if not same_elements or not same_picture:
                    raise ActionRefused("Coordinate target is stale; observe again before clicking.")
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
        result = {"submitted_to_environment": True, "goal_verified": False}
        if kwargs["action_type"] == "input_text" and device_typed(kwargs["text"]) != kwargs["text"]:
            # Said by the harness, so the model need not guess why the field shows other letters.
            result["typed_as"] = device_typed(kwargs["text"])
        return result

    def verify(self):
        """The official AndroidWorld score for this task: 1.0 on success, lower for partial credit.

        Called only by the evaluator, once, after the episode; the model never sees it.
        """
        return float(self.task.is_successful(self.env))
