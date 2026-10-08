"""Ollama native /api/chat transport (JSON schema via `format`)."""

import json

from .http import DEFAULT_TIMEOUT, ProviderResponseError, _endpoint, _post_json


class OllamaNative:
    """Ollama native /api/chat: no key, and the action schema is passed as ``format``."""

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
            # Ollama's name for the output cap (max_tokens in the OpenAI-style APIs).
            "num_predict": max_output_tokens,
            "temperature": 0 if temperature is None else temperature,
        }
        self.url = _endpoint(base_url, "/api/chat")

    def preflight(self):
        """Run-record facts, no request: provider and model (there is no key to check)."""
        return {"provider": self.name, "model": self.model, "inference_tested": False}

    def complete(self, messages, schema, image_data_url, metadata):
        """One /api/chat request; the contract and the metadata keys are in the package docstring.

        Only done_reason "stop" is a complete reply. response_id is always None, and usage holds Ollama's
        two token counters as input_tokens and output_tokens, the names report.py reads.
        """
        copied = json.loads(json.dumps(messages))  # deep copy: the image goes into the copy only
        if image_data_url:
            # Ollama takes bare base64 in "images", not a data URL.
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
