# Model providers

`--provider` picks a preset: an API protocol, a default endpoint, a key variable and a
structured-output mode. Flags override any of these. All resolved values are frozen into every
run's configuration, together with the exact model ID.

| `--provider` | Protocol | Default `--base-url` | Key variable | Default mode |
| --- | --- | --- | --- | --- |
| `openai` | OpenAI Responses | `https://api.openai.com/v1` | `OPENAI_API_KEY` | `json_schema` |
| `anthropic` | Anthropic Messages (SDK) | `https://api.anthropic.com` | `ANTHROPIC_API_KEY` | `json_schema` |
| `gemini` | OpenAI-compatible chat | `https://generativelanguage.googleapis.com/v1beta/openai` | `GEMINI_API_KEY` | `json_schema` |
| `openrouter` | OpenAI-compatible chat | `https://openrouter.ai/api/v1` | `OPENROUTER_API_KEY` | `json_schema` |
| `deepseek` | OpenAI-compatible chat, text only | `https://api.deepseek.com` | `DEEPSEEK_API_KEY` | `json_object` |
| `opencode` | Anthropic Messages (SDK) | `https://opencode.ai/zen/go` | `OPENCODE_API_KEY` | `tool` |
| `vllm` | OpenAI-compatible chat | `http://localhost:8000/v1` | none | `json_schema` |
| `lmstudio` | OpenAI-compatible chat | `http://localhost:1234/v1` | none | `json_schema` |
| `ollama` | Ollama native `/api/chat` | `http://localhost:11434` | none | `json_schema` |
| `openai-compatible` | OpenAI-compatible chat | required | `--api-key-env` if any | `json_schema` |
| `anthropic-compatible` | Anthropic Messages (SDK) | required (no `/v1`) | `--api-key-env` if any | `tool` |

`GUI_AGENT_PROVIDER`, `GUI_AGENT_MODEL` and `GUI_AGENT_BASE_URL` (in the environment or `.env`)
set the defaults for `--provider`, `--model` and `--base-url`.

## Examples

```bash
gui-agent doctor --probe --provider openai     --model gpt-6.1-sol
gui-agent doctor --probe --provider anthropic  --model claude-opus-5-5 --reasoning-effort low
gui-agent doctor --probe --provider gemini     --model gemini-3.8-flash
gui-agent doctor --probe --provider openrouter --model openai/gpt-6.1-sol
gui-agent doctor --probe --provider deepseek   --model deepseek-chat
gui-agent doctor --probe --provider opencode   --model kimi-k3
gui-agent doctor --probe --provider vllm       --model qwen3.8-27b --base-url http://192.168.0.122:8000/v1
gui-agent doctor --probe --provider ollama     --model <name from `ollama list`>
```

Model IDs change. Use the exact ID from your provider's model list; the names above are the
ones we tried. The `vllm` line is HyperQwen, a Qwen3.8-27B (W4A16) server on our LAN. It is
reachable from the LAN only.

## Structured output

The model must answer with one JSON action that matches the schema. The schema has 10 action
types; `complete` and `infeasible` finish the episode. Python validates every action again
before anything touches the emulator. How the schema reaches the model:

| `--structured-mode` | Meaning | Available on |
| --- | --- | --- |
| `json_schema` | the provider enforces the schema | OpenAI Responses, chat, Anthropic, Ollama |
| `json_object` | JSON mode, plus the schema in the prompt | chat |
| `prompt` | the schema in the prompt only; the outermost `{...}` of the reply is used | chat, Anthropic |
| `tool` | one forced tool call whose input is the action | Anthropic and compatible gateways |

Modes and options that a transport would silently drop are rejected before anything runs. For
example, `--temperature` on the OpenAI Responses API is rejected, as is `--reasoning-effort`
on chat or Ollama. If an endpoint rejects the schema (HTTP 400), `doctor --probe` suggests the
next mode to try.

## Other flags

| Flag | Default | Notes |
| --- | --- | --- |
| `--reasoning-effort` | provider default | OpenAI `reasoning.effort`; Anthropic `output_config.effort` (`low` … `max`) |
| `--temperature` | provider default | chat, Ollama, Anthropic; Ollama defaults to 0 |
| `--max-output-tokens` | 8192 | thinking models need room before the JSON |
| `--request-timeout` | 60 s | one request; a timeout is an agent error, not a retry |
| `--text-only` | off | no screenshot, accessibility tree only (DeepSeek preset sets it) |
| `--expected-returned-model` | none | see identity below |
| `--allow-insecure-http` | off | needed to send a key over plain HTTP to a non-loopback host |

## Guarantees (all transports)

- **One request per decision.** There are no client retries (the Anthropic SDK is built with
  `max_retries=0`), no redirects and no fallback model. A failure becomes a recorded agent
  error, with its HTTP status, request ID and a bounded, redacted copy of the response.
- **Only the configured key is sent.** The key variable is read at request time and redacted
  from every recorded field. For Anthropic-compatible endpoints the SDK is given an explicit
  key, or none, so it never picks up `ANTHROPIC_*` credentials from the environment or profile
  files.
- **The model identity is checked on every response.** The returned model must be one of:
  - exactly the requested ID;
  - a dated snapshot of it, e.g. `gpt-5-mini` → `gpt-5-mini-2025-08-07`;
  - the ID declared with `--expected-returned-model`.

  Anything else stops the episode as a provider error. Each step records which rule matched
  (`identity_match`).

## Smoke matrix

Run the probe once per candidate. Each run saves its evidence as
`runs/doctor/probe-<provider>-<time>.json` (gitignored): the request configuration, latency,
returned model, usage and the raw reply. The results go into
`docs/model-card.md` once the model is chosen. The procedure is in [evaluation.md](evaluation.md#model-choice).
