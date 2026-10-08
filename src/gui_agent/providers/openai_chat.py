"""OpenAI-compatible Chat Completions transport (vLLM, LM Studio, Gemini, OpenRouter, DeepSeek)."""

import os

from .http import (
    ACTION_NAME,
    DEFAULT_TIMEOUT,
    ProviderResponseError,
    _endpoint,
    _post_json,
    _safe_raw,
    cached_input_tokens,
    conversation,
    extract_json_object,
    refuse_echoed_key,
    schema_instruction,
)


class OpenAIChat:
    """OpenAI-compatible Chat Completions; the schema goes in response_format or in the prompt."""

    name = "openai_chat"

    def __init__(
        self,
        model,
        *,
        base_url,
        timeout=DEFAULT_TIMEOUT,
        api_key_env=None,
        allow_insecure_http=False,
        structured_mode="json_schema",
        max_output_tokens=8192,
        temperature=None,
    ):
        self.model, self.timeout, self.api_key_env, self.base_url = model, timeout, api_key_env, base_url
        if structured_mode not in {"json_schema", "json_object", "prompt"}:
            raise ValueError(f"Chat completions cannot use structured mode {structured_mode!r}.")
        self.structured_mode, self.max_output_tokens = structured_mode, max_output_tokens
        self.temperature = temperature
        self.url = _endpoint(
            base_url, "/chat/completions", keyed=bool(api_key_env), allow_insecure_http=allow_insecure_http
        )

    def preflight(self):
        """Run-record facts, no request: provider, model and whether the key variable is set."""
        return {
            "provider": self.name,
            "model": self.model,
            "api_key_configured": bool(os.environ.get(self.api_key_env)) if self.api_key_env else None,
            "inference_tested": False,
        }

    def complete(self, messages, schema, image_data_url, metadata):
        """One /chat/completions request; the contract and the metadata keys are in the package docstring.

        Reads choices[0].message.content. Only finish_reason "stop" is a complete reply: any other one
        (length, for example) is an incomplete reply, and a message ``refusal`` is its own error.
        """
        key = os.environ.get(self.api_key_env) if self.api_key_env else None
        if self.api_key_env and not key:
            raise ProviderResponseError(
                f"Provider API key is not configured: set {self.api_key_env} (in .env or the environment).",
                metadata,
            )
        system_text, turns = conversation(messages)
        if self.structured_mode != "json_schema":
            system_text += schema_instruction(schema)
        chat = [{"role": "system", "content": system_text}] + [{"role": r, "content": t} for r, t in turns]
        # The screenshot goes on the current (last) user turn only; earlier turns stay plain text, so the
        # prompt up to the current turn is the same on every request and the provider can cache it.
        user_content = [{"type": "text", "text": turns[-1][1]}]
        if image_data_url:
            user_content.append({"type": "image_url", "image_url": {"url": image_data_url}})
        chat[-1] = {"role": "user", "content": user_content}
        body = {
            "model": self.model,
            "messages": chat,
            "stream": False,
            # Chat Completions names the output cap max_tokens (OpenAI Responses: max_output_tokens).
            "max_tokens": self.max_output_tokens,
        }
        if self.structured_mode == "json_schema":
            # strict: the provider enforces the schema itself; the other modes only describe it in the prompt.
            body["response_format"] = {
                "type": "json_schema",
                "json_schema": {"name": ACTION_NAME, "strict": True, "schema": schema},
            }
        elif self.structured_mode == "json_object":
            body["response_format"] = {"type": "json_object"}
        if self.temperature is not None:
            body["temperature"] = self.temperature
        data = _post_json(
            self.url, body, api_key=key, timeout=self.timeout, metadata=metadata, key_env=self.api_key_env
        )
        metadata.update(
            response_id=_safe_raw(data.get("id"), key),
            actual_model=_safe_raw(data.get("model"), key),
            usage=_safe_raw(data.get("usage"), key),
            cached_input_tokens=cached_input_tokens(data.get("usage")),
        )
        choices = data.get("choices")
        choice = choices[0] if isinstance(choices, list) and choices and isinstance(choices[0], dict) else {}
        message = choice.get("message") if isinstance(choice.get("message"), dict) else {}
        raw = message.get("content")
        metadata.update(
            raw_output=_safe_raw(raw, key), finish_reason=_safe_raw(choice.get("finish_reason"), key)
        )
        if message.get("refusal"):
            metadata["refusal"] = _safe_raw(message["refusal"], key)
            raise ProviderResponseError("Provider refused the action request.", metadata)
        if choice.get("finish_reason") != "stop":
            raise ProviderResponseError("Provider response was incomplete or failed.", metadata)
        if not isinstance(raw, str) or not raw:
            raise ProviderResponseError("Provider response contained no action text.", metadata)
        refuse_echoed_key(raw, key, metadata)
        answer = raw if self.structured_mode == "json_schema" else extract_json_object(raw)
        metadata["answer_text"] = _safe_raw(answer, key)
        return answer
