# Model card

The final study uses one model. This page records how it was called, why it was chosen and what
it cost.

| | |
| --- | --- |
| Model | Claude Haiku 5.5 (Anthropic) |
| Requested model ID | `claude-haiku-5-5` (a pinned snapshot; the ID carries no date) |
| Returned model ID | `claude-haiku-5-5` on every request (exact match, checked per request): 233 of 233 final, 273 of 273 in series 2, 263 of 263 in series 3 |
| API | Anthropic Messages, `https://api.anthropic.com`, official `anthropic` Python SDK: 1.11.0 on the live host that ran every episode ([requirements/live-linux.txt](../requirements/live-linux.txt)); `uv.lock` and the Docker image pin 1.12.0; `tests/test_anthropic_wire.py` checks the exact request the installed SDK sends |
| Chosen | 7 Oct 2026 by Felix; probed and tested on development seeds before the freeze (below) |
| Frozen | 7 Oct 2026, 22:07 UTC, in [`data/final_inputs.json`](../data/final_inputs.json) (SHA-256 `2fee68ab…`), with source hash `f5797ed8…` |
| Series 2 | 8 Oct 2026: same model and configuration, frozen again in `data/series2_*_inputs.json` with source hash `8b8d229c…`; the prompt gained one rule (below) |
| Series 3 | 8–9 Oct 2026: same model and configuration, frozen again in `data/series3_*_inputs.json` with source hash `2162a492…` (tag `v1.4.0`); the request became a transcript and the prompt changed (below) |

## How each decision is requested

Every agent step is exactly one request:

- **Input:** the system prompt (the rules and one line per action type), the goal, the current
  observation in full (every accessibility element, as JSON) with the current screenshot as
  PNG, and the history of the last 12 steps. The history is text only: each step keeps its
  action, its result and an observation text capped at 30 elements and 6,000 characters
  (`observation_text` in `agent.py`). Old screenshots are never re-sent.
- **Output:** one JSON action, constrained by a strict JSON schema
  (`output_config.format: json_schema`). Fields an action type does not use are `null`;
  nullable fields are written as `anyOf: [type, null]`, because Anthropic rejects an `enum`
  combined with a type list.
- **Reasoning:** `output_config.effort: "high"` on top of the model's default adaptive
  thinking. Thinking tokens are billed as output tokens. Haiku 5.5's default effort is
  `medium`. Anthropic's guidance gives `high` for longer agent tasks and strict instruction
  following, and `xhigh` or `max` only where the caller's own evaluation shows a gain worth the
  cost. `high` was set before the development round, and no other level was compared. At
  `high` the model still decides per request how much to think: in series 2, a median
  of 230 thinking tokens, none in 36 of 273 requests, and at most 2,500 of the 8,192 output
  tokens in one reply. Another level changes the frozen configuration, so it would be a new
  series.
- **Sampling:** `temperature`, `top_p` and `top_k` are not sent; Haiku 5.5 rejects them.
  `max_tokens` is 8,192.
- **Failure handling:** a 60 s timeout, `max_retries=0` and no server-side fallback model.
  A failed request becomes an agent error that the trace records; it is never silently retried.
- **Budgets per episode:** 80 steps, 80 model requests, 60 UI actions, 900 s of policy time and
  1,500 s per attempt.
- **Prompt change in series 2:** one sentence for both variants, after the v1.0.0 failure
  analysis: *"Type values exactly as the goal gives them, including case and punctuation. When
  a value is split across fields, such as a file name and its extension, each field must hold
  its exact part, e.g. ".txt" with its leading dot."* Nothing else in the request changed.
- **Request changes in series 3** (both variants; [architecture](architecture.md#the-step-loop-agentpy)):
  - every earlier step is replayed as a user turn with the model's own answer as an assistant
    turn (an append-only transcript), replacing the 12-step history;
  - a harness status with the progress notes (and, for `evidence_state`, open issues);
  - the `complete` line now allows an earlier screen that nothing since contradicts;
  - Anthropic cache marks on the system prompt and the last replayed answer.

  `evidence_state` is also told to finish in the app where the task ends, and its `complete`
  passes a completion gate.

The whole configuration is in the `configuration` block of the frozen manifest. The runner
refuses a final run whose code, configuration or case parameters differ from it.

## Why this model

Development ran on Qwen3.8-27B, served by vLLM on Felix's home server. After the prompt fixes
it passed all three tasks on development seeds, but a decision took a median of about 12 s
(up to 20 s), and nobody outside that network could reproduce a run. On 7 Oct 2026 Felix
switched the project to Claude Haiku 5.5:

1. **Probe** (`gui-agent doctor --probe`, one real request). The first probe failed with HTTP
   400: Anthropic rejects an `enum` combined with a type list in the schema. Nullable fields
   became `anyOf` [type, null] (commit `8bcc4ed`). The second probe returned a valid action in
   2.8 s from `claude-haiku-5-5`.
2. **Development round** (seed 101, all three tasks, both variants, same flags as the final
   runs). 5 of 6 episodes passed. The failure is analysed in
   [failure-analysis.md](failure-analysis.md#development-declared-done-before-saving).
3. **Freeze.** The configuration was frozen with the final inputs before any final episode ran.

**Why not GELab-Zero**, the GUI model named in the course slides? The course allows any model, as
long as it is named. A general vision-language model behind our own `step()` agent keeps the
harness, the action validation and the verifier ours. GELab-Zero (StepFun, 4B parameters, MIT
licence) is a specialised GUI model with its own action format; trying it would need an adapter
and, like any model change, a new series.

## Usage and cost

List price on 7 Oct 2026: **$0.10 per million input tokens and $0.50 per million output tokens**
for prompts up to 100,000 tokens; every request here was far below that limit. From
[results/usage.md](../results/usage.md), [results/series2/usage.md](../results/series2/usage.md)
and [results/series3/usage.md](../results/series3/usage.md), generated by
`scripts/episode_pages.py`:

| Phase | Episodes | Model requests | Tokens in / out | Cost | Median request | Slowest request |
| --- | --- | --- | --- | --- | --- | --- |
| Final (seeds 201–203) | 18 | 233 | 3,460,569 / 178,664 | $0.4354 | 5.3 s | 27.7 s |
| Development (seed 101) | 6 | 57 | 766,358 / 24,531 | $0.0889 | 4.2 s | 9.5 s |
| Series 2, final cases (seeds 201–203) | 18 | 181 | 2,513,391 / 81,443 | $0.2921 | 3.8 s | 9.8 s |
| Series 2, confirmation (seeds 301–303) | 6 | 92 | 1,410,662 / 49,007 | $0.1656 | 3.8 s | 35.7 s |
| Series 3, final cases (seeds 201–203) | 18 | 176 | 2,721,828 / 95,861 | $0.3201 | 3.1 s | 9.8 s |
| Series 3, confirmation (seeds 301–303) | 6 | 87 | 1,538,043 / 51,726 | $0.1797 | 3.6 s | 23.0 s |

In series 3, 43% of the input tokens were cache reads and 6% cache writes. At Anthropic's cache
prices (reads 0.1×, writes 1.25× the input price), its two rows come to $0.2264 and $0.1167
([usage-cache.md](../results/series3/usage-cache.md), `scripts/usage_breakdown.py`). The table
above prices every input token in full. The largest series-3 request carried 31,372 input
tokens.

- A final request carried a median of 15,649 input tokens (largest 23,242). Thinking made up
  72% of the final output tokens.
- `evidence_state` requests are slower: a median of 5.1–8.3 s per task against 2.3–3.3 s for
  baseline (v1.0.0). The model writes the evidence register with every action, but the
  variants also differ in prompt length (the evidence instruction), output length and number of
  steps, so the register alone cannot be named as the cause.
- All 233 final requests returned `claude-haiku-5-5` (`identity_match: exact` in every trace
  line).

Request latency is the wall time of the API call, measured on the laptop that ran the emulator.

## Limits

- One model snapshot, one effort level, one prompt per series. The study compares two policy
  variants on this model; it does not rank models.
- Three cases per task and variant support a case comparison, not reliability or latency claims.
- The comparison with Qwen3.8-27B is anecdotal: different seeds, different code versions and a
  different serving stack.
- Haiku 5.5 was released on 7 Oct 2026, the day it was chosen. Its behaviour on other Android
  apps is not tested here.
