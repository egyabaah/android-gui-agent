# Model providers

The project model is Claude Haiku 5.5: `--provider anthropic --model claude-haiku-5-5`, the
CLI default. The other presets stay available for comparison.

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
| `ollama` | Ollama native `/api/chat` | `http://localhost:11434` | none (`--api-key-env` is refused) | `json_schema` |
| `openai-compatible` | OpenAI-compatible chat | required | `--api-key-env` if any | `json_schema` |
| `anthropic-compatible` | Anthropic Messages (SDK) | required (no `/v1`) | `--api-key-env` if any | `tool` |

`GUI_AGENT_PROVIDER`, `GUI_AGENT_MODEL` and `GUI_AGENT_BASE_URL` (in the environment or `.env`)
override the defaults for `--provider`, `--model` and `--base-url`.

## Examples

```bash
gui-agent doctor --probe                       # the project model, claude-haiku-5-5
gui-agent doctor --probe --provider openai     --model gpt-6.1-sol
gui-agent doctor --probe --provider gemini     --model gemini-3.8-flash
gui-agent doctor --probe --provider openrouter --model openai/gpt-6.1-sol
gui-agent doctor --probe --provider deepseek   --model deepseek-chat
gui-agent doctor --probe --provider opencode   --model kimi-k3
gui-agent doctor --probe --provider vllm       --model <served model> --base-url http://<host>:8000/v1
gui-agent doctor --probe --provider ollama     --model <name from `ollama list`>
```

Model IDs change. Use the exact ID from your provider's model list.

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
| `--temperature` | provider default | chat, Ollama, Anthropic; Ollama defaults to 0; leave it unset for Claude Haiku 5.5, which rejects it |
| (Ollama context window) | 32,768 tokens | sent as `num_ctx` on every request, so it overrides the server's `OLLAMA_CONTEXT_LENGTH`: Ollama's 4,096-token default is smaller than one step's prompt. It is about half the transcript budget, so a very long episode on Ollama ends in an HTTP 400 (a recorded agent error) before old steps are dropped |
| `--max-output-tokens` | 8192 | thinking models need room before the JSON |
| `--request-timeout` | 60 s | per network operation (connect, each socket read), not a total deadline; a timeout is an agent error, not a retry |
| `--text-only` | off | no screenshot, accessibility tree only (DeepSeek preset sets it) |
| `--expected-returned-model` | none | see identity below |
| `--allow-insecure-http` | off | needed to send a key over plain HTTP to a non-loopback host |

## Prompt caching

Each request repeats the earlier transcript byte for byte and adds the current turn at the end
([architecture](architecture.md#the-step-loop-agentpy)), so the prompt up to the current turn can
be served from a provider's cache.

| Provider | How it caches | What the code does |
| --- | --- | --- |
| Anthropic (`anthropic` preset) | only where a request marks it | marks the system prompt and the last replayed answer (`cache_control`, 5-minute cache), also when `--base-url` points the preset elsewhere |
| Anthropic-compatible (`opencode`, `anthropic-compatible`) | unknown per endpoint | no marks, so an endpoint that rejects them still works |
| OpenAI, OpenRouter, Gemini, DeepSeek | on their own, for a repeated prompt prefix | nothing |
| vLLM, LM Studio, Ollama | the server reuses a repeated prefix if it is set up to | nothing |

The action schema is the same on every step for the same reason: a schema that changes with each
request voids the cache. (Up to v1.3.1 the `evidence_state` schema pinned the current
`observation_id`; the policy now checks the cited ID itself.)

`--provider anthropic` means the Anthropic Messages API: a `--base-url` override (a gateway in
front of it, say) still gets the cache marks. For an endpoint that may reject `cache_control`,
use `anthropic-compatible`, which sends none.

Every step records `cached_input_tokens` in its trace metadata: the prompt tokens the provider
says came from its cache (cache reads; Anthropic's cache writes stay in `usage` as
`cache_creation_input_tokens`), under one name for all providers, and None when the reply does
not say, as Ollama, which is not 0. A rejected reply keeps its usage in the trace too. Cost in
`scripts/episode_pages.py` (`usage.md`) prices every input token at the full list price. With
caching that is not an upper bound: cache reads cost 0.1 times the input price, but Anthropic
charges 1.25 times for the tokens it writes. `scripts/usage_breakdown.py` reads the traces of a
report's rows and lists fresh input, cache writes, cache reads and output per variant, with both
estimates and the gate's decisions:

```bash
python scripts/usage_breakdown.py --report <report dir>/index.json --runs runs/<series> \
  --price claude-haiku-5-5 0.10 0.50
```

A request whose usage names no Anthropic cache counter is listed as "input, split unknown", and
its group's cache-priced estimate as unknown. A request that went out but recorded no usage (a
transport error) is counted under "requests without usage", and both estimates of its group are
then lower bounds (`≥`).

## Guarantees (all transports)

- **One request per decision.** There are no client retries (the Anthropic SDK is built with
  `max_retries=0`), no redirects and no fallback model. A failure becomes a recorded agent
  error, with its HTTP status, request ID and a bounded, redacted copy of the response.
- **Only the configured key is sent.** The key variable is read on the first request of a run (the
  Anthropic client is built then and reused) and redacted from every recorded field. For Anthropic-compatible endpoints the SDK is given an explicit
  key, or none, so it never picks up `ANTHROPIC_*` credentials from the environment or profile
  files.
- **A reply that contains the key is refused.** Redaction protects the stored copy, but the action
  is built from the reply itself. So a reply that holds the key (literally, as JSON escapes, or
  after the device's NFKD/ASCII transform, including fullwidth characters) becomes an
  agent error before it is parsed: it is never typed into the device or quoted in a message.
  This applies to every configured value, whatever its length. The only exceptions are the
  placeholders that local servers document as "any key will do", matched exactly: `EMPTY`
  (vLLM), `lm-studio` (LM Studio), `ollama` (Ollama's OpenAI-compatible endpoint) and
  `sk-no-key-required` (llama.cpp). They are not secret: an action that contains one is run and
  stored as it is, and only the provider metadata fields replace it. Any other dummy value, such
  as `x`, counts as a credential, so a reply that happens to contain it is refused. A server that
  needs no key needs no `--api-key-env` at all.
- **Provider metadata keeps no copy of the key**, neither as written, after NFKD/ASCII normalization, nor in JSON escapes (`\u0041`,
  `\"` and the like). Property names are redacted as well as values. A field that holds the key
  only in escapes or normalized form is withheld as a whole, including nested property names
  and values; a body or request ID cut inside a key keeps no part
  of it. A key encoded further (escaped twice, base64) is not detected: only an endpoint that
  hides the key on purpose writes it so, and that endpoint already holds it. This guard covers
  the actual device transform, not arbitrary encodings, spellings or secret discovery.
- **A key with a line break or another control character is refused before any request.** HTTP
  libraries reject such a header with an error that quotes it, key included. A key file often
  ends with a newline.
- Release v1.2.0 lacked five of these protections. Its refusal skipped keys under 8 characters;
  property names were not redacted; only `\uXXXX` and `\/` escapes were decoded, so a key with a
  quote or backslash was kept in its escaped form; a request ID was cut before redaction; and on
  the OpenAI transports a key with a line break reached the trace through urllib's error
  ([release notes](https://github.com/felixapel/agentic-ai-group-project/releases/tag/v1.2.0)).
- **The model identity is checked on every response.** The returned model must be one of:
  - exactly the requested ID;
  - a dated snapshot of it, e.g. `gpt-5-mini` → `gpt-5-mini-2025-08-07`;
  - the ID declared with `--expected-returned-model`.

  Anything else stops the episode as a provider error. Each step records which rule matched
  (`identity_match`).

## Probe evidence

Each `doctor --probe` saves its evidence as `runs/doctor/probe-<provider>-<time>.json`
(gitignored): the request configuration, latency, returned model, usage and the raw reply. The
project model's probe goes into `docs/model-card.md`. The procedure is in
[evaluation.md](evaluation.md#model-choice).
