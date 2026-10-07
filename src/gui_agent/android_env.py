"""AndroidWorld adapter: accessibility tree + screenshot in, validated JSONAction out."""

import hashlib
import io

from .agent import ActionOutcomeUnknown, Observation


def serialize_elements(elements):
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
    def __init__(self, env, task):
        self.env, self.task = env, task
        self.last_elements = None
        self.last_dimensions = None
        self.last_pixels_sha256 = None

    @staticmethod
    def _pixels_sha256(pixels):
        return hashlib.sha256(pixels.tobytes()).hexdigest()

    def observe(self):
        # Deferred imports: the offline suite needs neither Pillow nor AndroidWorld.
        from PIL import Image

        state = self.env.get_state(wait_to_stabilize=True)
        elements = serialize_elements(state.ui_elements)
        self.last_elements = elements
        image = Image.fromarray(state.pixels).convert("RGB")
        self.last_dimensions = (image.width, image.height)
        self.last_pixels_sha256 = self._pixels_sha256(state.pixels)
        stream = io.BytesIO()
        image.save(stream, format="PNG")
        return Observation(
            elements, image.width, image.height, "AndroidWorld live test emulator", stream.getvalue(), "png"
        )

    def execute(self, action):
        from android_world.env.json_action import JSONAction

        if self.last_elements is None:
            raise ValueError("No current observation; observe before acting.")
        if "index" in action or (action.get("action_type") == "click" and "x" in action):
            state = self.env.get_state(wait_to_stabilize=True)
            current = serialize_elements(state.ui_elements)
            dimensions = (int(state.pixels.shape[1]), int(state.pixels.shape[0]))
            if dimensions != self.last_dimensions:
                raise ValueError("Screen dimensions changed since observation; observe again.")
        if "index" in action:
            index = action["index"]
            if (
                self.last_elements is None
                or index >= len(current)
                or current[index] != self.last_elements[index]
            ):
                raise ValueError(
                    "The screen changed since this observation, so the action was not sent; "
                    "decide again from the new observation."
                )
        if action.get("action_type") == "click" and "x" in action:
            if current != self.last_elements or self._pixels_sha256(state.pixels) != self.last_pixels_sha256:
                raise ValueError("Coordinate target is stale; observe again before clicking.")
        kwargs = dict(action)
        if kwargs["action_type"] == "input_text":
            kwargs["clear_text"] = True
        prepared = JSONAction(**kwargs)
        self.last_elements = None  # An action requires a new observation before the next one.
        try:
            self.env.execute_action(prepared)
        except Exception as exc:
            raise ActionOutcomeUnknown(
                "Android action submission outcome is unknown; observe before any retry."
            ) from exc
        return {"submitted_to_environment": True, "goal_verified": False}

    def verify(self):
        # Called only by the evaluator, after the episode.
        return float(self.task.is_successful(self.env))
