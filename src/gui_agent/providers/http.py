"""Shared stdlib HTTP for provider transports: one request, no redirect, no retry, redacted errors."""

import ipaddress
import json
import re
import time
import unicodedata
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


# Stands in for a whole stored string that still held the key once its JSON escapes were decoded.
WITHHELD = "[WITHHELD: held the configured credential in escaped form]"
_JSON_ESCAPE = re.compile(r"\\u([0-9a-fA-F]{4})")
_SHORT_ESCAPE = re.compile(r'\\(["\\/bfnrt])')
_SHORT_DECODED = {'"': '"', "\\": "\\", "/": "/", "b": "\b", "f": "\f", "n": "\n", "r": "\r", "t": "\t"}


def _unescaped(text):
    """`text` with one level of JSON escapes decoded: a key written that way is readable to anyone.

    A key encoded further (escaped twice, base64) is not detected: only an endpoint that hides the
    key on purpose writes it so, and that endpoint already holds it.
    """
    text = _JSON_ESCAPE.sub(lambda match: chr(int(match.group(1), 16)), text)
    return _SHORT_ESCAPE.sub(lambda match: _SHORT_DECODED[match.group(1)], text)


def _holds_key(text, api_key):
    """Include the NFKD/ASCII conversion used by android_env.device_typed, not arbitrary decoders.

    A compatibility spelling (or non-ASCII characters interspersed in a key) can become the
    configured credential when AndroidWorld types it. Refuse before parsing an executable action.
    """
    return api_key in text or api_key in unicodedata.normalize("NFKD", text).encode("ascii", "ignore").decode(
        "ascii"
    )


def _safe_raw(value, api_key):
    """Retain response evidence without reproducing a configured credential.

    The key is replaced where it appears as is, in dictionary keys as well as values. A string that
    still holds it after JSON unescaping or the device's NFKD/ASCII normalization is withheld as a
    whole: encoded text cannot be redacted in place reliably. Other Unicode is kept unchanged.
    Two keys that become equal this way keep only the later value.
    """
    if isinstance(value, str):
        if not api_key:
            return value
        value = value.replace(api_key, "[REDACTED]")
        return WITHHELD if _holds_key(_unescaped(value), api_key) else value
    if isinstance(value, list):
        return [_safe_raw(item, api_key) for item in value]
    if isinstance(value, dict):
        return {_safe_raw(key, api_key): _safe_raw(item, api_key) for key, item in value.items()}
    return value


# Values that local servers document as "any key will do": vLLM's EMPTY, LM Studio's lm-studio,
# Ollama's ollama (on its OpenAI-compatible endpoint) and llama.cpp's sk-no-key-required. They are
# not secrets and occur in ordinary text, so only these exact values skip the echo refusal. Any other
# configured value counts as a credential, whatever its length.
PLACEHOLDER_KEYS = frozenset({"EMPTY", "lm-studio", "ollama", "sk-no-key-required"})


def _contains(value, needle):
    """True if `needle` occurs in any string of a decoded JSON value, keys included."""
    if isinstance(value, str):
        return _holds_key(value, needle)
    if isinstance(value, dict):
        return any(_contains(key, needle) or _contains(item, needle) for key, item in value.items())
    if isinstance(value, list):
        return any(_contains(item, needle) for item in value)
    return False


def refuse_echoed_key(raw, api_key, metadata):
    """Refuse a reply that holds the configured key, before anything is built from it.

    The stored evidence is redacted, but the action, the evidence register and their error messages
    are built from the reply itself: an echoed key could be typed into the device or quoted in a
    message. So the whole reply becomes a ProviderResponseError (an error step; nothing runs) and is
    never rewritten into a different action. JSON escapes are decoded first, so a key written as
    \\uXXXX escapes or converted by the device's NFKD/ASCII normalization is found too.
    The exact values in PLACEHOLDER_KEYS are exempt; stored evidence is
    still redacted for them too (_safe_raw).
    """
    if not api_key or api_key in PLACEHOLDER_KEYS or not isinstance(raw, str):
        return
    found = _holds_key(raw, api_key)
    if not found:
        try:
            found = _contains(json.loads(extract_json_object(raw)), api_key)
        except ValueError:  # no JSON in the reply: the parser will reject it without quoting it
            pass
    if found:
        raise ProviderResponseError(
            "Provider reply contains the configured credential; it was refused, not executed.", metadata
        )


def check_sendable_key(api_key, key_env, metadata):
    """Refuse a key with a line break or another control character, before any request is built.

    urllib and the SDK reject such a header with an error that quotes the whole header, key
    included, and that message would reach the trace. A key file often ends with a newline.
    """
    if api_key and not api_key.isprintable():
        raise ProviderResponseError(
            f"Provider API key in {key_env or 'the key variable'} contains a line break or another "
            "control character: remove it (a key file often ends with a newline).",
            metadata,
        )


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
    check_sendable_key(api_key, key_env, metadata)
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
            metadata["request_id"] = _safe_raw(str(request_id), api_key)[:200]  # redacted before the cut
        try:
            raw = exc.read(RAW_OUTPUT_LIMIT + 1)  # one byte past the cap, to tell whether the body was cut
            truncated = len(raw) > RAW_OUTPUT_LIMIT
            text = _safe_raw(raw[:RAW_OUTPUT_LIMIT].decode("utf-8", errors="replace"), api_key)
            metadata["raw_output"] = _drop_cut_key(text, api_key) if truncated else text
            metadata["raw_output_truncated"] = truncated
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


def _drop_cut_key(text, api_key):
    """Drop the start of a key that the cap cut off at the end of `text`: redaction finds whole keys only.

    The start may be written as JSON escapes (up to 6 characters per key character), and a cut escape
    can hide the character after it, so the tail is checked decoded and dropped generously.
    """
    if not api_key:
        return text
    text = re.sub(r"\\(u[0-9a-fA-F]{0,3})?$", "", text)  # an escape the cap cut in half
    plain = _unescaped(text)
    normalized = unicodedata.normalize("NFKD", plain).encode("ascii", "ignore").decode("ascii")
    for size in range(min(len(api_key) - 1, max(len(plain), len(normalized))), 0, -1):
        if plain.endswith(api_key[:size]) or normalized.endswith(api_key[:size]):
            return text[: max(0, len(text) - 6 * size)]
    return text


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
