"""Harness común a la maqueta y al adaptador AndroidWorld. Sin dependencias externas."""
from dataclasses import dataclass, field
import hashlib
import json
import math
from pathlib import Path
import re
import time


@dataclass
class Observation:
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
    done: bool
    data: dict = field(default_factory=dict)


def observation_fingerprint(observation):
    """Huella de UI accesible; excluye diagnósticos internos del simulador."""
    visible = {"elements": observation.elements, "width": observation.width, "height": observation.height}
    return hashlib.sha256(json.dumps(visible, sort_keys=True, ensure_ascii=False).encode()).hexdigest()


def validate_action(action, observation, memory_math=False):
    """Contrato estricto antes de permitir una acción; bool no cuenta como int."""
    if not isinstance(action, dict):
        raise ValueError("La acción debe ser un objeto JSON.")
    kind = action.get("action_type")
    contracts = {"click": ({"index", "x", "y"}, set()),
                 "input_text": ({"index", "text"}, {"index", "text"}),
                 "open_app": ({"app_name"}, {"app_name"}),
                 "scroll": ({"direction"}, {"direction"}),
                 "navigate_back": (set(), set()), "navigate_home": (set(), set()),
                 "keyboard_enter": (set(), set()), "wait": (set(), set()),
                 "status": ({"goal_status"}, {"goal_status"})}
    if memory_math:
        contracts.update(remember_number=({"index", "slot"}, {"index", "slot"}),
                         type_product=({"index"}, {"index"}))
    if kind not in contracts:
        raise ValueError("Acción no disponible: " + str(kind))
    allowed, required = contracts[kind]
    keys = set(action) - {"action_type"}
    if not required <= keys or not keys <= allowed:
        raise ValueError("Campos faltantes o inesperados para " + kind)
    if kind == "click" and keys not in ({"index"}, {"x", "y"}):
        raise ValueError("Click requiere index o el par x,y.")
    if "index" in action:
        index = action["index"]
        if type(index) is not int or not 0 <= index < len(observation.elements):
            raise ValueError("Índice fuera de la observación actual.")
        element = observation.elements[index]
        if kind not in {"remember_number"} and element.get("enabled") is False:
            raise ValueError("Elemento deshabilitado.")
        if kind in {"input_text", "type_product"} and element.get("editable") is not True:
            raise ValueError("Solo se escribe en un elemento editable.")
    for axis, limit in [("x", observation.width), ("y", observation.height)]:
        if axis in action and (type(action[axis]) is not int or not 0 <= action[axis] < limit):
            raise ValueError("Coordenada fuera de pantalla.")
    if "text" in action and (not isinstance(action["text"], str) or not 1 <= len(action["text"]) <= 4000):
        raise ValueError("Texto vacío, demasiado largo o de tipo incorrecto.")
    if kind == "open_app" and (not isinstance(action["app_name"], str) or action["app_name"].casefold() not in {"contacts", "markor", "chrome", "files"}):
        raise ValueError("App fuera de la lista del proyecto.")
    if kind == "scroll" and action["direction"] not in {"up", "down", "left", "right"}:
        raise ValueError("Dirección inválida.")
    if kind == "status" and action["goal_status"] not in {"complete", "infeasible"}:
        raise ValueError("Estado final inválido.")
    if "slot" in action and (type(action["slot"]) is not int or not 1 <= action["slot"] <= 5):
        raise ValueError("La memoria numérica usa slots 1 a 5.")
    return action


class GuiAgent:
    """step(goal): observa -> decide -> valida -> ejecuta -> devuelve done.

    El verificador del benchmark pertenece al evaluador y nunca se pasa al modelo.
    """
    def __init__(self, env, policy, output_dir, *, memory_math=False, max_steps=50):
        self.env, self.policy = env, policy
        self.output_dir = Path(output_dir)
        self.output_dir.mkdir(parents=True, exist_ok=True)
        self.memory_math, self.max_steps = memory_math, max_steps
        self.trace, self.scratch, self.previous_signatures = [], {}, []
        self.model_calls, self.ui_actions, self.errors = 0, 0, 0

    def step(self, goal):
        step = len(self.trace) + 1
        if step > self.max_steps:
            return StepResult(True, {"stop_reason": "step_budget", "claimed_complete": False})
        record = {"step": step, "goal": goal, "status": "observing"}
        self.trace.append(record)
        started = time.perf_counter()
        try:
            observation = self.env.observe()
            record["observation"] = observation.as_dict()
            if observation.image_bytes:
                image_path = self.output_dir / f"screen_{step:03d}.{observation.image_format}"
                image_path.write_bytes(observation.image_bytes)
                record["screenshot"] = image_path.name
            # El historial conserva resultados relevantes, sin duplicar imágenes viejas.
            context = [{"action": r.get("action"), "result": r.get("result")} for r in self.trace[:-1]][-12:]
            if getattr(self.policy, "real_model", False):
                self.model_calls += 1  # También cuenta intentos que fallen.
            action, metadata = self.policy.decide(goal, observation, context, dict(self.scratch), self.memory_math)
            record.update(action=action, model=metadata)
            validate_action(action, observation, self.memory_math)
            signature = json.dumps({"state": observation.as_dict(), "action": action, "scratch": self.scratch}, sort_keys=True)
            self.previous_signatures.append(hashlib.sha256(signature.encode()).hexdigest())
            if len(self.previous_signatures) >= 3 and len(set(self.previous_signatures[-3:])) == 1:
                record.update(status="stopped", result={"stop_reason": "no_progress"})
                return StepResult(True, {"stop_reason": "no_progress", "claimed_complete": False})
            kind = action["action_type"]
            if kind == "remember_number":
                text = observation.elements[action["index"]].get("text", "").strip()
                if not re.fullmatch(r"-?\d{1,6}", text):
                    raise ValueError("Se guarda solo un entero realmente visible, de hasta 6 cifras.")
                self.scratch[str(action["slot"])] = int(text)
                result = {"remembered": int(text), "slot": action["slot"], "source_step": step}
            elif kind == "type_product":
                if set(self.scratch) != {str(i) for i in range(1, 6)}:
                    raise ValueError("Faltan números observados: deben existir los cinco slots.")
                product = math.prod(self.scratch[str(i)] for i in range(1, 6))
                self.env.execute({"action_type": "input_text", "index": action["index"], "text": str(product)})
                self.ui_actions += 1
                result = {"product": product, "calculated_by": "Python", "numbers": list(self.scratch.values())}
            elif kind == "status":
                record.update(status="finished", result={"agent_claim": action["goal_status"]})
                return StepResult(True, {"stop_reason": "agent_done" if action["goal_status"] == "complete" else "infeasible",
                                         "claimed_complete": action["goal_status"] == "complete"})
            else:
                result = self.env.execute(action)
                result = {**result, "before_observation_sha256": observation_fingerprint(observation)}
                self.ui_actions += 1
            record.update(status="executed", result=result)
            return StepResult(False, {"stop_reason": "continue"})
        except (ValueError, OSError, RuntimeError, KeyError, TypeError) as exc:
            self.errors += 1
            record.update(status="error", result={"error": str(exc), "error_type": type(exc).__name__})
            return StepResult(self.errors >= 3, {"stop_reason": "error_budget" if self.errors >= 3 else "continue",
                                               "claimed_complete": False})
        finally:
            record["wall_seconds"] = time.perf_counter() - started
            with (self.output_dir / "trace.jsonl").open("a", encoding="utf-8") as handle:
                handle.write(json.dumps(record, ensure_ascii=False) + "\n")


def evaluate_episode(agent, goal):
    started = time.perf_counter()
    response = StepResult(False)
    for _ in range(agent.max_steps):
        response = agent.step(goal)
        if response.done:
            break
    stop = response.data.get("stop_reason") if response.done else "step_budget"
    # Estado real primero; una frase de éxito jamás sustituye al verificador.
    score = agent.env.verify()
    claimed = response.data.get("claimed_complete", False)
    return {"agent_claimed_complete": claimed, "verifier_score": score,
            "success": claimed and score == 1.0, "stop_reason": stop,
            "steps": len(agent.trace), "ui_actions": agent.ui_actions,
            "real_model_calls": agent.model_calls, "errors": agent.errors,
            "wall_seconds": time.perf_counter()-started}
