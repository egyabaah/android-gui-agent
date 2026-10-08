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
- the current observation in full: every accessibility element of the current screen, plus the
  current screenshot;
- the last 12 history entries: actions, their outcomes and an earlier observation text. Only
  the history is text-only and capped: at most 30 elements per step and 6,000 characters
  (`observation_text` in `agent.py`).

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

- the element index must exist, be enabled and (from v1.2.0) have on-screen bounds;
- `input_text` needs an editable element;
- coordinates must lie on the screen;
- `open_app` accepts only Contacts, Markor and Simple SMS Messenger. The response schema has
  always listed only these; up to v1.1.0 the validator also accepted Chrome and Files, which the
  schema never offered.

This list is not an application sandbox. It limits only `open_app`. The agent can still reach
other apps by tapping, for example through the launcher after `navigate_home`, a share sheet or a
notification. The traces show the share sheet: in composite 201 `evidence_state` the agent chose
Simple SMS Messenger in Android's share chooser and never called `open_app` for it
([step 10](../results/episodes/final/MarkorCreateNoteAndSms-201-evidence_state.md)). Nothing
isolates the apps from each other; what contains a run is the disposable emulator, not this list.

Before an action with an element index or coordinates is sent, the screen is read again. If the
target has changed, the action is not sent, and the model is told so on its next turn. This
narrows the window but cannot close it: AndroidWorld takes its own snapshot when it acts. A
coordinate click needs a pixel-identical screen, so a ticking clock or a blinking cursor can
also cause a rejection, which costs one error slot.

## One step through the code

What one `GuiAgent.step(goal)` call does, file by file:

1. **`agent.py`, `GuiAgent.step`** checks the step, request, action and time budgets, then
   calls `observe()`.
2. **`android_env.py`, `AndroidWorldEnvironment.observe`** reads AndroidWorld's state with
   `wait_to_stabilize=True`, so the screenshot and the element tree come from the same moment.
   `serialize_elements` turns the UI elements into plain dicts; the pixels become a PNG.
3. **`agent.py`** saves the screenshot (`screen_NNN.png`), builds the text history of the last
   12 steps and writes `step_in_progress.json`, so a crash leaves the in-flight state on disk.
4. **`policy.py`, `ModelPolicy.decide`** builds the system prompt (`SYSTEM`, plus
   `EVIDENCE_INSTRUCTION` for `evidence_state`), the strict schema (`action_schema`) and the
   image, and calls the provider.
5. **`providers/anthropic_messages.py`, `AnthropicMessages.complete`** sends exactly one
   request through the official SDK (no retry, no redirect) and records the usage, the returned
   model ID and the raw output, with any echoed key redacted.
6. **`policy.py`** refuses an unexpected model ID (`model_identity`). `normalize_action` parses
   the JSON, drops the unused null fields (`canonical_action`), checks the evidence register for
   `evidence_state`, and maps `complete` and `infeasible` to AndroidWorld's `status` action.
7. **`agent.py`, `validate_action`** checks the action against the current observation
   (`ACTION_CONTRACTS`, index, bounds, editable, coordinates, app list); then the no-progress
   check runs.
8. **`android_env.py`, `execute`** re-reads the screen for an index or coordinate target,
   builds AndroidWorld's `JSONAction` and calls `execute_action`. Any exception from that call
   becomes `ActionOutcomeUnknown`: the action may have run, so it is never replayed.
9. **`agent.py`** appends the step record to `trace.jsonl` in a `finally` block, so even a
   failed step is logged, and returns a `StepResult`.

After the last step, `evaluate_episode` asks the official verifier (`verify`, which calls the
task's `is_successful`) for the score. Around this loop, `runner.py` (`run_worker`) sets up the
task and the recording under the phase deadlines in `PHASE_SECONDS`. The parent process
(`runner.py` `execute`, `supervisor.py` `supervise`) enforces those deadlines and holds the
emulator lock.

## Policy variants (`policy.py`)

Both variants get the same inputs and budgets.

- **`baseline`** returns the action.
- **`evidence_state`** returns the action plus an evidence register:
  - the observation ID;
  - the element indices it relies on;
  - a reason;
  - the expected next screen;
  - a verdict on its own previous expectation: `met`, `not_met`, `unknown` or
    `not_applicable`. The first step has no previous expectation, so its verdict is
    `not_applicable` and its reason may be empty (from v1.2.0; earlier tags rejected the
    empty reason as an error).

The register is the model's own assessment. It is recorded under that label and never counts as
verification, and it does not gate `complete`: the model may declare success while its own
register reports an unmet postcondition. Gating is future work (issue #17), and a gate on the
latest verdict would not have stopped the recorded failures: the verdict rates only the previous
step, and all five failed `evidence_state` episodes ended with `met`
([failure-analysis.md](failure-analysis.md#would-a-completion-gate-have-stopped-these-failures)).
Whatever difference we measure can only be credited to this bundle as a whole: prompt structure,
evidence citation and the carried expectation. The same holds for latency: the variants differ
in prompt length, output length and number of steps.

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
artifact. It then quarantines the lock and stops the batch for human review. On Linux and macOS
the group is also killed after a worker that ended by itself, so nothing it started keeps
running against the emulator. A device action
that might have gone through is never replayed blindly.

## Evidence and provenance

- **Recording.** It starts before the first observation and uses the emulator console's
  `screenrecord`, which gives a full-episode WebM. On the reference host a 13-minute episode
  was recorded completely.
- **Checkpoints.** A step-in-progress checkpoint is written before every model call and every
  action, and each trace line is flushed as it happens.
- **Attempt log.** `attempts.jsonl` is append-only. The verifier score is saved as soon as the
  verifier returns: before the terminal screenshot, the recording stop and the teardown, any of
  which can hang.
- **Provenance.** Every collection records:
  - the SHA-256 of `src/gui_agent/**/*.py`;
  - the AndroidWorld commit;
  - the exact task parameters, seed and their hash;
  - the frozen manifest digest;
  - the provider configuration and the returned model IDs;
  - the device's build, locale, timezone, display and app versions;
  - the Python version.
