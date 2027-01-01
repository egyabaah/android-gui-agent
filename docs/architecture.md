# Architecture

This describes the post-presentation runtime packaged locally as `v1.5.0-rc.1` at `45ceb672`
and on the GitHub review branch `fix/emmanuel-extension-review` (same runtime hash, plus later
comparison and package tools and documentation). Its completed engineering/package/CI checks, the
ten development episodes (D01–D10) and remaining gates are recorded in
[emmanuel-submission-validation.md](course/emmanuel-submission-validation.md). The 66 historical
episodes used earlier code; their results do not validate this extension.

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
  P -->|first infeasible: reconsider once, both variants| O
  P -->|baseline complete, second infeasible or a budget| S[stop]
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
  issues (below), plus loop alerts. `evidence_state` also gets alerts about unsourced typing.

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

The budget is a soft character count, not a token guard. The newest steps are never dropped,
whatever their size, and one step can be large (an observation text up to 6,000 characters plus
an answer of up to 8,192 output tokens), so the kept steps alone can exceed 200,000
characters. Characters per token also vary with the text. On Anthropic's
200k-token context this leaves a wide margin; on Ollama's 32,768-token window a long episode can
outgrow the context before any step is dropped ([providers](providers.md)). A token-based limit
or compaction is tracked in issue #41.

Up to v1.3.1 every request was a fresh `[system, user]` pair whose user message held only the
last 12 steps, without the model's earlier answers. In v1.0.0 composite seed 203
(`evidence_state`) the SMS sent at step 17 had left that window by step 30, and the agent sent it
again at step 33.

An episode stops on the first of these:

| Stop reason | Trigger |
| --- | --- |
| `agent_done`, `infeasible` | an accepted terminal action; the live worker returns the first infeasible claim for reconsideration once in both variants |
| `step_budget`, `model_request_budget`, `ui_action_budget` | 80 steps, 80 requests, 60 UI actions (defaults) |
| `episode_time_budget` | the agent's soft time limit; it leaves room for one worst-case step |
| `error_budget` | 3 failed decisions or actions in one episode (a provider or I/O error, a refused credential) |
| `refusal_budget` | 10 answers or actions refused before anything reached the device (an invalid answer, a disabled or stale target) |
| `no_progress` | the same UI action on an unchanged observation tree and matching coarse visual fingerprint, 3 times in a row (a `complete` or `infeasible` claim is not counted) |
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
coordinates. The exception is an index that names no element and equals x or y (a
coordinate copied into the index field): that click keeps x and y. `complete` and `infeasible` map to AndroidWorld's `status` action.

Every action is validated against the current observation:

- the element index must exist, be enabled and (from v1.2.0) have on-screen bounds;
- `input_text` needs an editable element;
- coordinates must lie on the screen;
- `open_app` accepts Contacts, Markor, Simple SMS Messenger, Pro Expense and OsmAnd. The last
  two are opt-in exploration apps. Default task selection remains the original three tasks;
  explicitly selecting the two new tasks makes a 12-row development plan, or all five makes
  30 rows (three cases and both variants). These are pending plans, not measured outcomes;
- `scroll` may name an element index to swipe inside its box.

This list is not an application sandbox. It limits only `open_app`. The agent can still reach
other apps by tapping, for example through the launcher after `navigate_home`, a share sheet or a
notification. The traces show the share sheet: in composite 201 `evidence_state` the agent chose
Simple SMS Messenger in Android's share chooser and never called `open_app` for it
([step 10](../results/episodes/final/MarkorCreateNoteAndSms-201-evidence_state.md)). Nothing
isolates the apps from each other; what contains a run is the disposable emulator, not this list.

Before an action with an element index or coordinates is sent, the screen is read again. If the
target has changed, the action is not sent, and the model is told so on its next turn. This
narrows the window but cannot close it: AndroidWorld takes its own snapshot when it acts. A
coordinate click requires unchanged dimensions and app elements (System UI/status-bar elements
excluded), plus a matching coarse picture: 9×19 grayscale cells below the top 6%, quantized to
eight levels, with small differences tolerated by `same_view`. It also checks both a 128×128
patch and a 16×16 patch centered on the tap, clipped at image edges: either mean absolute
channel difference above 8/255 refuses the tap. The central patch catches a small target moving
away while its old tap point becomes background. If a visual fingerprint is unavailable, the
adapter falls back to exact pixel SHA-256. These checks tolerate distant small animation but
can still refuse local animation, and cannot guarantee that every moving target is detected.
A refusal submits no device action. Like a malformed or invalid answer and an action the
observation does not allow, it costs a slot of the refusal budget, not the error budget.

The live worker uses 0.5-second settling intervals: after the first stable state read,
`observe()` takes up to two more reads until app elements repeat. A read only starts within
the six-second settling budget, allowing for the ten-second observation deadline. This is a
bounded attempt to settle the screen, not a guarantee that animation has finished. A coarse
visual fingerprint also lets no-progress and loop alerts notice pixel-only changes such as a
panned map; repeated app switches and recurring screens produce advisory loop alerts.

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
   `EVIDENCE_INSTRUCTION` for `evidence_state`, and any goal-selected app skill), the transcript (`transcript_messages`), the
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

The extension changes shared instructions for both variants, including the original tasks:
keep values needed by later apps in progress notes, fill every requested source field, omit
selection markers from copied values, preserve work when leaving a screen would lose it, and
confirm a form only when complete. Both receive the first-infeasible feedback once in the live
worker. There is no flag that restores the whole historical runtime.

App skills (`skills/<name>/SKILL.md`) add app-use instructions to both variants only when the
goal names the app. Currently only OsmAnd has one. Adding that skill alone leaves the three
course goals' prompt text unchanged; the other global changes above still apply. Skills carry
no task parameters, app databases or verifier state. Their bytes, together with all package
Python files and relative paths, are included in `runner.source_hash`, in installed wheels too.

For typing, the adapter reports `typed_as` when AndroidWorld's NFKD/ASCII transform changes
the text (for example, `Schönberg` becomes `Schonberg`). This feedback records the text the
device is expected to type; it does not confirm that a form was saved. Key-bearing transformed
responses are refused earlier by the provider guard ([providers](providers.md#guarantees-all-transports)).

Both also share the action list in `SYSTEM`. Its `complete` line reads: only when the requested
outcome has been shown, on the current screen or on an earlier screen of this episode that
nothing since contradicts. Every earlier release, the Mac replication and commit `970a572` said
"only when the current observation shows the requested outcome", which contradicted the evidence
instruction's request to cite screens already seen. So both variants' input differs from all
earlier runs here. The app where the task ends is a separate rule, stated in the evidence
instruction and checked by the gate (below); `baseline` is not told it.

- **`baseline`** returns the action.
- **`evidence_state`** returns the action plus an evidence register:
  - the observation ID;
  - the element indices it relies on (a tap by x, y on something the element list does not show may
    cite none, and its reason says what the screenshot shows);
  - a reason;
  - the expected next screen;
  - a verdict on its own previous expectation: `met`, `not_met`, `unknown` or
    `not_applicable`. The first step has no previous expectation, so its verdict is
    `not_applicable` and its reason may be empty (from v1.2.0; earlier tags rejected the
    empty reason as an error);
  - `resolved_issues`: open issues the current screen shows fixed, each with the element indices
    that show it. An issue already resolved at an earlier step is dropped from the register and
    recorded as `repeated_resolved_issues`, not refused; one that was never opened is refused;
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
"b98q_clever_cat.md". The value must be whole on screen, not part of a longer one: a letter,
digit, `_`, `-` or `.` may not touch it on the left, a letter, digit, `_` or `-` not on the
right, and a value that ends in an extension may not be followed by another one. So
`meeting.txt` is not shown by `File meeting.txt.bak`, nor `Thiago` by `Thiagos`; it is shown by
`File meeting.txt` or `meeting.txt, 7:21 PM`. The one exception is a phone-like value (digits,
a leading `+`, spaces, dashes, brackets, at least 7 digits): apps format numbers for display, so
its digits must equal the digits of one whole number on screen. A dot, comma or colon ends a
number, so `$345.67` never stands in for `34567`, and `+1 857-083-93470` is another number than
`+18570839347`. The first live gated episode (8 Oct 2026, Mac development run) showed why
digits are compared: Contacts displays `+18570839347` as `+1 857-083-9347`, the gate refused a
correct claim, and the agent gave up. (Up to commit `970a572` a value only had to occur
somewhere in the element's text, so the two longer examples above passed.)

Every file name (a name, a dot, an extension) and every `+` phone number in the goal must also
appear in some item's value (`goal_values`). In the first gated composite run the model listed
the name without its extension, so the dot went unchecked; now that item is required. Markor's
new-file dialog and editor never show `name.ext` in one element (the dialog has a name field and
an extension field; the editor title shows the name alone; only the file list shows both), so a
file name may also be two items: the name,
and the extension with its dot, each checked against the element it cites. Each half must stand
alone in its element (the name in the editor title, the extension in its field), so the name of
`meeting.md` and the extension of `other.txt` in the file list never add up to `meeting.txt`. A dotless extension
field still fails: it shows `md`, and its hint `.md` is placeholder text, which never counts as
evidence. Evidence must also be current: if a later screen shows the same editable field (same
Android view ID, unique on both screens) with other content, the citation is refused, so a
dialog screen from before the extension was overwritten cannot vouch for it. The view IDs are
kept in the trace (`element_ids`). The model sees only the short name of any element that shows
no text and no description (`resource_id`, such as `new_conversation_confirm`), so an icon
button has a name. Other requirements are still the model's choice.

`complete` should also be claimed from the app the goal names last (`goal_final_app`): Simple
SMS Messenger for the composite task, Markor for `MarkorCreateNote`. In the Mac replication one
episode sent its SMS, went back to Markor to show the full file name for its checklist and
claimed done there; AndroidWorld's SMS check needs Simple SMS Messenger in front. This rule came
after the replication and is not part of its results. What the code enforces, exactly:

- The app in front is read once per observation (`foreground_package`, recorded beside it; the
  model sees it only in a refusal), through AndroidWorld's own `get_current_activity` with a
  2-second timeout instead of its 10-second default. If the lookup fails or times out, the
  package is unknown and this check is skipped for that claim; the claim is then judged on its
  checklist alone.
- `goal_final_app` takes the last of the five allowed app names that appears anywhere in the
  goal, quoted text included. A goal whose note text names an app after the destination would
  pick the wrong app. None of the sentences AndroidWorld draws note text from (pinned commit)
  names one, so the tasks here are not affected; a goal that names no app (Contacts) gets no
  constraint.
- AndroidWorld's note check does not need Markor in front, so for `MarkorCreateNote` this is
  stricter than the verifier: a claim made from elsewhere, the launcher say, is refused even if
  the note is saved. It is kept because it is one rule for every task, and its cost is bounded:
  each refusal costs a step, and after 2 refusals the claim stands. It can delay a correct
  claim; it ends an episode without one only if a budget runs out first (a correct claim
  refused on the last allowed step, say).

So the final-app rule is a push towards the right app, not a guarantee: an unknown foreground
skips it, and the third claim stands whatever app is in front. The evidence instruction also
asks the model to cite screens already seen instead of navigating back.

A refusal is not an error: its reasons become the step's result, which the
model sees in the next history entry. A refused claim executes no UI action, but its model
request, its step and its time count against the budgets like any other step. After 2 refusals
the next claim stands and is recorded as `completion_gate: "overridden"`: the episode ends with
the agent's claim, and the verifier scores it as usual. (Draft PR #46 instead stopped without a
claim on the third refusal; that design was not merged.) The result row keeps `completion_gate` and
`completion_refusals` apart from the agent's claim and the verifier's score.

The gate reads only the goal, the recorded observations and the model's own register, never task
parameters or verifier state. It makes a false claim harder and visible; it is not a verifier.

For copied cross-app values absent from the goal, the gate can accept a value read in another
known app before any typing that ran or may have run. The value must be new in the cited
destination app before typing; expense noise values already seen there do not count. Unknown-app observations and
values first seen after typing cannot supply this provenance. Both this cutoff and the
unsourced-typing alert exclude confirmed pre-submission refusals. Submitted, uncertain,
outcome-unknown and ambiguous legacy typing remain conservative cutoffs. This does not make
an unknown action replayable. The `evidence_state` alert is advisory: it checks a typed value
against the goal, earlier screens and earlier progress notes; an exploratory search can be
legitimate even when it triggers an alert.

The gate cannot identify every expense row: a noise value first shown in the destination
after typing, or on a screen whose app lookup failed, can still pass. Conversely, a valid
category already offered by that app can be refused, and typing in search before reading
Markor closes the cutoff for later non-goal values. These are documented limits, not fixes
or live-validated workflow guarantees.

The model chooses the requirements, so one it leaves out is not checked, and an item without a
value is checked only for a valid citation. Progress notes and resolutions are the model's claims
too: the harness keeps them, which does not verify them. Two known limits of the checks
themselves (from the final review, not fixed for this release):

- The gate checks that values were shown, not that they were saved. A note typed into Markor's
  editor and never saved shows its text, so a checklist citing the editor passes; the series-2
  `MarkorCreateNote` 201 failure (done before saving) would pass it.
- The stale-evidence check follows a field by its view ID across all later screens. A later,
  unrelated dialog with the same field (a second new-file dialog, cancelled, say) makes an earlier
  citation stale although the saved file is unchanged; the model must then cite another screen.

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
  - the SHA-256 of `src/gui_agent/**/*.py` and of the app skills, `src/gui_agent/skills/*/SKILL.md`;
  - the AndroidWorld commit;
  - the exact task parameters, seed and their hash;
  - the frozen manifest digest;
  - the provider configuration and the returned model IDs;
  - the device's build, locale, timezone, display and app versions;
  - the Python version.
