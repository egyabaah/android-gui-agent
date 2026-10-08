"""OpenAI Responses API transport (strict JSON schema, store=false)."""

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
    refuse_echoed_key,
)


def _openai_content(messages, image_data_url):
    """The Responses ``input``: the turns after the system message, the screenshot after the last one.

    The system message is not part of ``input``; complete() sends it as ``instructions``. Earlier
    answers go back as assistant messages with their text as plain content.
    """
    _, turns = conversation(messages)
    items = []
    for role, text in turns[:-1]:
        items.append(
            {"role": "user", "content": [{"type": "input_text", "text": text}]}
            if role == "user"
            else {"role": "assistant", "content": text}
        )
    content = [{"type": "input_text", "text": turns[-1][1]}]
    if image_data_url:
        content.append({"type": "input_image", "image_url": image_data_url})
    return items + [{"role": "user", "content": content}]


class OpenAIResponses:
    """OpenAI Responses API with a strict JSON-schema output format; keyed, and nothing stored server-side."""

    name = "openai"

    def __init__(
        self,
        model,
        *,
        timeout=DEFAULT_TIMEOUT,
        api_key_env="OPENAI_API_KEY",
        base_url="https://api.openai.com/v1",
        allow_insecure_http=False,
        reasoning_effort=None,
        max_output_tokens=8192,
    ):
        self.model, self.timeout, self.api_key_env, self.base_url = model, timeout, api_key_env, base_url
        self.reasoning_effort, self.max_output_tokens = reasoning_effort, max_output_tokens
        self.url = _endpoint(base_url, "/responses", keyed=True, allow_insecure_http=allow_insecure_http)

    def preflight(self):
        """Run-record facts, no request: provider, model and whether the key variable is set."""
        return {
            "provider": self.name,
            "model": self.model,
            "api_key_configured": bool(os.environ.get(self.api_key_env)),
            "inference_tested": False,
        }

    def complete(self, messages, schema, image_data_url, metadata):
        """One /responses request; the contract and the metadata keys are in the package docstring.

        The action is every ``output_text`` part joined. A complete reply needs status "completed"; a
        ``refusal`` part and an empty reply are their own errors. ``raw_output`` is the text, else the
        refusals, else the raw output items, so a failed reply still leaves evidence.
        """
        key = os.environ.get(self.api_key_env)
        if not key:
            raise ProviderResponseError(
                f"Provider API key is not configured: set {self.api_key_env} (in .env or the environment).",
                metadata,
            )
        body = {
            "model": self.model,
            "instructions": messages[0]["content"],
            "input": _openai_content(messages, image_data_url),
            "text": {
                # strict: the provider enforces the schema itself instead of treating it as a hint.
                "format": {"type": "json_schema", "name": ACTION_NAME, "strict": True, "schema": schema}
            },
            # No stored conversation and no server-side tools: every step sends its whole context, and
            # the only output is the JSON action.
            "store": False,
            "tools": [],
            # The same name as our option; Chat Completions and Anthropic call it max_tokens.
            "max_output_tokens": self.max_output_tokens,
        }
        if self.reasoning_effort:
            body["reasoning"] = {"effort": self.reasoning_effort}
        data = _post_json(
            self.url, body, api_key=key, timeout=self.timeout, metadata=metadata, key_env=self.api_key_env
        )
        metadata.update(
            response_id=_safe_raw(data.get("id"), key),
            actual_model=_safe_raw(data.get("model"), key),
            usage=_safe_raw(data.get("usage"), key),
            # OpenAI caches a repeated prompt prefix on its own; this says how much of it was reused.
            cached_input_tokens=cached_input_tokens(data.get("usage")),
        )
        chunks, refusals = [], []
        # `or []`: a provider may send an explicit null, which .get(key, []) would pass through.
        output = data.get("output") or []
        for item in output if isinstance(output, list) else []:
            if not isinstance(item, dict):
                continue
            contents = item.get("content") or []
            for content in contents if isinstance(contents, list) else []:
                if not isinstance(content, dict):
                    continue
                if content.get("type") == "output_text" and isinstance(content.get("text"), str):
                    chunks.append(content["text"])
                elif content.get("type") == "refusal":
                    refusals.append(content.get("refusal", ""))
        raw = "".join(chunks)
        metadata["raw_output"] = _safe_raw(raw if raw else refusals or data.get("output"), key)
        metadata["response_status"] = _safe_raw(data.get("status"), key)
        metadata["incomplete_details"] = _safe_raw(data.get("incomplete_details"), key)
        if data.get("status") != "completed":
            raise ProviderResponseError("Provider response was incomplete or failed.", metadata)
        if refusals:
            raise ProviderResponseError("Provider refused the action request.", metadata)
        if not raw:
            raise ProviderResponseError("Provider response contained no action text.", metadata)
        refuse_echoed_key(raw, key, metadata)
        metadata["answer_text"] = _safe_raw(raw, key)
        return raw
