# Evaluation

The frozen protocol and course checklist below describe the historical three-task study
(66 counted episodes across Series 1–3). The post-presentation candidate `v1.5.0-rc.1`
changes shared prompts, interaction checks and provenance rules and adds two opt-in tasks.
Its current checks are in [candidate validation](emmanuel-submission-validation.md): Gitea
CI 6452 passes for the packaged commit `45ceb672`, and one Contacts baseline development smoke
is recorded with official score 1.0. Nine planned cases and full playback review remain open;
later documentation commits have no new exact-commit CI result. Historical checklist items
marked done do not close those gates. All historical data/manifests stay unchanged.

The planned development smoke matrix is five tasks × seed 101 × both variants = ten episodes,
with one recorded and nine remaining, subject to approval before each run. It is debugging
evidence, never an unseen success-rate study. A separately authorized formal comparison would
need the original 24 Series-3 episodes
(including confirmation) plus 12 new-task episodes: 36 total. A 30-row five-task plan omits
the six original confirmation episodes. No new experimental series has started.

**Research question.** With the same model and the same observed inputs, does evidence-linked
postcondition checking (`evidence_state`) raise verified task completion over `baseline`?

## Vocabulary

| Term | Meaning |
| --- | --- |
| task | one AndroidWorld task type, e.g. `MarkorCreateNote` |
| seed, case | a seed makes AndroidWorld generate fixed task parameters (names, texts, numbers). A case is a task plus a seed, e.g. `MarkorCreateNote` 203. Trial *n* is seed 100 + *n* in development, 200 + *n* in final, 300 + *n* in confirmation |
| phase | development (seeds 101–103: debugging, never counted), final (201–203: not used while developing), confirmation (301–303: held out, never seen by any fix). "Held-out" and "unseen" in these docs mean only 301–303: series 2 repeats seeds 201–203, the same frozen cases as v1.0.0 before and after the fix, so those are neither held-out nor a test of generalisation |
| variant, pair | `baseline` or `evidence_state`. The two variants of one case form a pair and get identical task parameters |
| episode, attempt | one run of the agent on one case and variant. An attempt is an episode as started, so an aborted one stays in the record |
| verifier, score | AndroidWorld's own check of the device state after the episode (`is_successful`), never shown to the agent. PASS = 1.0, FAIL = 0. A PASS does not need literal text equality: at AndroidWorld `2dfc5ca` the note text and the SMS text are compared with `fuzzy_match` (case-insensitive, `difflib` similarity ratio of at least 0.9; `android_world/utils/fuzzy_match_lib.py`). The file name must match exactly, and so must the phone number apart from dashes and spaces. The SMS must also have been sent within five minutes before the check, with Simple SMS Messenger in the foreground |
| PARTIAL | a score between 0 and 1. Only the composite task has one: the mean of its note check and its SMS check, so 0.5 means one of the two passed |
| evidence register, postcondition | what `evidence_state` adds to every action: the screen elements it relies on, the screen it expects next (the postcondition), and whether the previous expectation came true. It is the model's own claim, not verification. Up to v1.3.1 it did not block `complete`; the code after v1.3.1 gates `complete` on it (see [architecture](architecture.md#policy-variants-policypy)) |
| collection | the folder `runs/<id>` that one `gui-agent run` writes: inputs, one folder per attempt, the attempt ledger and results |
| manifest, freeze | `data/*_inputs.json`, written once by `gui-agent freeze`: every case's task parameters, the model and its configuration (budgets included), the AndroidWorld commit and the source hash. Its SHA-256 digest sits beside it in a `.sha256` file. A run whose configuration differs is refused |
| source hash | SHA-256 over `src/gui_agent/**/*.py` and the app skills `src/gui_agent/skills/*/SKILL.md` (none up to `v1.4.7`, so earlier hashes are unchanged). Any code change gives a new hash, so a frozen manifest can only be rerun at its tag |
| series | runs made with one frozen code state: v1.0.0 is the final study, v1.1.0 is series 2 (the same 18 cases after two changes made together, plus the confirmation) |

## Requirements checklist

This is the project's single checklist. Part 1 is what the course asks for and nothing more.
Part 2 is our own, stricter protocol; the course does not require it. Part 3 is optional
engineering. The items for the day of the talk are in
[presentation.md](presentation.md#presentation-day-checklist).

Sources of part 1: the course brief D1 (pp. 4, 6–8 and 48–50) and the block-week syllabus
(§2 and §3). Both were supplied privately and are not redistributed here. Checked against both
on 8 Oct 2026. "Open" items need people, not code.

### 1. Course deliverables (mandatory)

| Requirement (source) | Where it is met | Status |
| --- | --- | --- |
| One agent: a class with a single `step()` that reads the screen and the task, chooses an action and says whether it is done (D1 p. 6) | `src/gui_agent/agent.py` (`GuiAgent.step`); the `status` action declares done | done |
| Any model, its name given when presenting (D1 p. 6) | Claude Haiku 5.5 (`claude-haiku-5-5`, effort `high`), returned ID checked on every request: [model-card.md](model-card.md); slide 7 of the deck as given | done |
| Three tasks from D1's AndroidWorld list, at least one per difficulty row (D1 pp. 6–7) | `ContactsAddContact` (warm-up), `MarkorCreateNote` (real work), `MarkorCreateNoteAndSms` (multi-app and memory): [tasks](#tasks) | done |
| Three runs per task (D1 p. 6) | 6 per task in v1.0.0 (3 cases × 2 variants), 6 more per task in series 2 and again in series 3, plus 6 composite confirmation runs in each of series 2 and 3 | done |
| Screen recording during every evaluation run (D1 p. 6) | all 66 counted episodes (18 in v1.0.0, 24 in series 2, 24 in series 3) have a recording and an official score; videos in the [v1.0.0](https://github.com/felixapel/agentic-ai-group-project/releases/tag/v1.0.0), [v1.1.0](https://github.com/felixapel/agentic-ai-group-project/releases/tag/v1.1.0) and [v1.4.1](https://github.com/felixapel/agentic-ai-group-project/releases/tag/v1.4.1) releases | done |
| A run log, one row per run: task, run, model, observation, grounding, steps and budget, verifier, failure class, recording, note (D1 p. 49) | [results/run-log.md](../results/run-log.md), series 2: [final](../results/series2/final/run-log.md), [confirmation](../results/series2/confirmation/run-log.md), series 3: [final](../results/series3/final/run-log.md), [confirmation](../results/series3/confirmation/run-log.md), all from `gui-agent report` | rows done |
| One failure class per run, from the fixed five (D1 p. 50) | recorded for the 7 counted runs that did not pass (6 v1.0.0 `lost_value`, 1 series-2 `false_done`) and the one Haiku development failure (`false_done`) by Fiorella Medina in the annotations CSVs (PR #40), and shown in the run logs; passing runs carry `—`, as in D1's example. See [failure-analysis.md](failure-analysis.md#recorded-annotations) | done |
| Re-run the evaluation when the model or provider changes (D1 p. 48) | one model and provider for all counted runs; the Qwen development runs are reported apart and never counted | done |
| Working implementation (syllabus §3) | the package, the offline test suite on Linux, macOS and Windows, Docker | done |
| Evaluation results (syllabus §3) | [results.md](results.md), [results/summary.md](../results/summary.md), [series 2](../results/series2/README.md), [series 3](../results/series3/README.md) | done |
| Trajectory logs (syllabus §3; D1 p. 8) | `trace.jsonl` per episode in [results/raw](../results/raw), [series 2](../results/series2/raw) and [series 3](../results/series3/raw); one page per episode in [episodes](../results/episodes/README.md); a readable request-and-reply dump per episode with `scripts/trajectory.py` | done |
| At least one failure analysed (syllabus §3; D1 p. 8) | [failure-analysis.md](failure-analysis.md): the lost dot and the leftover extension (v1.0.0), done declared before saving (development and series 2), with the trace step and video time | done |
| One documented improvement with before/after results (syllabus §3) | series 2 on the 18 frozen v1.0.0 cases: composite task 0/6 → 6/6, plus 6/6 on new seeds. Two changes were applied together, so the gain cannot be attributed to either ([failure-analysis.md](failure-analysis.md#series-2-the-fix-before-and-after)) | done |
| Demo and selected use case (D1 p. 8) | demo GIF in the [README](../README.md); in the talk one recorded episode played in full ([presentation.md](presentation.md#demo-and-clips)) | done: recorded clips in the talk on 9 Oct 2026 (slides 10, 12 and 19 of the deck as given) |
| The project is assessed on design, implementation, evaluation quality and critical analysis (syllabus §3) | design: [architecture.md](architecture.md); implementation: `src/gui_agent` and its tests; evaluation: the [Protocol](#protocol) and [results.md](results.md); analysis: [failure-analysis.md](failure-analysis.md) and the limits in [results.md](results.md#limits) | addressed; the graders judge it |
| Reproducibility, an assessment criterion (syllabus §3) | pinned AndroidWorld commit and environment, frozen manifests with SHA-256, source hash, the [offline number check](../results/README.md#check-the-numbers-yourself), CI | done |
| Presentation of 10–30 min plus 5–10 min Q&A, covering the use case, design, implementation, results, findings and at least one failure (syllabus §3; D1 p. 8) | [presentation.md](presentation.md), [slides](slides/slides.pdf); slide 1 names all five members; the deck as given: `01_presentation_2026-10-09.pdf` in the Moodle upload | done: given on 9 Oct 2026 |
| Active participation in the discussion after the other groups' talks, part of the presentation grade (syllabus §3) | the discussion after the other groups' talks on 9 Oct 2026 ([presentation.md](presentation.md#presentation-day-checklist)) | the graders judge it |
| Group of 3–5 (D1 pp. 4 and 6); the syllabus says 2–4 | five members | **open:** see below |
| Submission (syllabus) | a Moodle upload of one zip, described in [SUBMISSION.md](../SUBMISSION.md); D1 and the syllabus state no channel, format or deadline | submitted on Moodle as one zip; **open:** the deadline, see below |

### 2. This project's additional protocol (stricter than the course; not required by it)

| Rule | Where it is met | Status |
| --- | --- | --- |
| Frozen manifests with SHA-256 digests and a source hash; the runner refuses a changed configuration | [`data/*_inputs.json`](../data) and their `.sha256` files; [Protocol](#protocol) step 2; the provenance table in [results.md](results.md#provenance) | done |
| Paired variants get identical task parameters (same parameter hashes) | the manifests; [results.md](results.md#verified-completion) | done |
| Scores only from AndroidWorld's own task checks | the runner uses AndroidWorld's registry at a pinned commit, its seeded `generate_random_params()`, `env.reset`, `initialize_task`, then `is_successful` after the episode (never shown to the agent) and `tear_down` (`src/gui_agent/runner.py`, `android_env.py`). PARTIAL 0.5 is AndroidWorld's own score for the composite task: the mean of its note and SMS checks | done |
| A confirmation on unseen seeds (301–303) | `data/series2_confirmation_inputs.json`, [Protocol](#protocol) step 5 | done |
| Every started attempt is reconciled in `gui-agent report`; the first attempt counts | 18 started, 18 evaluated, no replacements; series 2: 24 and 24 ([how runs were counted](../results/series2/README.md#how-runs-were-counted)); series 3: 24 and 24 ([protocol](../results/series3/README.md#frozen-protocol)) | done |
| The model card names the exact provider, requested model and returned model | [model-card.md](model-card.md) | done |
| Releases with the videos, the screenshots and `SHA256SUMS` | the [v1.0.0](https://github.com/felixapel/agentic-ai-group-project/releases/tag/v1.0.0) and [v1.1.0](https://github.com/felixapel/agentic-ai-group-project/releases/tag/v1.1.0) releases; the reviewer checked the videos against `SHA256SUMS` ([failure-analysis.md](failure-analysis.md)) | done; **open:** playing on another member's machine, see below |
| Every video watched in full, next to its trace (the course asks only for the recordings and one class per run) | classes are recorded for all 8 non-passing episodes; one was watched in full and the key steps of the other 7; the passing episodes and the confirmation episodes are not reviewed ([CONTRIBUTING.md](../CONTRIBUTING.md#reviewing-a-run-video)). Issue #4 was closed when the classes were recorded (PR #40); its full-playback step is the part still open | **open** |
| Each member runs the offline quickstart on their own OS (issue #2) | CI runs the suite on Linux, macOS and Windows with Python 3.11 and 3.13; no member has reported on #2 yet | **open** |
| An expected UI path per task, to define the first divergence (issue #3) | not written; the recorded first divergences come from the traces and videos ([failure-analysis.md](failure-analysis.md#recorded-annotations)) | **open** |

### 3. Beyond the course: series 3 and future engineering

Series 3 (night of 8–9 Oct) goes beyond what the course asks for:

- **Issue #41, agent context, memory and completion** (Emmanuel Gyabaah's analysis and PR #49,
  merged with review fixes in #51). Built: the transcript, the progress list, open issues, and
  a completion gate on a checklist of the goal's values, which replaces issue #17's gate on the
  latest verdict alone. Measured in series 3 (step 6 below): 24 of 24 PASS, and the gate refused
  no claim. Still open on #41: a token-based context limit with compaction. The transcript budget
  is a soft character count.

Not part of the 9 Oct delivery:

- **The gate's known limits** ([architecture](architecture.md#policy-variants-policypy)): it
  checks shown values, not saved ones, and a reused field ID can make a citation stale.
- **Emmanuel's "checklist fixed at the first step"** (proposed in #46), to be measured as its own
  series.
- **Issues #28–#32,** harness hardening: stale-screen tolerance, visual no-progress detection,
  reconciliation of orphaned attempts, the race when freezing a manifest, the Windows process
  tree and other cleanups.

### Needs a human confirmation

The talk was given on Friday 9 Oct 2026, with recorded clips as the demo, so its date and
whether the demo had to be live are settled. The rehearsal (issue #7) no longer applies;
whether it took place is not recorded here.

Not done, and not to be marked done by anyone who cannot confirm it:

- **Group size.** D1 says 3–5, the syllabus says 2–4; the team has five.
- **Submission deadline.** The upload goes to Moodle as one zip
  ([SUBMISSION.md](../SUBMISSION.md)); the deadline is not recorded here.
- **Access.** Graders can open the private repository, and the release videos play on another
  member's machine.

The full-video review is not a confirmation but unfinished work; it is listed in part 2.

## Tasks

| Course row | Task | Steps (course estimate) | Verified by |
| --- | --- | --- | --- |
| Warm-up | `ContactsAddContact` | 5 | the contact exists |
| Real work | `MarkorCreateNote` | 8 | the note exists with the requested content |
| Multi-app and memory | `MarkorCreateNoteAndSms` | 9 | note validator and SMS validator; 0.5 when only one passes |

Felix chose this set on 7 Oct 2026 to fit the deadline. The note workflow is shared between
the two Markor tasks, and the composite adds a cross-app transfer. The original proposal
(Contacts, Calendar, ExpenseFromMarkor) needed more date and extraction work than the
deadline (talk on 9 Oct 2026) allowed.

The policy receives only the generated goal and what is on screen. It never sees the task
parameters, app databases or verifier state. AndroidWorld's own task setup resets the apps' data
for every case, but not their settings (see
[failure-analysis.md](failure-analysis.md#the-confound-markor-remembers-the-last-extension)).

## Protocol

1. **Development.** Seeds 101–103 are for development only: debugging runs, the model probe
   and `evidence_state` checks. Development runs never enter the final tables. Final runs use
   seeds 201–203; the series-2 confirmation uses seeds 301–303 (step 5).
2. **Freeze.** Before any final run, fix:
   - the provider and the requested and returned model ID;
   - the code;
   - the prompts;
   - the observation mode;
   - the budgets.

   Then materialize the final task parameters once:

   ```bash
   gui-agent freeze data/final_inputs.json --phase final \
     --provider anthropic --model claude-haiku-5-5 --reasoning-effort high [same flags as the run]
   ```

   This writes `data/final_inputs.json` and its `.sha256` digest, and both are committed.
   Paired variants get identical copies of each case's parameters. A seed alone does not prove
   identical inputs; the parameter hashes do. To re-run the frozen final cases, check out tag
   `v1.0.0`: any later change under `src/gui_agent` alters the source hash, and the runner
   refuses the manifest on it.
3. **Final collection.** 3 tasks × seeds 201–203 × 2 variants = 18 episodes, one per frozen
   case and variant:

   ```bash
   gui-agent run --phase final --manifest data/final_inputs.json \
     --provider anthropic --model claude-haiku-5-5 --reasoning-effort high \
     --emulator-only --allow-task-data-reset
   ```

   Which variant runs first alternates across pairs: 5 pairs start with one variant and 4 with
   the other, independent of the task subset. If the batch stops (for example on a quarantined
   lock), the remaining cases run in a new collection with the same manifest. Nothing is
   overwritten.
4. **Review.** Teammates watch every full video and fill `results/annotations.csv`. For each
   failure that means: the first divergence step, its video timestamp, one of the five failure
   classes, and the reviewer's name. (Full playback is this project's rule; the course asks for
   the recordings and one class per run.) Then generate the tables:

   ```bash
   gui-agent report runs/<collection> [runs/<rerun> ...]
   ```
5. **Series 2: fix, then measure again.** A change to the code or the prompt after a freeze
   never touches the frozen series; it starts a new, separately labelled one. The v1.0.0
   analysis led to two changes (see
   [failure-analysis.md](failure-analysis.md#series-2-the-fix-before-and-after)), measured in
   two parts:
   - **The 18 final cases again** (`data/series2_final_inputs.json`). Task parameters, seeds,
     pair order and configuration equal `data/final_inputs.json`; only the code differs. That
     makes it a before/after on identical inputs. These are the same frozen cases as v1.0.0,
     repeated, so they are not held-out. Both changes were applied together, so the
     before/after cannot say which one mattered.
   - **A held-out confirmation** of the composite task (`data/series2_confirmation_inputs.json`):
     `MarkorCreateNoteAndSms` on seeds 301–303, both variants. No fix was tuned on these cases;
     they are the only unseen ones.

   Both manifests were committed before the first series-2 episode started, and both parts run
   with the same flags as step 3. A run must select the same cases its manifest was frozen
   with, so the confirmation names its task:

   ```bash
   gui-agent run --phase final --manifest data/series2_final_inputs.json [flags of step 3] \
     --output-dir runs/series2-final
   gui-agent run --phase confirmation --tasks MarkorCreateNoteAndSms \
     --manifest data/series2_confirmation_inputs.json [flags of step 3] \
     --output-dir runs/series2-confirmation
   ```

   The code for a series-2 rerun is tag `v1.1.0`.
6. **Series 3: agent memory and a completion gate.** The code merged in #51 changes both
   variants (transcript, progress list, `complete` wording, prompt caching) and gives
   `evidence_state` a completion gate. The protocol repeats step 5 exactly:
   - New manifests were frozen with `gui-agent freeze` (`data/series3_*_inputs.json`) and
     checked programmatically against the series-2 ones: same cases, parameters, parameter
     hashes, pair order and configuration.
   - They were committed and tagged `v1.4.0` before the first counted attempt.
   - A development smoke check (seed 101, 6 episodes, never counted) ran first.

   Neither seed set is unseen by now. The runs use the flags of step 3, with
   `--output-dir runs/series3-final` and `runs/series3-confirmation`. Protocol, host and
   results: [results/series3](../results/series3/README.md).

The final collection ran on 8 Oct 2026 without a stop: 18 started, 18 evaluated, nothing
re-run. Its results are in [results.md](results.md). The failure classes of the six PARTIAL
episodes are recorded (PR #40) and explained in
[failure-analysis.md](failure-analysis.md#recorded-annotations); full playback of every video
(step 4) is not complete.

Series 2 ran the same morning, 06:11–07:00 CEST: 24 started, 24 evaluated, nothing re-run. The
first launch of the confirmation was refused by the runner before any attempt started, because
its command lacked `--tasks MarkorCreateNoteAndSms`; the launch with the frozen selection ran
all six. Results: [results.md](results.md#series-2-after-the-fix).

Series 3 ran on 8–9 Oct, 23:47–00:31 CEST: 24 started, 24 evaluated, nothing re-run, 24 PASS.
Results: [results.md](results.md#series-3-memory-and-a-completion-gate).

## Outcomes and counting

- **Primary outcome:** verifier PASS (score 1.0), counted for the first started attempt of each
  case and variant, out of 3 per task and variant. Later attempts are listed but never replace
  the first.
- **Kept apart:**
  - `PARTIAL`: a composite score of 0.5;
  - `FAIL`: score 0;
  - `UNVERIFIED`: no verifier score, e.g. an aborted attempt;
  - `NOT_RUN`;
  - a missing video, which makes the evidence incomplete but never turns a measured score into
    zero;
  - agent success: the agent claimed completion and the verifier passed.
- **Also reported:** steps, model requests, wall time, tokens and the returned model ID.
  Three cases per cell support a small case comparison. They cannot show a difference between
  the variants either way, and they support no reliability or latency claims.

Failure classes are the course's five: `grounding`, `too_early`, `lost_value`, `wrong_app` and
`false_done`. A human reviewer picks one per failed run from its first divergence. Infrastructure
problems have their own fields and are not failure classes.

**Fallback (not needed).** Had the 18-run batch been projected past about four hours, a 12-run
design would have been declared before the freeze. The batch took 42 minutes.

## Model choice

Felix chose **Claude Haiku 5.5** (`claude-haiku-5-5`, Anthropic Messages API) at effort `high`
on 7 Oct 2026. Development ran on a local Qwen3.8-27B, which the final study does not use.
Before the freeze:

1. **Probe.** `gui-agent doctor --probe` sends one real request. It shows whether the API
   accepts our request (screenshot plus strict JSON schema), how fast it answers and which
   model ID comes back. The first probe failed with HTTP 400, because Anthropic rejects an
   `enum` combined with a type list; nullable fields are now `anyOf` [type, null]. The second
   probe returned a valid action in 2.8 s from `claude-haiku-5-5` (exact match).
2. **Development runs.** Seed 101 of all three tasks on both variants, end to end on the
   emulator, with the same code and flags as the final runs: 5 of 6 passed (below).
3. **Freeze.** On 7 Oct 2026 at 22:07 UTC the configuration was frozen with the final inputs.
   It is recorded in [model-card.md](model-card.md). The model never changed between variants
   or after final results had been seen.

## Development runs

Development runs use seeds 101–103 and never enter the final tables. The Claude Haiku runs and
Qwen runs 4–7 are published with their traces and an episode page in
[results/episodes](../results/episodes/README.md). Qwen runs 1–3, the smoke run and the cut-off
attempt were early debugging runs on older code; their collections stay on the development host
and only their report rows are quoted below.

### Claude Haiku 5.5, before the freeze

Seed 101, both variants, the same code and flags as the final runs
([results/development](../results/development/summary.md)):

| Task | `baseline` | `evidence_state` |
| --- | --- | --- |
| `ContactsAddContact` | PASS, 9 steps, 51 s | PASS, 7 steps, 63 s |
| `MarkorCreateNote` | PASS, 8 steps, 46 s | FAIL: declared done before the note was saved, 6 steps, 58 s |
| `MarkorCreateNoteAndSms` | PASS, 13 steps, 84 s | PASS, 14 steps, 147 s |

The failure is analysed in
[failure-analysis.md](failure-analysis.md#development-declared-done-before-saving). The round
cost $0.09.

### Qwen3.8-27B, before the model choice

All runs used `qwen3.8-27b` on vLLM, the baseline variant and development seeds. The numbers
come from `gui-agent report`. These fixes were development work before the model choice; the
project's documented before/after improvement is series 2 (protocol step 5). Runs on the same task and seed had identical task parameters
(same parameter hash).

| Run | Task | Seed | Verifier | Claimed done | Stop | Steps | Requests | Time | Tokens in / out |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 1 | `ContactsAddContact` | 101 | FAIL (0.0) | no | `error_budget` | 3 | 3 | 20 s | 14,026 / 146 |
| 2 | `ContactsAddContact` | 101 | PASS (1.0) | no | `episode_time_budget` | 47 | 47 | 804 s | 653,848 / 2,304 |
| 3 | `ContactsAddContact` | 101 | PASS (1.0) | yes | `agent_done` | 9 | 9 | 122 s | 86,325 / 347 |
| smoke | `ContactsAddContact` | 102 | PASS (1.0) | yes | `agent_done` | 9 | 9 | 123 s | 86,250 / 341 |
| 4 | `MarkorCreateNote` | 101 | FAIL (0.0) | no | `no_progress` | 14 | 14 | 188 s | 167,010 / 528 |
| – | `MarkorCreateNoteAndSms` | 101 | UNVERIFIED | – | cut off | – | – | – | 35,098 / 223 |
| 5 | `MarkorCreateNoteAndSms` | 102 | FAIL (0.0) | no | `no_progress` | 9 | 9 | 103 s | 78,502 / 370 |
| 6 | `MarkorCreateNote` | 101 | PASS (1.0) | yes | `agent_done` | 7 | 7 | 95 s | 66,710 / 318 |
| 7 | `MarkorCreateNoteAndSms` | 102 | PASS (1.0) | yes | `agent_done` | 14 | 14 | 235 s | 175,451 / 664 |

- **Run 1 → 2.** All three of the model's actions had the right intent but were rejected,
  because the strict schema made the model fill fields its action type does not use (e.g. an
  app name on a click). The fix was to canonicalize actions as AndroidWorld's `JSONAction`
  does.
- **Run 2 → 3.** The agent saved the contact by step 9 but never finished: it emitted `wait`
  with `goal_status=complete` three times, because the schema split "finish" across two fields.
  The fix was to make `complete` and `infeasible` action types of their own.
- **Runs 4–5 → 6–7.** On both Markor tasks the agent opened the new-file dialog and then tapped
  the file-name field again and again until the no-progress guard stopped it. It never typed.
  The prompt named the action types but did not say what they do. AndroidWorld's `input_text`
  already taps the field, clears it, types and presses Enter. The fix was one line per action
  type in the prompt. With the same inputs, both cases then passed. In run 7 the agent saved
  the note, opened Simple SMS Messenger and typed the note's text from memory, instead of using
  Markor's share menu.
- The `MarkorCreateNoteAndSms` seed-101 attempt was cut off at step 6 when the host session
  ended. It has no verifier score and stays in the record as unverified.

The runs used different code versions, so `gui-agent report` flags them as mixed provenance.
They are a development story, not results.

## Sources

- AndroidWorld: [repository](https://github.com/google-research/android_world),
  [task list](https://google-research.github.io/android_world/task_list.html),
  [Markor + SMS composite](https://github.com/google-research/android_world/blob/main/android_world/task_evals/composite/markor_sms.py),
  [paper](https://arxiv.org/abs/2405.14573). The pinned commit is `2dfc5ca`.
- Course: D1 brief (tasks, run log, failure classes, presentation) and the syllabus
  (implementation, results, failure and improvement evidence). Both are private copies.
- Provider documentation was read on 7 Oct 2026 for request formats only. It is not evidence of
  task performance.
