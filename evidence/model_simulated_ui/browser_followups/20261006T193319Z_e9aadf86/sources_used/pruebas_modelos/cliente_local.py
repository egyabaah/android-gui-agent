"""Transporte real para esta validación; no descarga ni sustituye respuestas.

Ollama conserva sus métricas nativas. HyperQwen utiliza Chat Completions:
los tiempos de prefill que esa API no devuelve permanecen en None.
"""
import base64
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import time
import urllib.error
import urllib.request


def convertir_historial(messages, images=None):
    """Convierte tool_name de Ollama a los tool_call_id de Chat Completions."""
    converted, pending = [], []
    for source in json.loads(json.dumps(messages)):
        role = source["role"]
        item = {"role": role, "content": source.get("content", "")}
        if role == "assistant" and source.get("tool_calls"):
            calls = []
            for call in source["tool_calls"]:
                function = call["function"]
                call_id = call.get("id") or f"course_call_{len(converted)}_{len(calls)}"
                args = function.get("arguments", {})
                calls.append({"id": call_id, "type": "function", "function": {
                    "name": function["name"],
                    "arguments": args if isinstance(args, str) else json.dumps(args),
                }})
                pending.append((call_id, function["name"]))
            item["tool_calls"] = calls
        elif role == "tool":
            name = source.get("tool_name") or source.get("name")
            explicit_id = source.get("tool_call_id")
            match = (next((p for p in pending if p[0] == explicit_id), None) if explicit_id
                     else next((p for p in pending if p[1] == name), None))
            if match is None:
                raise ValueError("Un resultado de herramienta no tiene una llamada anterior correspondiente.")
            pending.remove(match)
            item["tool_call_id"] = match[0]
        converted.append(item)
    if images:
        if not converted or converted[-1]["role"] != "user":
            raise ValueError("La imagen debe acompañar a un mensaje user.")
        content = [{"type": "text", "text": converted[-1]["content"]}]
        for value in images:
            raw = base64.b64decode(value, validate=True)
            mime = "image/png" if raw.startswith(b"\x89PNG") else "image/jpeg"
            content.append({"type": "image_url", "image_url": {"url": f"data:{mime};base64,{value}"}})
        converted[-1]["content"] = content
    return converted


def redact_images(value):
    """Conservar hashes y tamaño de imágenes; evitar enormes logs base64."""
    if isinstance(value, list):
        return [redact_images(v) for v in value]
    if not isinstance(value, dict):
        return value
    result = {}
    for key, item in value.items():
        if key == "images":
            result[key] = [{"sha256": hashlib.sha256(base64.b64decode(v)).hexdigest(),
                            "bytes": len(base64.b64decode(v))} for v in item]
        elif key == "image_url" and isinstance(item, dict) and item.get("url", "").startswith("data:"):
            raw = base64.b64decode(item["url"].split(",", 1)[1])
            result[key] = {"sha256": hashlib.sha256(raw).hexdigest(), "bytes": len(raw)}
        else:
            result[key] = redact_images(item)
    return result


class LocalClient:
    def __init__(self, provider, base_url, model, out):
        if provider not in {"ollama", "hyperqwen"}:
            raise ValueError("Proveedor no soportado.")
        self.provider, self.base_url, self.model = provider, base_url.rstrip("/"), model
        self.out = Path(out)
        self.records = []
        self.out.mkdir(parents=True, exist_ok=True)
        self.think = None

    def save(self):
        result = {"provider": self.provider, "endpoint": self.base_url, "model": self.model,
                  "requests_attempted": len(self.records), "records": self.records}
        (self.out / "requests.json").write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    def post(self, path, payload, timeout=120):
        record = {"utc": datetime.now(timezone.utc).isoformat(), "path": path,
                  "request": redact_images(payload), "status": "requested"}
        self.records.append(record)
        self.save()  # Conservar también intentos fallidos.
        start = time.perf_counter()
        request = urllib.request.Request(self.base_url + path, data=json.dumps(payload).encode("utf-8"),
                                         headers={"Content-Type": "application/json"}, method="POST")
        try:
            with urllib.request.urlopen(request, timeout=timeout) as response:
                result = json.load(response)
                record.update(status="responded", http_status=response.status, response=result)
            return result
        except urllib.error.HTTPError as exc:
            record.update(status="error", http_status=exc.code, error_type=type(exc).__name__)
            # Los inputs son sintéticos. El cuerpo ayuda a distinguir schema/template/auth.
            record["error_body"] = exc.read(2000).decode("utf-8", errors="replace")
            raise
        except Exception as exc:
            record.update(status="error", error_type=type(exc).__name__, error=str(exc))
            raise
        finally:
            record["wall_seconds"] = time.perf_counter() - start
            self.save()

    def configure(self):
        if self.provider == "ollama":
            info = self.post("/api/show", {"model": self.model})
            if "thinking" in info.get("capabilities", []):
                self.think = False
        return self.think

    def chat(self, messages, *, tools=None, temperature=0, seed=42, model=None,
             schema=None, num_predict=256, images=None, timeout=120):
        if model and model != self.model:
            raise ValueError("El modelo solicitado no coincide con el catálogo seleccionado.")
        if self.provider == "ollama":
            history = json.loads(json.dumps(messages))
            if images:
                history[-1]["images"] = images
            payload = {"model": self.model, "messages": history, "stream": False,
                       "options": {"temperature": temperature, "num_predict": num_predict, "num_ctx": 4096}}
            if self.think is not None:
                payload["think"] = self.think
            if seed is not None:
                payload["options"]["seed"] = seed
            if tools is not None:
                payload["tools"] = tools
            if schema is not None:
                payload["format"] = schema
            response = self.post("/api/chat", payload, timeout)
        else:
            payload = {"model": self.model, "messages": convertir_historial(messages, images),
                       "stream": False, "temperature": temperature, "max_tokens": num_predict,
                       "chat_template_kwargs": {"enable_thinking": False}}
            if seed is not None:
                payload["seed"] = seed
            if tools is not None:
                payload["tools"] = tools
            if schema is not None:
                payload["response_format"] = {"type": "json_schema", "json_schema": {
                    "name": "course_response", "schema": schema}}
            raw = self.post("/v1/chat/completions", payload, timeout)
            choice = raw["choices"][0]
            message = choice["message"]
            usage = raw.get("usage") or {}
            details = usage.get("prompt_tokens_details") or {}
            # Se preservan los IDs. El ejecutor del curso acepta argumentos string o dict.
            response = {"model": raw.get("model"), "message": message,
                        "done": True, "done_reason": choice.get("finish_reason"),
                        "prompt_eval_count": usage.get("prompt_tokens"),
                        "eval_count": usage.get("completion_tokens"),
                        "prompt_eval_duration": None,
                        "prompt_eval_cached_count": details.get("cached_tokens"),
                        "provider": "hyperqwen_chat_completions", "raw_response": raw}
        if response.get("done_reason") == "length":
            raise ValueError("La respuesta fue truncada por el límite de salida; no se ejecuta como acción.")
        if response.get("error") or not isinstance(response.get("message"), dict):
            raise ValueError("Respuesta inválida del modelo.")
        return response


if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("provider", choices=["ollama", "hyperqwen"])
    args = parser.parse_args()
    catalog = json.loads((Path(__file__).resolve().parent / "catalogos.json").read_text(encoding="utf-8"))
    expected = "qwen3.5:4b-q8_0" if args.provider == "ollama" else "qwen3.8-27b"
    row = next(r for r in catalog["records"] if r["service"] == args.provider)
    assert any(m.get("name", m.get("id")) == expected for m in row.get("models", [])), "Modelo ausente del catálogo."
    url = row["url"].split("/api/")[0].split("/v1/")[0]
    client = LocalClient(args.provider, url, expected, Path(__file__).resolve().parent / (args.provider + "_smoke"))
    client.configure()
    reply = client.chat([{"role": "user", "content": "Return only the result of 17 multiplied by 23."}], num_predict=64)
    print(json.dumps({"provider": args.provider, "model": expected,
                      "content": reply["message"].get("content"), "done_reason": reply.get("done_reason")}, ensure_ascii=False))
