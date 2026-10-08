"""Ollama native /api/chat transport (JSON schema via `format`)."""

import json

from .http import DEFAULT_TIMEOUT, ProviderResponseError, _endpoint, _post_json


class OllamaNative:
    name = "ollama"

    def __init__(
        self,
        model,
        *,
        timeout=DEFAULT_TIMEOUT,
        base_url="http://localhost:11434",
        max_output_tokens=8192,
        temperature=None,
    ):
        self.model, self.timeout, self.base_url = model, timeout, base_url
        # Ollama samples at 0.8 by default; this project pins greedy decoding unless told otherwise.
        self.options = {
            "num_predict": max_output_tokens,
            "temperature": 0 if temperature is None else temperature,
        }
        self.url = _endpoint(base_url, "/api/chat")

    def preflight(self):
        return {"provider": self.name, "model": self.model, "inference_tested": False}

    def complete(self, messages, schema, image_data_url, metadata):
        copied = json.loads(json.dumps(messages))
        if image_data_url:
            copied[1]["images"] = [image_data_url.split(",", 1)[1]]
        body = {
            "model": self.model,
            "messages": copied,
            "format": schema,
            "stream": False,
            "options": dict(self.options),
        }
        data = _post_json(self.url, body, api_key=None, timeout=self.timeout, metadata=metadata)
        message = data.get("message") if isinstance(data.get("message"), dict) else {}
        raw = message.get("content")
        metadata.update(
            actual_model=data.get("model"),
            raw_output=raw,
            response_id=None,
            usage={"input_tokens": data.get("prompt_eval_count"), "output_tokens": data.get("eval_count")},
            finish_reason=data.get("done_reason"),
        )
        if data.get("error") or data.get("done_reason") != "stop":
            raise ProviderResponseError("Provider response was incomplete or failed.", metadata)
        if message.get("role") != "assistant" or not isinstance(raw, str) or not raw:
            raise ProviderResponseError("Provider response contained no action text.", metadata)
        return raw
