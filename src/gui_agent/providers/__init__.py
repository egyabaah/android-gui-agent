"""Model transports behind one contract: complete(messages, schema, image, metadata) -> raw JSON text.

Every transport sends exactly one request per call: no hidden retry, no fallback model.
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
    if protocol == "openai_responses":
        return OpenAIResponses(
            model,
            timeout=timeout,
            api_key_env=api_key_env,
            base_url=base_url,
            allow_insecure_http=allow_insecure_http,
            reasoning_effort=reasoning_effort,
            max_output_tokens=max_output_tokens,
        )
    if protocol == "openai_chat":
        return OpenAIChat(
            model,
            timeout=timeout,
            base_url=base_url,
            api_key_env=api_key_env,
            allow_insecure_http=allow_insecure_http,
            structured_mode=resolved["structured_mode"],
            max_output_tokens=max_output_tokens,
            temperature=temperature,
        )
    if protocol == "anthropic_messages":
        return AnthropicMessages(
            model,
            timeout=timeout,
            base_url=base_url,
            api_key_env=api_key_env,
            allow_insecure_http=allow_insecure_http,
            structured_mode=resolved["structured_mode"],
            reasoning_effort=reasoning_effort,
            max_output_tokens=max_output_tokens,
            temperature=temperature,
        )
    if protocol == "ollama_native":
        return OllamaNative(
            model,
            timeout=timeout,
            base_url=base_url,
            max_output_tokens=max_output_tokens,
            temperature=temperature,
        )
    raise ValueError(f"Provider {provider} uses the {protocol} transport, which is not available.")
