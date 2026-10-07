"""Harness común a la maqueta y al adaptador AndroidWorld. Sin dependencias externas."""
from dataclasses import dataclass, field
import hashlib
import json
import math
import os
from pathlib import Path
import re
import time
from runtime_support import atomic_json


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


def observation_id(observation):
    """Same identity supplied to both model-policy variants."""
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


class ActionOutcomeUnknown(RuntimeError):
    """The UI transport may have submitted an action; never replay it blindly."""


# action_type -> (allowed fields, required fields)
ACTION_CONTRACTS = {"click": ({"index", "x", "y"}, set()),
                    "input_text": ({"index", "text"}, {"index", "text"}),
                    "open_app": ({"app_name"}, {"app_name"}),
                    "scroll": ({"direction"}, {"direction"}),
                    "navigate_back": (set(), set()), "navigate_home": (set(), set()),
                    "keyboard_enter": (set(), set()), "wait": (set(), set()),
                    "status": ({"goal_status"}, {"goal_status"})}
MEMORY_MATH_CONTRACTS = {"remember_number": ({"index", "slot"}, {"index", "slot"}),
                         "type_product": ({"index"}, {"index"})}


def action_contracts(memory_math=False):
    return {**ACTION_CONTRACTS, **(MEMORY_MATH_CONTRACTS if memory_math else {})}


def validate_action(action, observation, memory_math=False):
    """Contrato estricto antes de permitir una acción; bool no cuenta como int."""
    if not isinstance(action, dict):
        raise ValueError("La acción debe ser un objeto JSON.")
    kind = action.get("action_type")
    contracts = action_contracts(memory_math)
    if kind not in contracts:
        raise ValueError("Acción no disponible: " + str(kind))
    allowed, required = contracts[kind]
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
    if kind == "open_app" and (not isinstance(action["app_name"], str) or action["app_name"].casefold() not in {"contacts", "markor", "chrome", "files", "simple sms messenger"}):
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
    def __init__(self, env, policy, output_dir, *, memory_math=False, max_steps=50,
                 max_model_requests=None, max_ui_actions=None, max_episode_seconds=None,
                 max_errors=3, max_no_progress=3):
        limits = (max_steps, max_errors, max_no_progress)
        optional_limits = (max_model_requests, max_ui_actions)
        if any(type(value) is not int or value < 1 for value in limits) or any(
                value is not None and (type(value) is not int or value < 1) for value in optional_limits):
            raise ValueError("Episode count limits must be positive integers.")
        if max_episode_seconds is not None and (isinstance(max_episode_seconds, bool) or
                not isinstance(max_episode_seconds, (int, float)) or
                not math.isfinite(max_episode_seconds) or max_episode_seconds <= 0):
            raise ValueError("Episode time limit must be finite and positive.")
        self.env, self.policy = env, policy
        self.output_dir = Path(output_dir)
        self.output_dir.mkdir(parents=True, exist_ok=True)
        self.memory_math, self.max_steps = memory_math, max_steps
        self.max_model_requests, self.max_ui_actions = max_model_requests, max_ui_actions
        self.max_episode_seconds = max_episode_seconds
        self.max_errors, self.max_no_progress = max_errors, max_no_progress
        self.episode_started = None
        self.trace, self.scratch, self.previous_signatures = [], {}, []
        self.model_calls, self.ui_actions, self.errors = 0, 0, 0

    def step(self, goal):
        if self.episode_started is None:
            self.episode_started = time.monotonic()
        step = len(self.trace) + 1
        for exhausted, reason in (
                (step > self.max_steps, "step_budget"),
                (self.max_model_requests is not None and self.model_calls >= self.max_model_requests,
                 "model_request_budget"),
                (self.max_ui_actions is not None and self.ui_actions >= self.max_ui_actions,
                 "ui_action_budget"),
                (self.max_episode_seconds is not None and
                 time.monotonic() - self.episode_started >= self.max_episode_seconds,
                 "episode_time_budget")):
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
            # El historial conserva resultados relevantes, sin duplicar imágenes viejas.
            context = [{"observation_id": r.get("observation_id"),
                        "observation_text": r.get("observation_text"),
                        "action": r.get("action"), "result": r.get("result")}
                       for r in self.trace[:-1]][-12:]
            record["status"] = "deciding"
            atomic_json(self.output_dir / "step_in_progress.json", record)
            try:
                action, metadata = self.policy.decide(goal, observation, context,
                                                       dict(self.scratch), self.memory_math)
            except (ValueError, OSError, RuntimeError, KeyError, TypeError) as exc:
                metadata = getattr(exc, "metadata", None)
                if isinstance(metadata, dict):
                    record["model"] = metadata
                self._count_model_requests(metadata)
                raise
            self._count_model_requests(metadata)
            record.update(action=action, model=metadata)
            if (self.max_model_requests is not None and
                    self.model_calls > self.max_model_requests):
                record.update(status="stopped", result={"stop_reason": "model_request_budget"})
                return StepResult(True, {"stop_reason": "model_request_budget", "claimed_complete": False})
            validate_action(action, observation, self.memory_math)
            record["status"] = "action_validated"
            atomic_json(self.output_dir / "step_in_progress.json", record)
            signature = json.dumps({"state": observation.as_dict(), "action": action, "scratch": self.scratch}, sort_keys=True)
            self.previous_signatures.append(hashlib.sha256(signature.encode()).hexdigest())
            if (len(self.previous_signatures) >= self.max_no_progress and
                    len(set(self.previous_signatures[-self.max_no_progress:])) == 1):
                record.update(status="stopped", result={"stop_reason": "no_progress"})
                return StepResult(True, {"stop_reason": "no_progress", "claimed_complete": False})
            kind = action["action_type"]
            if (kind in {"click", "input_text", "open_app", "scroll", "navigate_back",
                         "navigate_home", "keyboard_enter", "wait", "type_product"} and
                    self.max_ui_actions is not None and self.ui_actions >= self.max_ui_actions):
                record.update(status="stopped", result={"stop_reason": "ui_action_budget"})
                return StepResult(True, {"stop_reason": "ui_action_budget", "claimed_complete": False})
            if (self.max_episode_seconds is not None and
                    time.monotonic() - self.episode_started >= self.max_episode_seconds):
                record.update(status="stopped", result={"stop_reason": "episode_time_budget"})
                return StepResult(True, {"stop_reason": "episode_time_budget", "claimed_complete": False})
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
                self._execute_ui({"action_type": "input_text", "index": action["index"], "text": str(product)})
                result = {"product": product, "calculated_by": "Python", "numbers": list(self.scratch.values())}
            elif kind == "status":
                record.update(status="finished", result={"agent_claim": action["goal_status"]})
                return StepResult(True, {"stop_reason": "agent_done" if action["goal_status"] == "complete" else "infeasible",
                                         "claimed_complete": action["goal_status"] == "complete"})
            else:
                result = self._execute_ui(action)
                result = {**result, "before_observation_sha256": observation_fingerprint(observation)}
            record.update(status="executed", result=result)
            return StepResult(False, {"stop_reason": "continue"})
        except ActionOutcomeUnknown as exc:
            record.update(status="outcome_unknown", result={"error": str(exc),
                          "error_type": type(exc).__name__, "action_outcome_unknown": True})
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
            self.errors += 1
            record.update(status="error", result={"error": str(exc), "error_type": type(exc).__name__})
            return StepResult(self.errors >= self.max_errors, {"stop_reason": "error_budget" if self.errors >= self.max_errors else "continue",
                                               "claimed_complete": False})
        finally:
            record["wall_seconds"] = time.perf_counter() - started
            with (self.output_dir / "trace.jsonl").open("a", encoding="utf-8") as handle:
                handle.write(json.dumps(record, ensure_ascii=False) + "\n")
                handle.flush()
                os.fsync(handle.fileno())
            atomic_json(self.output_dir / "step_in_progress.json", record)

    def _count_model_requests(self, metadata):
        if not getattr(self.policy, "real_model", False):
            return
        count = metadata.get("request_count") if isinstance(metadata, dict) else None
        # Legacy policies have no physical request count; reserve one attempt.
        self.model_calls += count if type(count) is int and count >= 0 else 1

    def _execute_ui(self, action):
        try:
            result = self.env.execute(action)
        except ActionOutcomeUnknown:
            self.ui_actions += 1  # Submitted or possibly submitted; reserve the physical budget.
            raise
        self.ui_actions += 1
        return result


def evaluate_episode(agent, goal):
    started = time.perf_counter()
    response = StepResult(False)
    for _ in range(agent.max_steps):
        response = agent.step(goal)
        if response.done:
            break
    stop = response.data.get("stop_reason") if response.done else "step_budget"
    # El verificador es independiente del policy y se consulta una sola vez al final.
    score, verification_error = None, None
    try:
        raw_score = agent.env.verify()
        if (isinstance(raw_score, (int, float)) and not isinstance(raw_score, bool)
                and math.isfinite(raw_score) and 0 <= raw_score <= 1):
            score = float(raw_score)
        else:
            verification_error = "non_finite_or_non_numeric_score"
    except Exception as exc:
        verification_error = type(exc).__name__
    claimed = response.data.get("claimed_complete", False)
    verified = None if score is None else score == 1.0
    return {"agent_claimed_complete": claimed, "verifier_score": score,
            "verifier_success": verified,
            "success": None if verified is None else claimed and verified,
            "verification_error": verification_error, "stop_reason": stop,
            "steps": len(agent.trace), "ui_actions": agent.ui_actions,
            "real_model_calls": agent.model_calls, "model_requests": agent.model_calls,
            "errors": agent.errors,
            "wall_seconds": time.perf_counter()-started}
