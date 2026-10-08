"""Model transports behind one contract: complete(messages, schema, image, metadata) -> raw JSON text.

Every transport sends exactly one request per call: no hidden retry, no fallback model.

complete() contract (policy.py is the only caller):

- In: ``messages`` is the system message, then user and assistant turns that alternate and end with
  the current user turn, each a dict with a string ``content`` (http.conversation splits them). Earlier
  turns are the transcript of the episode (policy.transcript_messages) and repeat byte for byte on later
  requests, so a provider can cache them; ``image`` goes on the current turn only. ``schema`` is the
  action's JSON Schema; ``image`` is a ``data:image/...;base64,`` URL or None.
- Out: the reply as JSON text for one action. Transports do not validate it (policy.py does); in the
  ``json_object`` and ``prompt`` modes they first cut it to its outermost ``{...}``.
- Failure: a missing key or one with a control character (http.check_sendable_key), an HTTP or
  transport error, a refusal, an unfinished reply, an empty reply or a reply that contains the key
  (http.refuse_echoed_key; only the exact values in http.PLACEHOLDER_KEYS are exempt) raises
  ProviderResponseError. Its message never holds the key or a response body; the evidence gathered
  so far is on ``exc.metadata``.
- ``metadata`` is filled in place, and agent.py stores it as the step's ``model`` trace field, also
  after a failure. policy.py pre-sets request_count to 0 and actual_model, response_id, usage,
  wall_seconds and raw_output to None. Text from a keyed endpoint is stored with the key redacted,
  in property names as well as values; a string that holds it only in JSON escapes is withheld
  whole (http.WITHHELD).
  The keys:
  - ``request_count`` (1 once a request was sent; counted against the model-request budget) and
    ``wall_seconds`` (how long that request took).
  - once a reply arrives, even if it is then rejected: ``actual_model`` (what the endpoint says it
    served; policy.py checks it), ``response_id``, ``usage`` (token counts under the provider's own
    names), ``answer_text`` (set only when complete() returns: the returned text, redacted like
    raw_output; the policy may still reject it, and replays it in later turns), ``cached_input_tokens`` (prompt tokens served from the provider's cache, one name for all;
    None when the provider does not say), ``raw_output`` (the reply text before any cutting) and the
    provider's end-of-reply field:
    ``finish_reason`` (chat, Ollama), ``stop_reason`` (Anthropic), ``response_status`` and
    ``incomplete_details`` (OpenAI Responses). A refusal adds ``refusal`` (chat) or ``stop_details``
    (Anthropic); an Anthropic tool-mode reply that calls another tool, or the action tool more than
    once, adds ``tool_call_names``.
  - after an HTTP error: ``http_status``, ``redirect_blocked`` (a 3xx that was refused),
    ``request_id``, ``raw_output`` (the error body, capped at 4096) and ``raw_output_truncated``.
    A reply that is not a JSON object is kept the same way: capped text plus ``raw_output_truncated``.
  - after a connection or timeout failure: ``transport_error_type`` (stdlib transports) or
    ``error_type`` (Anthropic SDK: any SDK exception, HTTP errors included).

preflight() returns the run-record facts (provider, model, api_key_configured, inference_tested)
without a request. ``api_key_configured`` is None, or absent, when the endpoint takes no key; runner.py
refuses to start on False. ``inference_tested`` is always False: only ``doctor --probe`` sends a real
request.
"""

from .anthropic_messages import AnthropicMessages
from .http import ProviderResponseError
from .ollama_native import OllamaNative
from .openai_chat import OpenAIChat
from .openai_responses import OpenAIResponses
from .presets import PRESETS, resolve

__all__ = [
    "PRESETS",
    "AnthropicMessages",
    "OllamaNative",
    "OpenAIChat",
    "OpenAIResponses",
    "ProviderResponseError",
    "build_backend",
]


def build_backend(
    provider,
    model,
    *,
    timeout,
    base_url=None,
    api_key_env=None,
    allow_insecure_http=False,
    structured_mode=None,
    reasoning_effort=None,
    max_output_tokens=8192,
    temperature=None,
):
    """Construct the transport a preset names; nothing is sent until complete()."""
    resolved = resolve(provider, base_url=base_url, api_key_env=api_key_env, structured_mode=structured_mode)
    protocol, base_url, api_key_env = resolved["protocol"], resolved["base_url"], resolved["api_key_env"]
    # Reject options a transport would drop, so the frozen configuration never overstates a run.
    if reasoning_effort and protocol not in {"openai_responses", "anthropic_messages"}:
        raise ValueError(f"Provider {provider} has no reasoning-effort setting; remove --reasoning-effort.")
    if temperature is not None and protocol == "openai_responses":
        raise ValueError(f"Provider {provider} does not take a temperature; remove --temperature.")
    if api_key_env and protocol == "ollama_native":
        raise ValueError(
            f"Provider {provider} sends no key; remove --api-key-env, or use openai-compatible with "
            "--base-url for a keyed endpoint."
        )
    common = {"timeout": timeout, "base_url": base_url, "max_output_tokens": max_output_tokens}
    keyed = {**common, "api_key_env": api_key_env, "allow_insecure_http": allow_insecure_http}
    mode = resolved["structured_mode"]
    if protocol == "openai_responses":
        return OpenAIResponses(model, **keyed, reasoning_effort=reasoning_effort)
    if protocol == "openai_chat":
        return OpenAIChat(model, **keyed, structured_mode=mode, temperature=temperature)
    if protocol == "anthropic_messages":
        return AnthropicMessages(
            model,
            **keyed,
            structured_mode=mode,
            reasoning_effort=reasoning_effort,
            temperature=temperature,
            prompt_cache=PRESETS[provider].prompt_cache,
        )
    if protocol == "ollama_native":
        return OllamaNative(model, **common, temperature=temperature)
    raise ValueError(f"Provider {provider} uses the {protocol} transport, which is not available.")
