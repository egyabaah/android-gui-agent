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
  P -->|complete: evidence_state only| G[completion gate]
  G -->|refused: reasons become the step's result| O
  G -->|passed, or overridden after 2 refusals| S
  P -->|complete, infeasible or a budget| S[stop]
  S --> E[official verifier]
  E --> T[teardown, recording stops, result saved]
  D[parent watchdog: phase deadlines] -.-> W
```

## The step loop (`agent.py`)

Each `GuiAgent.step(goal)` call does four things: observe, ask the policy for one action,
validate it, and execute it. The policy sends the model a conversation, the transcript
(`transcript_messages` in `policy.py`):

- the system prompt;
- for every earlier step, a user turn with its compact form (step, the previous action's result,
  the observation text of its first 30 elements) followed by the model's own answer to it,
  replayed unchanged as an assistant turn. The first turn also carries the goal;
- last, the current user turn: the goal, the step number, the previous action's result, the full
  observation and its screenshot, the previous evidence register, and the harness status
  (`harness_status` in `agent.py`), rebuilt from the whole trace every step: the progress list
  (each `progress_note` the model wrote, with its step) and, for `evidence_state`, the open
  issues (below).

Old screenshots stay on disk but are never re-sent, and an earlier step is never re-rendered: its
turns are the same bytes on every later request. So everything before the current turn is a
stable prefix that providers can cache ([providers](providers.md#prompt-caching)). The model's
thinking is never replayed, only its answer.

The transcript is bounded by size, not by step count (`transcript_history`): past about 200,000
characters (roughly 60k tokens), its oldest steps are dropped 10 at a time, and the first
remaining turn names the dropped steps. Their progress notes and open issues stay in the harness
status. A chunk keeps the start of the transcript stable for many steps, so a cut costs one
cache rewrite, not one per step. Recorded steps take about 2.3k characters each, so an episode
reaches the budget only near the default limit of 80 steps; the longest counted episode so far
took 34.

Up to v1.3.1 every request was a fresh `[system, user]` pair whose user message held only the
last 12 steps, without the model's earlier answers. In v1.0.0 composite seed 203
(`evidence_state`) the SMS sent at step 17 had left that window by step 30, and the agent sent it
again at step 33.

An episode stops on the first of these:

| Stop reason | Trigger |
| --- | --- |
| `agent_done`, `infeasible` | the model's terminal action |
| `step_budget`, `model_request_budget`, `ui_action_budget` | 80 steps, 80 requests, 60 UI actions (defaults) |
| `episode_time_budget` | the agent's soft time limit; it leaves room for one worst-case step |
| `error_budget` | 3 rejected or failed actions in one episode |
| `no_progress` | the same UI action on an unchanged screen, 3 times in a row (a `complete` or `infeasible` claim is not counted) |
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
3. **`agent.py`** saves the screenshot (`screen_NNN.png`), builds the transcript history
   (`transcript_history`) and the harness status (`harness_status`), and writes
   `step_in_progress.json`, so a crash leaves the in-flight state on disk.
4. **`policy.py`, `ModelPolicy.decide`** builds the system prompt (`SYSTEM`, plus
   `EVIDENCE_INSTRUCTION` for `evidence_state`), the transcript (`transcript_messages`), the
   strict schema (`action_schema`) and the image, and calls the provider.
5. **`providers/anthropic_messages.py`, `AnthropicMessages.complete`** sends exactly one
   request through the official SDK (no retry, no redirect), with cache marks for the `anthropic`
   preset, and records the usage, cached tokens, the returned model ID, the raw output and the
   answer to replay, with any echoed key redacted.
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

Both variants get the same observations, history, progress list and budgets.

- **`baseline`** returns the action.
- **`evidence_state`** returns the action plus an evidence register:
  - the observation ID;
  - the element indices it relies on;
  - a reason;
  - the expected next screen;
  - a verdict on its own previous expectation: `met`, `not_met`, `unknown` or
    `not_applicable`. The first step has no previous expectation, so its verdict is
    `not_applicable` and its reason may be empty (from v1.2.0; earlier tags rejected the
    empty reason as an error);
  - `resolved_issues`: open issues the current screen shows fixed, each with the element indices
    that show it;
  - `completion_checklist`, with `complete` only: one item per requirement of the goal, with
    the exact value the goal names (or null) and the step and element index that show it.

The register is the model's own assessment. It is recorded under that label and never counts as
verification. Each `not_met` verdict opens an issue, which stays in the harness status until a
later register resolves it. A verdict on a refused `complete`, or on an action that failed
before it ran, opens none.

**The completion gate** (`completion_gate_problems` in `agent.py`, on for `evidence_state` only)
checks a `complete` claim in code before the episode may end. It refuses the claim while an issue
is open, when the checklist is empty, or when an item's value is not verbatim in the goal or in
the cited element of an observation recorded in this episode (its text and its description are
each checked on their own; a hint never counts). So "b98q_clever_catmd" on screen cannot stand in for
"b98q_clever_cat.md". The one exception is a phone-like value (digits, a leading `+`, spaces,
dashes, brackets, at least 7 digits): apps format numbers for display, so its digits are
compared within one number on screen. A dot, comma or colon ends a number, so `$345.67` never
stands in for `34567`. The first live gated episode (8 Oct 2026, Mac development run) showed
why: Contacts displays `+18570839347` as `+1 857-083-9347`, the gate refused a correct claim,
and the agent gave up.

Every file name (a name, a dot, an extension) and every `+` phone number in the goal must also
appear in some item's value (`goal_values`). In the first gated composite run the model listed
the name without its extension, so the dot went unchecked; now that item is required. Markor's
new-file dialog and editor never show `name.ext` in one element (the dialog has a name field and
an extension field; the editor title shows the name alone; only the file list shows both), so a
file name may also be two items: the name,
and the extension with its dot, each checked against the element it cites. A dotless extension
field still fails: it shows `md`, and its hint `.md` is placeholder text, which never counts as
evidence. Evidence must also be current: if a later screen shows the same editable field (same
Android view ID, unique on both screens) with other content, the citation is refused, so a
dialog screen from before the extension was overwritten cannot vouch for it. The view IDs are
kept in the trace (`element_ids`), never in what the model sees. Other requirements are still the model's choice.

`complete` must also be claimed from the app the goal names last (`goal_final_app`), when the
trace knows the app in front (`foreground_package`, recorded beside the observation; the model
sees it only in a refusal): Simple SMS Messenger for the composite task, Markor for
`MarkorCreateNote`. AndroidWorld's note check does not need Markor in front, so a Markor claim
made from elsewhere, the launcher say, is refused even if the note is saved; after 2 refusals the
claim stands. In the Mac replication one episode
sent its SMS, went back to Markor to show the full file name for its checklist and claimed done
there; AndroidWorld's SMS check needs Simple SMS Messenger in front. The evidence instruction
also asks the model to cite screens already seen instead of navigating back. This rule came after
the replication and is not part of its results. A goal that names no app (Contacts) gets no
constraint.

A refusal is not an error: its reasons become the step's result, which the
model sees in the next history entry. After 2 refusals the next claim stands and is recorded as
`completion_gate: "overridden"`. The result row keeps `completion_gate` and
`completion_refusals` apart from the agent's claim and the verifier's score.

The gate reads only the goal, the recorded observations and the model's own register, never task
parameters or verifier state. It makes a false claim harder and visible; it is not a verifier.
The model chooses the requirements, so one it leaves out is not checked, and an item without a
value is checked only for a valid citation.

Up to v1.3.1 the register did not gate `complete`: the model could declare success while its own
register reported an unmet postcondition. A gate on that last verdict alone would not have
helped: all 5 failed `evidence_state` episodes with Claude Haiku 5.5 (3 in v1.0.0, 1 in series
2, 1 in the development round) ended with `previous_postcondition: met`
([failure-analysis.md](failure-analysis.md#would-a-completion-gate-have-stopped-these-failures)). With the gate, `evidence_state` also gets harness feedback and up
to 2 extra claims that `baseline` never gets, so a difference measured from here on is credited
to the register and the gate together: prompt structure, evidence citation, the carried
expectation, the open issues and the enforced check. The same holds for latency: the variants differ in prompt length,
output length and number of steps.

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
