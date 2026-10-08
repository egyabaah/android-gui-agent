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
    # A redirect could forward the Authorization header (the key) to another host.
    def redirect_request(self, request, fp, code, msg, headers, newurl):
        return None


def _open_no_redirect(request, timeout):
    return urllib.request.build_opener(_NoRedirect()).open(request, timeout=timeout)


def _post_json(url, body, *, api_key, timeout, metadata, key_env=None):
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
            failure_message(host, key_env, timeout, status=exc.code), metadata
        ) from None
    except (urllib.error.URLError, TimeoutError, OSError) as exc:
        metadata["wall_seconds"] = time.perf_counter() - started
        metadata["transport_error_type"] = type(exc).__name__
        raise ProviderResponseError(failure_message(host, key_env, timeout, error=exc), metadata) from None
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
