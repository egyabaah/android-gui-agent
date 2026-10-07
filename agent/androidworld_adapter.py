"""Adaptador basado en la API oficial consultada el 06-10-2026; integración real pendiente."""
import dataclasses
import io
from core import Observation


def serialize_elements(elements):
    rows = []
    for i, e in enumerate(elements):
        bbox = e.bbox_pixels
        rows.append({"index": i, "text": e.text or "", "description": e.content_description or "",
                     "hint": e.hint_text or "", "class_name": e.class_name or "",
                     "editable": bool(e.is_editable), "clickable": bool(e.is_clickable),
                     "enabled": e.is_enabled, "focused": e.is_focused,
                     "resource_id": e.resource_id,
                     "bounds": [bbox.x_min, bbox.y_min, bbox.x_max, bbox.y_max] if bbox else None})
    return rows


class AndroidWorldEnvironment:
    def __init__(self, env, task):
        self.env, self.task = env, task
        self.last_elements = None

    def observe(self):
        # Importación diferida: las demos no necesitan Pillow ni AndroidWorld.
        from PIL import Image
        state = self.env.get_state(wait_to_stabilize=True)
        elements = serialize_elements(state.ui_elements)
        self.last_elements = elements
        image = Image.fromarray(state.pixels).convert("RGB")
        stream = io.BytesIO()
        image.save(stream, format="PNG")
        return Observation(elements, image.width, image.height, "AndroidWorld live test emulator",
                           stream.getvalue(), "png")

    def execute(self, action):
        from android_world.env.json_action import JSONAction
        if "index" in action:
            current = serialize_elements(self.env.get_state(wait_to_stabilize=True).ui_elements)
            index = action["index"]
            if self.last_elements is None or index >= len(current) or current[index] != self.last_elements[index]:
                raise ValueError("La UI cambió desde la observación; vuelve a observar antes de actuar.")
        kwargs = dict(action)
        if kwargs["action_type"] == "input_text":
            kwargs["clear_text"] = True
        self.env.execute_action(JSONAction(**kwargs))
        return {"submitted_to_environment": True, "goal_verified": False}

    def verify(self):
        # Se consulta SOLO desde el evaluador, después del episodio.
        return float(self.task.is_successful(self.env))
