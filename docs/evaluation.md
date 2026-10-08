# Evaluation

**Research question.** With the same model and the same observed inputs, does evidence-linked
postcondition checking (`evidence_state`) raise verified task completion over `baseline`?

## Course requirements and where they are met

Sources: the course brief D1 (pp. 6–8 and 48–50) and the block-week syllabus. Both were supplied
privately and are not redistributed here.

| Requirement | Where | Status |
| --- | --- | --- |
| One GUI agent exposing `step()` | `src/gui_agent/agent.py` (`GuiAgent.step`) | done |
| Three tasks covering the three difficulty rows | [tasks](#tasks) | done |
| Three recorded, evaluated runs per task | 18 final episodes, 6 per task: [results.md](results.md), [episodes](../results/episodes/README.md), videos in the release. Series 2: 24 more ([results/series2](../results/series2/README.md)) | done |
| The exact model is named | Claude Haiku 5.5 (`claude-haiku-5-5`, effort `high`), returned ID checked on every request: [model-card.md](model-card.md) | done |
| Working implementation and a demo | the code; every episode recorded; demo GIF in the [README](../README.md); in the talk, one recorded episode played in full ([presentation.md](presentation.md#demo-and-clips)) | done |
| A run-log row per run, with failure classes | [results/run-log.md](../results/run-log.md) from `gui-agent report` (series 2: [final](../results/series2/final/run-log.md), [confirmation](../results/series2/confirmation/run-log.md)); classes proposed in [failure-analysis.md](failure-analysis.md) | rows done; human review of the classes pending |
| At least one genuine failure analysed | [failure-analysis.md](failure-analysis.md): the lost dot and the leftover extension (final), done declared before saving (development, and once in series 2) | done |
| A documented improvement with before/after | **Series 2 on the 18 frozen final cases:** composite task 0/6 → 6/6, plus 6/6 on held-out seeds: [failure-analysis.md](failure-analysis.md#series-2-the-fix-before-and-after). During development: Qwen runs 4–5 → 6–7 on identical inputs (the action guide), Contacts runs 1 → 3: [failure-analysis.md](failure-analysis.md#development-the-input-loop-qwen38-27b-before-and-after) | done |
| Presentation and Q&A | [presentation.md](presentation.md), [slides](slides/slides.pdf) | slides done; talk on 9 Oct |

## Tasks

| Course row | Task | Steps (course estimate) | Verified by |
| --- | --- | --- | --- |
| Warm-up | `ContactsAddContact` | 5 | the contact exists |
| Real work | `MarkorCreateNote` | 8 | the note exists with the requested content |
| Multi-app and memory | `MarkorCreateNoteAndSms` | 9 | note validator and SMS validator; 0.5 when only one passes |

Felix chose this set on 7 Oct 2026 to fit the deadline. The note workflow is shared between
the two Markor tasks, and the composite adds a cross-app transfer. The original proposal
(Contacts, Calendar, ExpenseFromMarkor) needed more date and extraction work than Friday
allowed.

The policy receives only the generated goal and what is on screen. It never sees the task
parameters, app databases or verifier state. AndroidWorld's own task setup resets the apps for
every case.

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
   classes, and the reviewer's name. Then generate the tables:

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
     makes it a before/after on identical inputs.
   - **A held-out confirmation** of the composite task (`data/series2_confirmation_inputs.json`):
     `MarkorCreateNoteAndSms` on seeds 301–303, both variants. No fix was tuned on these cases.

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

The final collection ran on 8 Oct 2026 without a stop: 18 started, 18 evaluated, nothing
re-run. Its results are in [results.md](results.md). The proposed failure classes are in
[failure-analysis.md](failure-analysis.md) and wait for the review in step 4.

Series 2 ran the same morning, 06:11–07:00 CEST: 24 started, 24 evaluated, nothing re-run. The
first launch of the confirmation was refused by the runner before any attempt started, because
its command lacked `--tasks MarkorCreateNoteAndSms`; the launch with the frozen selection ran
all six. Results: [results.md](results.md#series-2-after-the-fix).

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
  Three cases per cell support a small case comparison, not reliability or latency claims.

Failure classes are the course's five: `grounding`, `too_early`, `lost_value`, `wrong_app` and
`false_done`. A human reviewer picks one per failed run from its first divergence. Infrastructure
problems have their own fields and are not failure classes.

**Fallback.** If timing projects the 18-run batch past about four hours, we declare a 12-run
design **before** the freeze: all baseline runs plus three `evidence_state` runs on the hard
task. Improvement claims then cover that task only.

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

Development runs use seeds 101–103 and never enter the final tables. Each one is recorded and
has an episode page in [results/episodes](../results/episodes/README.md).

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
come from `gui-agent report`. Runs on the same task and seed had identical task parameters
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
