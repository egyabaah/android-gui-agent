"""Ollama native /api/chat transport (JSON schema via `format`)."""

from .http import DEFAULT_TIMEOUT, ProviderResponseError, _endpoint, _post_json, conversation

# 32k tokens keeps a small model's KV cache at a few GB beside the emulator. It is about half the
# transcript budget in agent.py (~60k tokens), so a long episode can outgrow it before any step is
# dropped; current Ollama then refuses the request (HTTP 400, exceed_context_size_error), which ends as a
# recorded agent error. Sent with every request, it overrides the server's OLLAMA_CONTEXT_LENGTH.
OLLAMA_CONTEXT_TOKENS = 32768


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
            # The context window. Ollama's default (4096 tokens) is smaller than one step's prompt (system
            # prompt, schema, screen, screenshot: about 5k), and the transcript grows from there.
            "num_ctx": OLLAMA_CONTEXT_TOKENS,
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
        system, turns = conversation(messages)
        # New dicts, so the image goes into this request only. Ollama reuses its computed prompt when a
        # request starts like the previous one, which the stable transcript prefix allows.
        copied = [{"role": "system", "content": system}] + [{"role": r, "content": t} for r, t in turns]
        if image_data_url:
            # Ollama takes bare base64 in "images", not a data URL, on the current (last) user turn.
            copied[-1]["images"] = [image_data_url.split(",", 1)[1]]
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
            # Ollama reports no cache hits; a reused prompt shows only as a lower prompt_eval_count.
            cached_input_tokens=None,
            usage={"input_tokens": data.get("prompt_eval_count"), "output_tokens": data.get("eval_count")},
            finish_reason=data.get("done_reason"),
        )
        if data.get("error") or data.get("done_reason") != "stop":
            raise ProviderResponseError("Provider response was incomplete or failed.", metadata)
        if message.get("role") != "assistant" or not isinstance(raw, str) or not raw:
            raise ProviderResponseError("Provider response contained no action text.", metadata)
        # No key on this transport, so nothing to redact.
        metadata["answer_text"] = raw
        return raw
