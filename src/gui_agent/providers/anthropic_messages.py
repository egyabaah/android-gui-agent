"""Anthropic Messages transport (Anthropic, opencode Go, Anthropic-compatible) via the official SDK.

The SDK is an optional extra (``pip install 'gui-agent[anthropic]'``) imported only when a request
is sent. Like the stdlib transports it sends one request: no SDK retry, no redirect, no
server-side fallback model, and only the configured credential.
"""

import json
import os
import time
import urllib.parse

from .http import (
    ACTION_NAME,
    DEFAULT_TIMEOUT,
    ProviderResponseError,
    _endpoint,
    _safe_raw,
    cached_input_tokens,
    conversation,
    extract_json_object,
    failure_message,
    schema_instruction,
)

# Anthropic caches only where a request marks it. ephemeral is the 5-minute cache: a step takes seconds,
# so every request refreshes it, and a 1-hour entry would cost twice as much to write.
CACHE_MARK = {"type": "ephemeral"}


def _make_client(api_key, base_url, timeout):
    """Build the SDK client for one request per decision: no retry, no redirect, no ambient credentials."""
    try:
        import anthropic
    except ImportError:
        raise ProviderResponseError(
            "The Anthropic transport needs its SDK: pip install 'gui-agent[anthropic]'."
        ) from None
    # An explicit key ("" when keyless) stops the SDK from discovering ANTHROPIC_* credentials
    # in the environment or profile files and sending them to this endpoint.
    return anthropic.Anthropic(
        api_key=api_key or "",
        base_url=base_url,
        timeout=timeout,
        max_retries=0,  # one decision = one request, recorded
        default_headers={} if api_key else {"X-Api-Key": anthropic.omit},
        # No redirects: one could forward the key to another host.
        http_client=anthropic.DefaultHttpxClient(follow_redirects=False),
    )


def _dump(value):
    """An SDK object as a JSON-safe dict without null fields, or None if it has no model_dump."""
    return value.model_dump(mode="json", exclude_none=True) if hasattr(value, "model_dump") else None


class AnthropicMessages:
    """Anthropic Messages API via the SDK (structured_mode: json_schema, tool or prompt)."""

    name = "anthropic_messages"

    def __init__(
        self,
        model,
        *,
        base_url,
        timeout=DEFAULT_TIMEOUT,
        api_key_env=None,
        allow_insecure_http=False,
        structured_mode="json_schema",
        reasoning_effort=None,
        max_output_tokens=8192,
        temperature=None,
        prompt_cache=False,
    ):
        if structured_mode not in {"json_schema", "tool", "prompt"}:
            raise ValueError(f"Anthropic Messages cannot use structured mode {structured_mode!r}.")
        _endpoint(base_url, "/v1/messages", keyed=bool(api_key_env), allow_insecure_http=allow_insecure_http)
        self.model, self.base_url, self.timeout = model, base_url.rstrip("/"), timeout
        self.api_key_env, self.structured_mode = api_key_env, structured_mode
        self.reasoning_effort, self.max_output_tokens, self.temperature = (
            reasoning_effort,
            max_output_tokens,
            temperature,
        )
        # Cache markers only where the preset says the endpoint takes them (api.anthropic.com).
        self.prompt_cache = prompt_cache
        # Built on the first request and reused; _client_key is the key it was built with.
        self._client = self._client_key = None

    def preflight(self):
        """Run-record facts, no request: provider, model and whether the key variable is set."""
        return {
            "provider": self.name,
            "model": self.model,
            "api_key_configured": bool(os.environ.get(self.api_key_env)) if self.api_key_env else None,
            "inference_tested": False,
        }

    def request(self, messages, schema, image_data_url):
        """The keyword arguments for one ``messages.create`` call.

        Earlier turns are replayed as plain text blocks (thinking blocks never are). With prompt_cache,
        two cache marks: the system prompt, and the last assistant turn, which ends the part of the
        transcript that every later request repeats byte for byte. The current turn, with the
        screenshot, comes after the last mark, so it is never written to the cache.
        """
        system, turns = conversation(messages)
        chat = [{"role": role, "content": [{"type": "text", "text": text}]} for role, text in turns]
        if image_data_url:
            header, _, data = image_data_url.partition(",")
            media_type = header.removeprefix("data:").removesuffix(";base64")
            # Anthropic recommends placing images before the text that refers to them.
            chat[-1]["content"].insert(
                0, {"type": "image", "source": {"type": "base64", "media_type": media_type, "data": data}}
            )
        if self.prompt_cache:
            last_answer = next((turn for turn in reversed(chat) if turn["role"] == "assistant"), None)
            if last_answer is not None:
                last_answer["content"][-1]["cache_control"] = dict(CACHE_MARK)
        body = {
            "model": self.model,
            # This API names the output cap max_tokens (OpenAI Responses: max_output_tokens).
            "max_tokens": self.max_output_tokens,
            "system": system,
            "messages": chat,
        }
        output_config = {}
        if self.structured_mode == "json_schema":
            output_config["format"] = {"type": "json_schema", "schema": schema}
        elif self.structured_mode == "tool":
            body["tools"] = [
                {
                    "name": ACTION_NAME,
                    "description": "Perform exactly one GUI action.",
                    "input_schema": schema,
                }
            ]
            body["tool_choice"] = {"type": "tool", "name": ACTION_NAME}
        else:
            body["system"] += schema_instruction(schema)
        if self.reasoning_effort:
            output_config["effort"] = self.reasoning_effort
        if output_config:
            body["output_config"] = output_config
        # Sent only when asked for: Claude Haiku 5.5 rejects a temperature (docs/providers.md).
        if self.temperature is not None:
            body["temperature"] = self.temperature
        if self.prompt_cache:
            # Last, after the schema text joins the system prompt in prompt mode.
            body["system"] = [{"type": "text", "text": body["system"], "cache_control": dict(CACHE_MARK)}]
        return body

    def complete(self, messages, schema, image_data_url, metadata):
        """One ``messages.create`` call; the contract and the metadata keys are in the package docstring.

        Accepts only a normal finish: stop_reason end_turn (tool_use in tool mode). A refusal, any other
        stop reason or an empty reply raises ProviderResponseError, with the reply kept in ``metadata``.
        The SDK client is built on the first call and reused.
        """
        if self._client is None:
            key = os.environ.get(self.api_key_env) if self.api_key_env else None
            if self.api_key_env and not key:
                raise ProviderResponseError(
                    f"Provider API key is not configured: set {self.api_key_env} (in .env or the environment).",
                    metadata,
                )
            try:
                client = _make_client(key, self.base_url, self.timeout)
            except ProviderResponseError as exc:
                # No request went out: keep this step's metadata, so request_count stays 0 in the trace.
                raise ProviderResponseError(str(exc), metadata) from None
            self._client, self._client_key = client, key
        key = self._client_key  # redact the key the client actually sends
        body = self.request(messages, schema, image_data_url)
        started = time.perf_counter()
        metadata["request_count"] = 1
        try:
            response = self._client.messages.create(**body)
        # Deliberately broad: the SDK raises separate status, timeout and connection errors, and whatever
        # it raises must become one recorded ProviderResponseError, never an uncaught SDK exception.
        except Exception as exc:
            metadata["wall_seconds"] = time.perf_counter() - started
            metadata["error_type"] = type(exc).__name__
            status = getattr(exc, "status_code", None)
            if isinstance(status, int):
                metadata["http_status"] = status
                metadata["redirect_blocked"] = 300 <= status < 400
            request_id = getattr(exc, "request_id", None)
            if request_id:
                metadata["request_id"] = _safe_raw(str(request_id)[:200], key)
            body_text = getattr(exc, "body", None)
            if body_text is not None:
                if not isinstance(body_text, str):
                    body_text = json.dumps(body_text, ensure_ascii=False, default=str)
                metadata["raw_output"] = _safe_raw(body_text[:4096], key)
                metadata["raw_output_truncated"] = len(body_text) > 4096
            message = failure_message(
                urllib.parse.urlsplit(self.base_url).hostname,
                self.api_key_env,
                self.timeout,
                status=status if isinstance(status, int) else None,
                # failure_message looks for TimeoutError; the SDK's own timeout class is matched by name.
                error=TimeoutError() if "Timeout" in type(exc).__name__ else exc,
            )
            raise ProviderResponseError(message, metadata) from None
        metadata["wall_seconds"] = time.perf_counter() - started
        stop_reason = getattr(response, "stop_reason", None)
        metadata.update(
            response_id=_safe_raw(getattr(response, "id", None), key),
            actual_model=_safe_raw(getattr(response, "model", None), key),
            usage=_safe_raw(_dump(getattr(response, "usage", None)), key),
            stop_reason=_safe_raw(stop_reason, key),
        )
        metadata["cached_input_tokens"] = cached_input_tokens(metadata["usage"])
        blocks = list(getattr(response, "content", None) or [])
        if self.structured_mode == "tool":
            # tool_choice forces the action tool, so the first tool_use block holds the action as its input.
            call = next((block for block in blocks if getattr(block, "type", None) == "tool_use"), None)
            raw = json.dumps(call.input, ensure_ascii=False) if call is not None else None
        else:
            # The action is the first text block. Thinking blocks come before it and are skipped, and
            # any later text is ignored.
            raw = next((block.text for block in blocks if getattr(block, "type", None) == "text"), None)
        metadata["raw_output"] = _safe_raw(raw, key)
        if stop_reason == "refusal":
            metadata["stop_details"] = _safe_raw(_dump(getattr(response, "stop_details", None)), key)
            raise ProviderResponseError("Provider refused the action request.", metadata)
        # Only a normal finish passes: max_tokens, for one, leaves cut-off JSON.
        if stop_reason != ("tool_use" if self.structured_mode == "tool" else "end_turn"):
            raise ProviderResponseError("Provider response was incomplete or failed.", metadata)
        if not raw:
            raise ProviderResponseError("Provider response contained no action text.", metadata)
        answer = extract_json_object(raw) if self.structured_mode == "prompt" else raw
        metadata["answer_text"] = _safe_raw(answer, key)
        return answer
