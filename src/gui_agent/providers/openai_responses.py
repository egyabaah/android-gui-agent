"""OpenAI Responses API transport (strict JSON schema, store=false)."""

import os

from .http import ProviderResponseError, _endpoint, _post_json, _safe_raw


def _openai_content(messages, image_data_url):
    content = [{"type": "input_text", "text": messages[1]["content"]}]
    if image_data_url:
        content.append({"type": "input_image", "image_url": image_data_url})
    return [{"role": "user", "content": content}]


class OpenAIResponses:
    name = "openai"

    def __init__(
        self,
        model,
        *,
        timeout=30,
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
        return {
            "provider": self.name,
            "model": self.model,
            "api_key_configured": bool(os.environ.get(self.api_key_env)),
            "inference_tested": False,
        }

    def complete(self, messages, schema, image_data_url, metadata):
        key = os.environ.get(self.api_key_env)
        if not key:
            raise ProviderResponseError("Provider API key is not configured.", metadata)
        body = {
            "model": self.model,
            "instructions": messages[0]["content"],
            "input": _openai_content(messages, image_data_url),
            "text": {
                "format": {"type": "json_schema", "name": "gui_action", "strict": True, "schema": schema}
            },
            "store": False,
            "tools": [],
            "max_output_tokens": self.max_output_tokens,
        }
        if self.reasoning_effort:
            body["reasoning"] = {"effort": self.reasoning_effort}
        data = _post_json(self.url, body, api_key=key, timeout=self.timeout, metadata=metadata)
        metadata.update(response_id=data.get("id"), actual_model=data.get("model"), usage=data.get("usage"))
        chunks, refusals = [], []
        for item in data.get("output", []):
            if not isinstance(item, dict):
                continue
            for content in item.get("content", []):
                if not isinstance(content, dict):
                    continue
                if content.get("type") == "output_text" and isinstance(content.get("text"), str):
                    chunks.append(content["text"])
                elif content.get("type") == "refusal":
                    refusals.append(content.get("refusal", ""))
        raw = "".join(chunks)
        metadata["raw_output"] = _safe_raw(raw if raw else refusals or data.get("output"), key)
        metadata["response_status"] = data.get("status")
        metadata["incomplete_details"] = data.get("incomplete_details")
        if data.get("status") != "completed":
            raise ProviderResponseError("Provider response was incomplete or failed.", metadata)
        if refusals:
            raise ProviderResponseError("Provider refused the action request.", metadata)
        if not raw:
            raise ProviderResponseError("Provider response contained no action text.", metadata)
        return raw
