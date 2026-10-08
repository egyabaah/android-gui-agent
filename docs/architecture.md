# Architecture

```mermaid
flowchart LR
  R[gui-agent run] -->|one case at a time| W[worker process]
  W --> I[official task setup, recording starts]
  I --> O[observe: screenshot + accessibility tree]
  O --> P[policy: one model request]
  P --> V[validate and canonicalize the action]
  V --> A[execute one UI action]
  A --> O
  P -->|complete, infeasible or a budget| S[stop]
  S --> E[official verifier]
  E --> T[teardown, recording stops, result saved]
  D[parent watchdog: phase deadlines] -.-> W
```

## The step loop (`agent.py`)

Each `GuiAgent.step(goal)` call does four things: observe, ask the policy for one action,
validate it, and execute it. The policy sees:

- the goal;
- the current screenshot and accessibility elements (text for the first 30);
- the last 12 history entries: earlier observation text, actions and their outcomes.

Old screenshots stay on disk but are never re-sent.

An episode stops on the first of these:

| Stop reason | Trigger |
| --- | --- |
| `agent_done`, `infeasible` | the model's terminal action |
| `step_budget`, `model_request_budget`, `ui_action_budget` | 80 steps, 80 requests, 60 UI actions (defaults) |
| `episode_time_budget` | the agent's soft time limit; it leaves room for one worst-case step |
| `error_budget` | 3 rejected or failed actions in one episode |
| `no_progress` | the same action on an unchanged screen, 3 times in a row |
| `action_outcome_unknown` | an action whose effect could not be confirmed (nothing is replayed) |

## Actions (`agent.py`, `policy.py`)

The model answers with one JSON action in one of 10 types: `click`, `input_text`, `open_app`,
`scroll`, `navigate_back`, `navigate_home`, `keyboard_enter`, `wait`, `complete` and
`infeasible`. The system prompt explains each type in one line, matching what AndroidWorld
executes. For example, `input_text` taps the field, replaces its text and presses Enter, so no
separate click is needed. A test keeps these lines in step with the schema.

The schema lists every field as required and nullable, which strict structured output needs.
Python then keeps only the fields the chosen type uses, as AndroidWorld's `JSONAction` does.
Dropped fields are recorded as `ignored_fields`, and an element index wins over x/y
coordinates. `complete` and `infeasible` map to AndroidWorld's `status` action.

Every action is validated against the current observation:

- the element index must exist and be enabled;
- `input_text` needs an editable element;
- coordinates must lie on the screen;
- only the three task apps can be opened.

Before an action is sent, the screen is read again. If it has changed, the action is not sent,
and the model is told so on its next turn.

## Policy variants (`policy.py`)

Both variants get the same inputs and budgets.

- **`baseline`** returns the action.
- **`evidence_state`** returns the action plus an evidence register:
  - the observation ID;
  - the element indices it relies on;
  - a reason;
  - the expected next screen;
  - a verdict on its own previous expectation: `met`, `not_met`, `unknown` or
    `not_applicable`.

The register is the model's own assessment. It is recorded under that label and never counts as
verification. Whatever difference we measure can only be credited to this bundle as a whole:
prompt structure, evidence citation and the carried expectation.

## Providers (`providers/`)

There are four transports behind one call: `complete(messages, schema, image, metadata)`. They
are OpenAI Responses, OpenAI-compatible chat, Anthropic Messages (official SDK) and Ollama
native. Each sends one request, with no retry, no redirect and no fallback model, and keys are
redacted. The model identity is checked on every response. Presets and flags are described in
[providers.md](providers.md).

## Supervision (`runner.py`, `supervisor.py`)

The parent process does the following before and during a run:

1. Checks the configuration, the installed AndroidWorld commit, the AVD name and the task apps.
2. Takes an exclusive lock on the emulator, so only one writer works with it at a time.
3. Starts one `python -m gui_agent _worker` process per case.
4. Enforces the deadline of every phase. The worker announces each phase before entering it:

| Phase | Deadline |
| --- | --- |
| start-up and task initialization | 180 s |
| reset Markor's remembered extension (Markor tasks, from series 2 on) | 90 s (60 s up to v1.1.0) |
| observe | 10 s |
| model request | request timeout + 15 s margin (75 s by default) |
| execute one action (typing included) | 15 s |
| verify, stop the recording | 30 s each |
| teardown | 120 s |
| whole policy loop / whole attempt | 900 s / 1500 s |

If a phase misses its deadline, the parent stops the worker's process group and keeps every
artifact. It then quarantines the lock and stops the batch for human review. A device action
that might have gone through is never replayed blindly.

## Evidence and provenance

- **Recording.** It starts before the first observation and uses the emulator console's
  `screenrecord`, which gives a full-episode WebM. On the reference host a 13-minute episode
  was recorded completely.
- **Checkpoints.** A step-in-progress checkpoint is written before every model call and every
  action, and each trace line is flushed as it happens.
- **Attempt log.** `attempts.jsonl` is append-only. The verifier score is saved before
  teardown.
- **Provenance.** Every collection records:
  - the SHA-256 of `src/gui_agent/**/*.py`;
  - the AndroidWorld commit;
  - the exact task parameters, seed and their hash;
  - the frozen manifest digest;
  - the provider configuration and the returned model IDs;
  - the device's build, locale, timezone, display and app versions;
  - the Python version.
