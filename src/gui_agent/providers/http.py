"""Shared stdlib HTTP for provider transports: one request, no redirect, no retry, redacted errors."""

import ipaddress
import json
import time
import urllib.error
import urllib.parse
import urllib.request

# Seconds per network operation (connect, each socket read), not a total deadline: a slow
# reply that keeps trickling bytes can outlast it. Every transport defaults to this value.
DEFAULT_TIMEOUT = 60
# Name of the one forced action tool / JSON schema every transport asks the model to fill.
ACTION_NAME = "gui_action"


class ProviderResponseError(ValueError):
    """Safe message plus inspectable model evidence for the episode trace."""

    def __init__(self, message, metadata=None):
        super().__init__(message)
        self.metadata = metadata or {}


# Characters of a rejected reply body kept as evidence (an HTTP error body, or a reply that is not a
# JSON object): enough to diagnose, small enough for the trace.
RAW_OUTPUT_LIMIT = 4096


def _safe_raw(value, api_key):
    """Retain response evidence without reproducing a configured credential."""
    if isinstance(value, str):
        return value.replace(api_key, "[REDACTED]") if api_key else value
    if isinstance(value, list):
        return [_safe_raw(item, api_key) for item in value]
    if isinstance(value, dict):
        return {key: _safe_raw(item, api_key) for key, item in value.items()}
    return value


def failure_message(host, key_env, timeout, *, status=None, error=None):
    """What went wrong and the fix, from the status or exception type only (never a body or key)."""
    if status in (401, 403):
        fix = f"check {key_env}" if key_env else "the endpoint rejected the credential"
        return f"HTTP {status} from {host}: {fix}"
    if status in (400, 422):
        return f"HTTP {status}: the endpoint rejected the request (see metadata.raw_output)"
    if status == 404:
        return f"HTTP {status} from {host}: check --model and --base-url"
    if status == 429:
        return f"HTTP {status} from {host}: rate limited or out of credit"
    if status:
        return f"Provider request failed: HTTP {status} from {host} (see metadata.raw_output)"
    if isinstance(error, TimeoutError) or isinstance(getattr(error, "reason", None), TimeoutError):
        return f"Provider request timed out after {timeout:g} s: raise --request-timeout"
    return f"Provider request failed: transport error {type(error).__name__} (is {host} reachable?)"


def _endpoint(base_url, suffix, *, keyed=False, allow_insecure_http=False):
    """Check a provider base URL and return the endpoint URL: the base without a trailing slash + suffix.

    Raises ValueError unless base_url is an HTTP(S) URL with no embedded credentials, query or fragment.
    A keyed endpoint on plain HTTP is accepted only for a loopback host or with allow_insecure_http, so
    a key is never sent in clear text over the network by accident.
    """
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
    """Follow no redirect: urllib then raises the 3xx reply as an HTTPError, which _post_json records."""

    # A redirect could forward the Authorization header (the key) to another host.
    def redirect_request(self, request, fp, code, msg, headers, newurl):
        return None


def _open_no_redirect(request, timeout):
    """Send the request without following redirects. Tests patch this, so they never touch the network."""
    return urllib.request.build_opener(_NoRedirect()).open(request, timeout=timeout)


def _post_json(url, body, *, api_key, timeout, metadata, key_env=None):
    """POST ``body`` as JSON and return the reply as a dict.

    The key, if any, goes only in the Authorization header. Sets request_count and wall_seconds on
    ``metadata``. Every failure raises ProviderResponseError with ``metadata`` filled for that case: an
    HTTP error (http_status, redirect_blocked, request_id and a capped, redacted raw_output), a connection
    or timeout failure (transport_error_type), or a reply that is not a JSON object (a capped, redacted raw_output). The
    message comes from failure_message: the status or error type and the fix, never the key or a body.
    ``key_env`` only names the key variable in that message.
    """
    headers = {"Content-Type": "application/json"}
    if api_key:
        headers["Authorization"] = "Bearer " + api_key
    request = urllib.request.Request(
        url, data=json.dumps(body, ensure_ascii=False).encode("utf-8"), headers=headers, method="POST"
    )
    host = urllib.parse.urlsplit(url).hostname
    started = time.perf_counter()
    metadata["request_count"] = 1  # one decision = one request, recorded; there is no retry
    try:
        with _open_no_redirect(request, timeout) as response:
            payload = response.read()
    except urllib.error.HTTPError as exc:
        metadata["wall_seconds"] = time.perf_counter() - started
        metadata["http_status"] = exc.code
        # A 3xx arrives here because _NoRedirect declined to follow it.
        metadata["redirect_blocked"] = 300 <= exc.code < 400
        request_id = (
            (exc.headers.get("x-request-id") or exc.headers.get("openai-request-id")) if exc.headers else None
        )
        if request_id:
            metadata["request_id"] = _safe_raw(str(request_id)[:200], api_key)
        try:
            raw = exc.read(RAW_OUTPUT_LIMIT + 1)  # one byte past the cap, to tell whether the body was cut
            metadata["raw_output"] = _safe_raw(
                raw[:RAW_OUTPUT_LIMIT].decode("utf-8", errors="replace"), api_key
            )
            metadata["raw_output_truncated"] = len(raw) > RAW_OUTPUT_LIMIT
        except (OSError, ValueError):
            metadata["raw_output"] = None
        exc.close()
        raise ProviderResponseError(
            failure_message(host, key_env, timeout, status=exc.code), metadata
        ) from None
    except (urllib.error.URLError, TimeoutError, OSError) as exc:  # after HTTPError, which is a URLError
        metadata["wall_seconds"] = time.perf_counter() - started
        metadata["transport_error_type"] = type(exc).__name__
        raise ProviderResponseError(failure_message(host, key_env, timeout, error=exc), metadata) from None
    metadata["wall_seconds"] = time.perf_counter() - started
    try:
        data = json.loads(payload)
    except (UnicodeDecodeError, json.JSONDecodeError):
        _keep_rejected_body(metadata, payload, api_key)
        raise ProviderResponseError("Provider returned non-JSON HTTP content.", metadata) from None
    if not isinstance(data, dict):
        _keep_rejected_body(metadata, payload, api_key)
        raise ProviderResponseError("Provider returned a non-object HTTP response.", metadata)
    return data


def _keep_rejected_body(metadata, payload, api_key):
    """Keep a reply that is not a JSON object as text, capped like an error body.

    Redacted before it is cut, so a key that straddles the cut cannot leave a readable prefix.
    """
    text = _safe_raw(payload.decode("utf-8", errors="replace"), api_key)
    metadata["raw_output"] = text[:RAW_OUTPUT_LIMIT]
    metadata["raw_output_truncated"] = len(text) > RAW_OUTPUT_LIMIT


def schema_instruction(schema):
    """Prompt text for transports that cannot enforce the schema themselves."""
    return (
        "\n\nReply with exactly one JSON object and no other text. It must validate against this "
        "JSON Schema:\n" + json.dumps(schema, ensure_ascii=False)
    )


def extract_json_object(text):
    """Return the outermost {...} span of a reply (drops prose and ``` fences); unchanged if none."""
    start, end = text.find("{"), text.rfind("}")
    return text[start : end + 1] if 0 <= start < end else text


def conversation(messages):
    """Split the contract's messages into the system text and the turns after it, as (role, text) pairs.

    The turns alternate user and assistant and end with the current user turn, which is the one a
    transport attaches the screenshot to.
    """
    if not messages or messages[0].get("role") != "system":
        raise ValueError("Messages must start with the system message.")
    turns = [(message["role"], message["content"]) for message in messages[1:]]
    if not turns or turns[-1][0] != "user" or any(role not in {"user", "assistant"} for role, _ in turns):
        raise ValueError(
            "Messages after the system message must be user and assistant turns ending with user."
        )
    return messages[0]["content"], turns


def cached_input_tokens(usage):
    """Prompt tokens the provider served from its cache, under one name for every transport, or None.

    Anthropic: cache_read_input_tokens. OpenAI Responses: input_tokens_details.cached_tokens. OpenAI-style
    chat (OpenAI, OpenRouter, Gemini, vLLM): prompt_tokens_details.cached_tokens. DeepSeek:
    prompt_cache_hit_tokens. None when the reply names none of them, which is not the same as 0.
    """
    if not isinstance(usage, dict):
        return None
    for details, key in (
        (usage, "cache_read_input_tokens"),
        (usage.get("input_tokens_details"), "cached_tokens"),
        (usage.get("prompt_tokens_details"), "cached_tokens"),
        (usage, "prompt_cache_hit_tokens"),
    ):
        if isinstance(details, dict) and type(details.get(key)) is int:
            return details[key]
    return None
