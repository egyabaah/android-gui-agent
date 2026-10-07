"""Utilidades transparentes: solo biblioteca estándar de Python."""
import csv
import json
import os
from pathlib import Path
import urllib.error
import urllib.request

ROOT = Path(__file__).resolve().parent


def ollama_preflight(model, timeout=10):
    """Solo lee el catálogo instalado; no carga ni descarga modelos."""
    host = os.environ.get("OLLAMA_HOST", "http://localhost:11434").rstrip("/")
    try:
        with urllib.request.urlopen(host + "/api/tags", timeout=timeout) as response:
            data = json.load(response)
    except (urllib.error.URLError, TimeoutError) as exc:
        raise RuntimeError(f"Ollama no disponible: {host}. No se ha inicializado ninguna tarea.") from exc
    names = {m.get("name") for m in data.get("models", []) if isinstance(m, dict)}
    requested = model if ":" in model else model + ":latest"
    if model not in names and requested not in names:
        raise RuntimeError(f"El modelo {model!r} no aparece en Ollama. No se descarga automáticamente.")
    return {"endpoint": host, "model_installed": requested if requested in names else model,
            "inference_tested": False}


def guardar_json(path, data):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return path


def guardar_csv(path, rows):
    if not rows:
        return
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)


def ollama_chat(messages, *, tools=None, temperature=0, seed=42, model=None,
                schema=None, num_predict=256, images=None, timeout=60):
    """Una llamada real. No instala modelos ni sustituye errores por respuestas ficticias."""
    host = os.environ.get("OLLAMA_HOST", "http://localhost:11434").rstrip("/")
    model = model or os.environ.get("OLLAMA_MODEL", "qwen3-vl:4b")
    messages = json.loads(json.dumps(messages))  # Copia: no cambiar el historial original.
    if images:
        messages[-1]["images"] = images
    request = {"model": model, "messages": messages, "stream": False,
               "options": {"temperature": temperature, "num_predict": num_predict}}
    if seed is not None:
        request["options"]["seed"] = seed
    if tools is not None:
        request["tools"] = tools
    if schema is not None:
        request["format"] = schema
    # Opt-in explícito: el usuario puede seleccionar la opción ya comprobada
    # para su modelo. Sin esta variable conservamos el comportamiento del servidor.
    think_option = os.environ.get("OLLAMA_THINK")
    if think_option is not None:
        if think_option.casefold() not in {"true", "false"}:
            raise ValueError("OLLAMA_THINK debe ser true o false; elimínala para usar el valor por defecto.")
        request["think"] = think_option.casefold() == "true"
    req = urllib.request.Request(host + "/api/chat", data=json.dumps(request).encode("utf-8"),
                                 headers={"Content-Type": "application/json"}, method="POST")
    try:
        with urllib.request.urlopen(req, timeout=timeout) as response:
            data = json.load(response)
    except (urllib.error.URLError, TimeoutError) as error:
        raise RuntimeError(f"Ollama no respondió en {host}: {error}") from error
    if not isinstance(data, dict) or data.get("error"):
        raise ValueError("Respuesta inválida de Ollama: " + str(data))
    if data.get("done_reason") == "length":
        raise ValueError("Respuesta truncada: aumenta num_predict antes de ejecutar acciones.")
    if not isinstance(data.get("message"), dict) or data["message"].get("role") != "assistant":
        raise ValueError("Falta un mensaje assistant válido.")
    return data
