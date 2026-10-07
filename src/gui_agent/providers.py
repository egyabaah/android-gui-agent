"""One-request model transports. No SDK, implicit retry, or provider fallback."""

import ipaddress
import json
import os
import time
import urllib.error
import urllib.parse
import urllib.request


class ProviderResponseError(ValueError):
    """Safe message plus inspectable model evidence for the episode trace."""

    def __init__(self, message, metadata=None):
        super().__init__(message)
        self.metadata = metadata or {}


def _safe_raw(value, api_key):
    """Retain response evidence without reproducing a configured credential."""
    if isinstance(value, str):
        return value.replace(api_key, "[REDACTED]") if api_key else value
    if isinstance(value, list):
        return [_safe_raw(item, api_key) for item in value]
    if isinstance(value, dict):
        return {key: _safe_raw(item, api_key) for key, item in value.items()}
    return value


def _endpoint(base_url, suffix, *, keyed=False, allow_insecure_http=False):
    parsed = urllib.parse.urlsplit(base_url)
    if (
        parsed.scheme not in {"http", "https"}
        or not parsed.netloc
        or parsed.username
        or parsed.password
        or not parsed.hostname
    ):
        raise ValueError("Provider URL must be an HTTP(S) origin without embedded credentials.")
    if parsed.query or parsed.fragment:
        raise ValueError("Provider URL may not contain a query or fragment.")
    if keyed and parsed.scheme == "http" and not allow_insecure_http:
        host = parsed.hostname.casefold()
        try:
            loopback = ipaddress.ip_address(host).is_loopback
        except ValueError:
            loopback = host == "localhost"
        if not loopback:
            raise ValueError("Keyed HTTP requires loopback or explicit allow_insecure_http=True.")
    return base_url.rstrip("/") + suffix


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, request, fp, code, msg, headers, newurl):
        return None


def _open_no_redirect(request, timeout):
    return urllib.request.build_opener(_NoRedirect()).open(request, timeout=timeout)


def _post_json(url, body, *, api_key, timeout, metadata):
    headers = {"Content-Type": "application/json"}
    if api_key:
        headers["Authorization"] = "Bearer " + api_key
    request = urllib.request.Request(
        url, data=json.dumps(body, ensure_ascii=False).encode("utf-8"), headers=headers, method="POST"
    )
    started = time.perf_counter()
    metadata["request_count"] = 1
    try:
        with _open_no_redirect(request, timeout) as response:
            payload = response.read()
    except urllib.error.HTTPError as exc:
        metadata["wall_seconds"] = time.perf_counter() - started
        metadata["http_status"] = exc.code
        metadata["redirect_blocked"] = 300 <= exc.code < 400
        request_id = (
            (exc.headers.get("x-request-id") or exc.headers.get("openai-request-id")) if exc.headers else None
        )
        if request_id:
            metadata["request_id"] = _safe_raw(str(request_id)[:200], api_key)
        try:
            raw = exc.read(4097)
            metadata["raw_output"] = _safe_raw(raw[:4096].decode("utf-8", errors="replace"), api_key)
            metadata["raw_output_truncated"] = len(raw) > 4096
        except (OSError, ValueError):
            metadata["raw_output"] = None
        exc.close()
        raise ProviderResponseError(
            "Provider HTTP request failed; inspect status in metadata.", metadata
        ) from None
    except (urllib.error.URLError, TimeoutError, OSError) as exc:
        metadata["wall_seconds"] = time.perf_counter() - started
        metadata["transport_error_type"] = type(exc).__name__
        raise ProviderResponseError("Provider transport failed or timed out.", metadata) from None
    metadata["wall_seconds"] = time.perf_counter() - started
    try:
        data = json.loads(payload)
    except (UnicodeDecodeError, json.JSONDecodeError):
        metadata["raw_output"] = _safe_raw(payload.decode("utf-8", errors="replace"), api_key)
        raise ProviderResponseError("Provider returned non-JSON HTTP content.", metadata) from None
    if not isinstance(data, dict):
        metadata["raw_output"] = _safe_raw(data, api_key)
        raise ProviderResponseError("Provider returned a non-object HTTP response.", metadata)
    return data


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
    ):
        self.model, self.timeout, self.api_key_env, self.base_url = model, timeout, api_key_env, base_url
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
            "max_output_tokens": 4096,
        }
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


class CompatibleChat:
    name = "compatible"

    def __init__(self, model, *, base_url, timeout=30, api_key_env=None, allow_insecure_http=False):
        self.model, self.timeout, self.api_key_env, self.base_url = model, timeout, api_key_env, base_url
        self.url = _endpoint(
            base_url, "/chat/completions", keyed=bool(api_key_env), allow_insecure_http=allow_insecure_http
        )

    def preflight(self):
        return {
            "provider": self.name,
            "model": self.model,
            "api_key_configured": bool(os.environ.get(self.api_key_env)) if self.api_key_env else None,
            "inference_tested": False,
        }

    def complete(self, messages, schema, image_data_url, metadata):
        key = os.environ.get(self.api_key_env) if self.api_key_env else None
        if self.api_key_env and not key:
            raise ProviderResponseError("Provider API key is not configured.", metadata)
        user_content = [{"type": "text", "text": messages[1]["content"]}]
        if image_data_url:
            user_content.append({"type": "image_url", "image_url": {"url": image_data_url}})
        body = {
            "model": self.model,
            "messages": [messages[0], {"role": "user", "content": user_content}],
            "stream": False,
            "response_format": {
                "type": "json_schema",
                "json_schema": {"name": "gui_action", "strict": True, "schema": schema},
            },
        }
        data = _post_json(self.url, body, api_key=key, timeout=self.timeout, metadata=metadata)
        metadata.update(response_id=data.get("id"), actual_model=data.get("model"), usage=data.get("usage"))
        choices = data.get("choices")
        choice = choices[0] if isinstance(choices, list) and choices and isinstance(choices[0], dict) else {}
        message = choice.get("message") if isinstance(choice.get("message"), dict) else {}
        raw = message.get("content")
        metadata.update(raw_output=_safe_raw(raw, key), finish_reason=choice.get("finish_reason"))
        if message.get("refusal"):
            metadata["refusal"] = _safe_raw(message["refusal"], key)
            raise ProviderResponseError("Provider refused the action request.", metadata)
        if choice.get("finish_reason") != "stop":
            raise ProviderResponseError("Provider response was incomplete or failed.", metadata)
        if not isinstance(raw, str) or not raw:
            raise ProviderResponseError("Provider response contained no action text.", metadata)
        return raw


class NativeOllama:
    name = "ollama"

    def __init__(self, model, *, timeout=30, base_url="http://localhost:11434"):
        self.model, self.timeout, self.base_url = model, timeout, base_url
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
            "options": {"temperature": 0, "num_predict": 1200},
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
