"""Named provider presets: which transport, endpoint, key variable and structured-output mode to use.

Every value can be overridden on the command line; the resolved values are frozen into each run.
"""

from dataclasses import dataclass

# The project model (chosen 7 Oct 2026): the default wherever a provider or model is not given.
PROJECT_PROVIDER = "anthropic"
PROJECT_MODEL = "claude-haiku-5-5"

# json_schema: provider-enforced schema. json_object: JSON mode plus the schema in the prompt.
# prompt: schema in the prompt only. tool: one forced tool call (Anthropic-compatible endpoints).
STRUCTURED_MODES = ("json_schema", "json_object", "prompt", "tool")
# The structured modes each transport can honor; the first one is its strongest.
TRANSPORT_MODES = {
    "openai_responses": ("json_schema",),
    "openai_chat": ("json_schema", "json_object", "prompt"),
    "anthropic_messages": ("json_schema", "tool", "prompt"),
    "ollama_native": ("json_schema",),
}
PROTOCOLS = tuple(TRANSPORT_MODES)


@dataclass(frozen=True)
class Preset:
    """Defaults for one provider name: transport, endpoint, key variable, structured mode, image input."""

    protocol: str
    base_url: str | None  # None: --base-url is required
    key_env: str | None  # None: the endpoint takes no key
    structured_mode: str = "json_schema"
    images: bool = True  # False: the model takes no screenshot, so only the accessibility tree is sent
    # True: the transport marks the stable prompt prefix for caching (Anthropic needs explicit marks;
    # other providers cache a repeated prefix on their own). Only for endpoints known to accept the marks;
    # a --base-url override keeps the preset's marks, so it must point at the same API.
    prompt_cache: bool = False


PRESETS = {
    "openai": Preset("openai_responses", "https://api.openai.com/v1", "OPENAI_API_KEY"),
    "anthropic": Preset(
        "anthropic_messages", "https://api.anthropic.com", "ANTHROPIC_API_KEY", prompt_cache=True
    ),
    "gemini": Preset(
        "openai_chat", "https://generativelanguage.googleapis.com/v1beta/openai", "GEMINI_API_KEY"
    ),
    "openrouter": Preset("openai_chat", "https://openrouter.ai/api/v1", "OPENROUTER_API_KEY"),
    "deepseek": Preset(
        "openai_chat", "https://api.deepseek.com", "DEEPSEEK_API_KEY", "json_object", images=False
    ),
    "opencode": Preset("anthropic_messages", "https://opencode.ai/zen/go", "OPENCODE_API_KEY", "tool"),
    "vllm": Preset("openai_chat", "http://localhost:8000/v1", None),
    "lmstudio": Preset("openai_chat", "http://localhost:1234/v1", None),
    "ollama": Preset("ollama_native", "http://localhost:11434", None),
    "openai-compatible": Preset("openai_chat", None, None),
    "anthropic-compatible": Preset("anthropic_messages", None, None, "tool"),
}


def resolve(provider, *, base_url=None, api_key_env=None, structured_mode=None, text_only=False):
    """Fill unset options from the preset; explicit values win.

    Returns protocol, base_url, api_key_env, structured_mode and text_only (no screenshot). Raises
    ValueError for an unknown provider, a missing base URL, or a structured mode its transport cannot
    honor.
    """
    if provider not in PRESETS:
        raise ValueError(f"Unknown provider {provider!r}; choose one of {sorted(PRESETS)}.")
    preset = PRESETS[provider]
    base_url = base_url or preset.base_url
    if not base_url:
        raise ValueError(f"Provider {provider} needs --base-url.")
    structured_mode = structured_mode or preset.structured_mode
    modes = TRANSPORT_MODES[preset.protocol]
    if structured_mode not in modes:
        raise ValueError(
            f"Provider {provider} cannot use structured mode {structured_mode!r}; choose one of {list(modes)}."
        )
    return {
        "base_url": base_url,
        "api_key_env": api_key_env or preset.key_env,
        "structured_mode": structured_mode,
        "text_only": text_only or not preset.images,
        "protocol": preset.protocol,
    }
