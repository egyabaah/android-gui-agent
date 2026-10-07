"""Tres maquetas de interfaz. No son el benchmark AndroidWorld ni un modelo AI."""
from html import escape
import json
import math
import random
from core import Observation

TASKS = ["ContactsAddContact", "MarkorCreateNote", "BrowserMultiply"]


def element(text, *, editable=False, clickable=False):
    return {"text": text, "editable": editable, "clickable": clickable, "enabled": True}


class DemoEnvironment:
    def __init__(self, task, seed):
        if task not in TASKS:
            raise ValueError("Maqueta desconocida.")
        self.task, self.seed, self.page = task, seed, "form"
        self.fields = ["", ""] if task != "BrowserMultiply" else [""]
        self.saved = False
        self.count = 0
        self.numbers = random.Random(seed).choices(range(2, 10), k=5)
        if task == "ContactsAddContact":
            self.params = {"name": f"Ada Demo {seed}", "number": f"000{seed:06d}"}
        elif task == "MarkorCreateNote":
            self.params = {"file_name": f"demo_{seed}.txt", "text": f"Agente de práctica. Semilla {seed}."}
        else:
            self.params = {}
        self.goal = json.dumps({"task": task, "params": self.params,
                               "instruction": "Complete the form and save it." if task != "BrowserMultiply" else
                               "Click the button five times, remember the numbers, enter the product, and submit."})

    def observe(self):
        if self.task == "BrowserMultiply":
            # AndroidWorld muestra el primer factor al cargar; clics 1..4 muestran
            # los siguientes, y el quinto clic oculta el número y abre el formulario.
            if self.page in {"Success!", "Incorrect product"}:
                entries = [element(self.page)]
            elif self.count < 5:
                entries = [element(str(self.numbers[self.count])), element("Click Me", clickable=True)]
            else:
                entries = [element("Enter the product"), element(self.fields[0], editable=True),
                           element("Submit", clickable=True)]
                entries[1]["hint"] = "Enter the product"
            screen = f"BrowserMultiply synthetic; observed_count={self.count}; result={self.page}"
        else:
            entries = [element(self.fields[0], editable=True), element(self.fields[1], editable=True),
                       element("Save", clickable=True), element("Saved" if self.saved else "Not saved")]
            screen = f"{self.task} synthetic form"
        for i, e in enumerate(entries):
            e.update(index=i, bounds=[40, 140+i*110, 660, 220+i*110])
        svg = '<svg xmlns="http://www.w3.org/2000/svg" width="700" height="650">'
        svg += '<rect width="700" height="650" fill="#f0f5f9"/>'
        svg += '<text x="30" y="45" font-size="20" fill="#13334f">INTERFAZ SIMULADA · SIN ANDROID</text>'
        svg += f'<text x="30" y="80" font-size="18">{escape(self.task)}</text>'
        for e in entries:
            y = e["bounds"][1]
            svg += f'<rect x="40" y="{y}" width="620" height="80" rx="10" fill="white" stroke="#647b8d"/>'
            svg += f'<text x="55" y="{y+45}" font-size="19">[{e["index"]}] {escape(e["text"] or "(campo vacío)")}</text>'
        svg += '</svg>'
        return Observation(entries, 700, 650, screen, svg.encode(), "svg")

    def execute(self, action):
        kind, index = action["action_type"], action.get("index")
        if index is not None:
            entries = self.observe().elements
            if type(index) is not int or not 0 <= index < len(entries):
                raise ValueError("El índice no está en la pantalla actual de la maqueta.")
            if kind == "input_text" and not entries[index]["editable"]:
                raise ValueError("El formulario de respuesta todavía no es editable.")
            if kind == "click" and not entries[index]["clickable"]:
                raise ValueError("El elemento visible no es un botón de la maqueta.")
        if kind == "input_text":
            if self.task == "BrowserMultiply":
                self.fields[0] = action["text"]
            else:
                self.fields[index] = action["text"]
        elif kind == "click":
            if self.task == "BrowserMultiply":
                if index == 1 and self.count < 5:
                    self.count += 1
                elif self.count == 5 and index == 2:
                    self.page = "Success!" if self.verify_inputs() else "Incorrect product"
            elif index == 2:
                self.saved = True
        elif kind != "wait":
            raise ValueError("La maqueta solo soporta clicks por índice, input_text y wait.")
        return {"executed": True, "kind": kind}

    def verify_inputs(self):
        return self.count == 5 and self.fields[0] == str(math.prod(self.numbers))

    def verify(self):
        if self.task == "BrowserMultiply":
            return float(self.page == "Success!" and self.verify_inputs())
        expected = list(self.params.values())
        return float(self.saved and self.fields == expected)


class FixturePolicy:
    """Guion explícito para probar el harness. En base se inyecta un lost_value."""
    real_model = False

    def decide(self, goal, observation, history, scratch, memory_math):
        request = json.loads(goal)
        task, params = request["task"], request["params"]
        if task != "BrowserMultiply":
            expected = list(params.values())
            for i, value in enumerate(expected):
                if observation.elements[i]["text"] != value:
                    action = {"action_type": "input_text", "index": i, "text": value}
                    break
            else:
                action = ({"action_type": "click", "index": 2} if observation.elements[3]["text"] != "Saved" else
                          {"action_type": "status", "goal_status": "complete"})
        else:
            import re
            count = int(re.search(r"observed_count=(\d+)", observation.screen)[1])
            if "result=Success!" in observation.screen or "result=Incorrect product" in observation.screen:
                action = {"action_type": "status", "goal_status": "complete"}
            elif memory_math and count < 5 and str(count + 1) not in scratch:
                action = {"action_type": "remember_number", "index": 0, "slot": count + 1}
            elif count < 5:
                action = {"action_type": "click", "index": 1}
            elif observation.elements[1]["text"] == "":
                action = ({"action_type": "type_product", "index": 1} if memory_math else
                          {"action_type": "input_text", "index": 1, "text": "1"})
            else:
                action = {"action_type": "click", "index": 2}
        return action, {"name": "scripted_fixture_NOT_LLM", "intentionally_injected_lost_value": task == "BrowserMultiply" and not memory_math}
