# Results

**Final study.** Claude Haiku 5.5 (`claude-haiku-5-5`, effort `high`) ran 18 episodes:
3 tasks × 3 frozen cases (seeds 201–203) × 2 variants. All 18 started attempts were scored by
AndroidWorld's official verifiers and recorded on video. None aborted, none was re-run. The
batch ran on 8 Oct 2026 from 00:10 to 00:52 CEST, collection `d1e76b71…`.

**Series 2.** The failure analysis traced every composite failure to one dropped dot and to
Markor's remembered extension. With a settings reset and one prompt rule added together, the
same 18 cases ran again: 17 PASS, including all 6 composite episodes. Six more composite
episodes on the held-out seeds 301–303, the only unseen ones, all passed. See
[Series 2: after the fix](#series-2-after-the-fix).

**Series 3.** The same 24 cases ran again with the merged agent memory and completion gate (tag
`v1.4.0`): 24 of 24 PASS. Against series 2 one outcome changed, and the gate refused no claim.
See [Series 3: memory and a completion gate](#series-3-memory-and-a-completion-gate).

Every number below comes from `gui-agent report` ([results/summary.md](../results/summary.md);
series 2: [results/series2](../results/series2/README.md)) or from the traces via
`scripts/episode_pages.py` ([results/usage.md](../results/usage.md)); series 3:
[results/series3](../results/series3/README.md). The episodes themselves are in
[results/episodes](../results/episodes/README.md),
[results/series2/episodes](../results/series2/episodes/README.md) and
[results/series3/episodes](../results/series3/episodes/README.md): goal, video, every screen
and every step.

## Verified completion

| Course row | Task | `baseline` | `evidence_state` |
| --- | --- | --- | --- |
| Warm-up | `ContactsAddContact` | **3/3** PASS | **3/3** PASS |
| Real work | `MarkorCreateNote` | **3/3** PASS | **3/3** PASS |
| Multi-app and memory | `MarkorCreateNoteAndSms` | 0/3 PASS, **3 PARTIAL** (0.5) | 0/3 PASS, **3 PARTIAL** (0.5) |

| Task | Variant | Median steps | Median time | Median model requests | Tokens in / out |
| --- | --- | --- | --- | --- | --- |
| `ContactsAddContact` | baseline | 7 | 41 s | 7 | 231,716 / 2,321 |
| `ContactsAddContact` | evidence_state | 8 | 65 s | 8 | 288,506 / 12,955 |
| `MarkorCreateNote` | baseline | 8 | 46 s | 8 | 284,511 / 5,078 |
| `MarkorCreateNote` | evidence_state | 8 | 69 s | 8 | 329,601 / 18,025 |
| `MarkorCreateNoteAndSms` | baseline | 15 | 99 s | 15 | 794,546 / 25,150 |
| `MarkorCreateNoteAndSms` | evidence_state | 31 | 355 s | 31 | 1,531,689 / 115,135 |

- Every episode ended with the agent declaring the task complete (`agent_done`). No episode hit
  a budget, aborted, or lost its video.
- The six composite episodes each scored 0.5: the SMS half passed, the note half failed. The
  agent sent the right text to the right number every time (in two episodes it sent it twice),
  but saved the note under a name without the dot before its extension (`kind_tiger_arURtxt` for
  `kind_tiger_arUR.txt`). The verifier logs only the mean of its two halves. With that file
  name the note half cannot pass, so the 0.5 is the SMS half.
- Paired cases had identical task parameters (same parameter hashes in
  [data/final_inputs.json](../data/final_inputs.json)). Outcomes were identical in all nine
  pairs.

## What the results say

**The single-app tasks are solved on these cases.** Both variants passed all 12 Contacts and
Markor episodes, in 7–9 steps and 40–82 s each. The development failure on Markor (declaring
success before the note was saved) did not recur in v1.0.0. It recurred once in series 2
(below).

**The composite task failed for one reason, six times.** The first composite episode typed `txt`
instead of `.txt` into Markor's extension field. Markor remembers the last extension and
AndroidWorld does not reset app settings, so every later composite episode started with a
dotless extension in the dialog. One dropped dot became six partial scores. The analysis,
with the steps and video times, is in [failure-analysis.md](failure-analysis.md).

**Research question: does `evidence_state` raise verified completion?** No advantage is shown.
Both variants reached 6 PASS and 3 PARTIAL, identical pair by pair. The single-app tasks were at
ceiling for both variants. On the composite task the comparison is confounded by the leftover
extension, so it says nothing about the variants. Three cases per cell could not show a
difference either way.

**What `evidence_state` did change:**

- **It noticed the defect.** In all three composite episodes its evidence register flagged that
  the file name lacked the dot, at steps 5–8. Baseline writes no reasoning, so there is nothing
  to compare; none of its episodes tried to repair the name. But nothing in the loop acted on
  the register either: the model searched the editor for a rename option, found none, and
  declared success against its own evidence.
- **A completion gate on the register would not have stopped this.** In two of the three
  episodes the dot was flagged in free text while the verdict was `met`, in the third as a
  `not_met` verdict; at the `complete` step of all three, the verdict on the previous step was
  `met`. The same holds for the other two failed `evidence_state` episodes, and those contain
  no `not_met` verdict at all
  ([failure-analysis.md](failure-analysis.md#would-a-completion-gate-have-stopped-these-failures)).
  The gate (issue #17) is future work.
- **Its requests were slower.** In v1.0.0 they took 5.1–8.3 s at the median per task against
  2.3–3.3 s for baseline. The variants differ in more than the register: the evidence
  instruction makes the prompt longer, the answer is longer (146,115 output tokens over 138
  requests against 32,549 over 95, thinking included), and the composite episodes took
  different numbers of steps. There the repair attempts doubled the steps (31 vs 15) and more
  than tripled the time (355 s vs 99 s). The study did not isolate how much of the latency the
  register alone causes.

## Series 2: after the fix

Two changes came out of the failure analysis. Before every Markor episode the worker removes
the extension Markor remembers. The prompt of both variants asks for values typed exactly,
including punctuation
([details](failure-analysis.md#series-2-the-fix-before-and-after)). Code and prompt changed,
so these runs form a new series and v1.0.0 above stays as published. Model, effort, budgets
and task inputs are unchanged (identical parameter hashes). The batch ran on 8 Oct 2026 from
06:11 to 07:00 CEST: 24 started, 24 evaluated, nothing re-run
([results/series2](../results/series2/README.md)).

| Task | v1.0.0 `baseline` | v1.0.0 `evidence_state` | Series 2 `baseline` | Series 2 `evidence_state` |
| --- | --- | --- | --- | --- |
| `ContactsAddContact` | 3/3 | 3/3 | 3/3 | 3/3 |
| `MarkorCreateNote` | 3/3 | 3/3 | 3/3 | 2/3, 1 FAIL |
| `MarkorCreateNoteAndSms` | 0/3, 3 × 0.5 | 0/3, 3 × 0.5 | **3/3** | **3/3** |
| `MarkorCreateNoteAndSms`, held-out seeds 301–303 | – | – | **3/3** | **3/3** |

| Composite task | Variant | Median steps | Median time | Tokens in / out |
| --- | --- | --- | --- | --- |
| v1.0.0 (seeds 201–203) | baseline | 15 | 99 s | 794,546 / 25,150 |
| v1.0.0 (seeds 201–203) | evidence_state | 31 | 355 s | 1,531,689 / 115,135 |
| Series 2 (seeds 201–203) | baseline | 15 | 102 s | 694,166 / 11,566 |
| Series 2 (seeds 201–203) | evidence_state | 15 | 151 s | 733,509 / 35,441 |
| Series 2 (seeds 301–303) | baseline | 15 | 95 s | 684,596 / 10,822 |
| Series 2 (seeds 301–303) | evidence_state | 16 | 168 s | 726,066 / 38,185 |

**What series 2 says:**

- **The composite task is solved on these cases.** All 12 composite episodes passed: the 6
  v1.0.0 cases again (seeds 201–203, not held-out) and 6 held-out ones (seeds 301–303, the only
  unseen episodes). Every note got its exact name and every SMS went out once. The held-out
  seed 303 needed `.txt`; both variants typed it with its dot.
- **The two changes cannot be told apart.** Both were applied together, so the improvement
  cannot be attributed to the reset or to the exact-value rule alone. The first composite
  episode isolates the agent error best: its dialog showed `.md` in both series, and the agent
  typed `txt` then and `.txt` now. One episode cannot tell the rule from chance. The reset
  guarantees that paired variants start from the same screen.
- **One new failure, of an old kind.** `MarkorCreateNote` 201 on `evidence_state` typed the note
  and declared done without saving it, the development failure again. v1.0.0 passed that case.
  At one episode per cell, outcomes vary from run to run, and the fixes do not touch this
  failure.
- **Research question, again: no difference shown.** On the 18 cases, baseline passed 9 of 9
  and `evidence_state` 8 of 9; on the held-out seeds both passed 3 of 3. That is no evidence
  that either variant is better, and three cases per cell could not show one either way.
- **`evidence_state` no longer pays for repairs.** On the composite task it now needs about as
  many steps as baseline (15 vs 31 before). It stays slower per request (median 5.9 s against
  2.7 s on the 18 cases). The variants differ in prompt length, output length and the number of
  steps, so the register alone cannot be named as the cause.

## Series 3: memory and a completion gate

Series 3 measures the code merged in #51: Emmanuel Gyabaah's agent memory and completion gate
(issue #41, PR #49), with the fixes from the final review. Both variants changed:

- The model sees its own earlier answers, in an append-only transcript.
- The harness keeps its progress notes.
- `complete` may rest on an earlier screen that nothing since contradicts.
- The stable prompt prefix is cached.

`evidence_state` also gets open issues and a completion gate. Manifests were frozen with the same
cases, parameter hashes, pair order and configuration as series 2 and tagged before the first
attempt (`v1.4.0`). A development smoke check (6 episodes, never counted) ran first. The batch
ran on 8–9 Oct 2026, 23:47–00:31 CEST: 24 started, 24 evaluated, nothing re-run
([results/series3](../results/series3/README.md)).

| Task | Series 2 `baseline` | Series 2 `evidence_state` | Series 3 `baseline` | Series 3 `evidence_state` |
| --- | --- | --- | --- | --- |
| `ContactsAddContact` | 3/3 | 3/3 | 3/3 | 3/3 |
| `MarkorCreateNote` | 3/3 | 2/3, 1 FAIL | 3/3 | 3/3 |
| `MarkorCreateNoteAndSms` | 3/3 | 3/3 | 3/3 | 3/3 |
| `MarkorCreateNoteAndSms`, seeds 301–303 | 3/3 | 3/3 | 3/3 | 3/3 |

| Composite task | Variant | Median steps | Median time | Tokens in / out |
| --- | --- | --- | --- | --- |
| Series 3 (seeds 201–203) | baseline | 14 | 85 s | 684,829 / 12,582 |
| Series 3 (seeds 201–203) | evidence_state | 13 | 117 s | 796,095 / 34,910 |
| Series 3 (seeds 301–303) | baseline | 14 | 90 s | 709,511 / 11,713 |
| Series 3 (seeds 301–303) | evidence_state | 14 | 139 s | 828,532 / 40,013 |

**What series 3 says:**

- **The merged code ran cleanly.** All 24 cases passed on the reference host. The run had no
  infrastructure stop, and all 263 requests came from the pinned model. The foreground app was
  read on every step, and every composite episode sent its SMS once.
- **One outcome changed, and it is not attributable.** `MarkorCreateNote` 201 `evidence_state`,
  the series-2 `false_done`, saved the note before claiming done this time. One episode cannot
  separate run-to-run variation from the transcript, the progress list or the reworded `complete`
  rule, and the gate would have passed the series-2 failure too (it checks shown values, not
  saved ones).
- **The gate refused no completion claim.** It checked all 12 `evidence_state` claims and passed
  them; none needed the override. Its benefit is not shown by this run. It did not get in the
  way: no correct claim was refused, and the final-app rule never fired.
- **Research question, again: no difference shown.** 12 of 12 for each variant.
- **The transcript costs input, the cache gives it back.** Series 3 sent 4.26M input tokens
  against 3.92M in series 2, because every request replays the transcript. The largest single
  request was 31,372 tokens, far below the soft transcript budget. 43% of the input was cache
  reads: at Anthropic's cache prices, series 3 costs about $0.34 against $0.46 for series 2
  ([usage-cache](../results/series3/usage-cache.md)).

## Cost and latency

| Phase | Episodes | Model requests | Cost at list price | Median request | Slowest request |
| --- | --- | --- | --- | --- | --- |
| Final (seeds 201–203) | 18 | 233 | $0.4354 | 5.3 s | 27.7 s |
| Development (seed 101) | 6 | 57 | $0.0889 | 4.2 s | 9.5 s |
| Series 2, final cases (seeds 201–203) | 18 | 181 | $0.2921 | 3.8 s | 9.8 s |
| Series 2, confirmation (seeds 301–303) | 6 | 92 | $0.1656 | 3.8 s | 35.7 s |
| Series 3, final cases (seeds 201–203) | 18 | 176 | $0.3201 (cache prices: $0.2264) | 3.1 s | 9.8 s |
| Series 3, confirmation (seeds 301–303) | 6 | 87 | $0.1797 (cache prices: $0.1167) | 3.6 s | 23.0 s |

In the v1.0.0 final runs a request carried a median of 15,649 input tokens (largest 23,242), far
below the 100,000-token price threshold. Thinking made up 72% of the output tokens (series 2:
60–65%). Per task and variant: [results/usage.md](../results/usage.md) and
[results/series2/usage.md](../results/series2/usage.md); series 3, also with the cache split:
[usage.md](../results/series3/usage.md), [usage-cache.md](../results/series3/usage-cache.md).
The first four rows together cost $0.98; series 3 adds $0.50 at list price.
For comparison, the local Qwen3.8-27B used during development took a median of 12.2 s per
request.

## Provenance

| | |
| --- | --- |
| Frozen inputs | [`data/final_inputs.json`](../data/final_inputs.json), SHA-256 `2fee68ab4eeb05f5e28616afece580d013c9db5ddf62c7a7e9efed15035b17f2` |
| Source hash | `f5797ed8fec8cb05049888d46e51e1bdb5124297ac985935d4b504d57a2c2b4d` (`src/gui_agent/**/*.py`, equal to the manifest's) |
| Model identity | 233 of 233 requests returned `claude-haiku-5-5` (`identity_match: exact`) |
| Benchmark | AndroidWorld at `2dfc5ca`, official task verifiers |
| Device | AVD `AgenticTum_Disposable`: Android 13 emulator image (`sdk_gphone64_x86_64`), 1080 × 2400, on Felix's laptop (Linux, KVM) |
| Recording | emulator console WebM, 1080 × 2400, 24 fps, one per episode |
| Accounting | [`raw/d1e76b71…/attempts.jsonl`](../results/raw/d1e76b71df9d42839743a68054acd00a/attempts.jsonl): 18 started, 18 finished, 18 evaluated |
| Code for a rerun | tag [`v1.0.0`](https://github.com/felixapel/agentic-ai-group-project/releases/tag/v1.0.0). Later code changes (from the Windows file-retry fix, commit `b622aa0`, on) change the source hash, and the runner refuses the frozen manifest on them. |
| Series 2 | manifests, source hash `8b8d229c…`, collections and accounting in [results/series2](../results/series2/README.md#how-runs-were-counted); model identity 273 of 273 exact; code for a rerun: tag [`v1.1.0`](https://github.com/felixapel/agentic-ai-group-project/releases/tag/v1.1.0). Besides the two changes, the series-2 code adds the confirmation phase and the Windows fix for #14 (retries in the supervisor's file handling); neither changes what the agent does. |
| Series 3 | manifests `data/series3_*_inputs.json` (SHA-256 `a49654d2…`, `6c29f2b7…`), source hash `2162a492…`, protocol committed and tagged before the first attempt; collections `0306b684…` and `e07c7619…`, 24 started, 24 evaluated; model identity 263 of 263 exact; code for a rerun: tag [`v1.4.0`](https://github.com/felixapel/agentic-ai-group-project/releases/tag/v1.4.0); videos: release [`v1.4.1`](https://github.com/felixapel/agentic-ai-group-project/releases/tag/v1.4.1) ([details](../results/series3/README.md#frozen-protocol)) |

## Limits

- **Three cases per task and variant.** Enough to describe these cases, not to estimate a
  success rate, to rank variants or to show a difference between them either way.
- **The v1.0.0 composite comparison is confounded.** Paired episodes did not start from
  identical app state (see [failure-analysis.md](failure-analysis.md#the-confound-markor-remembers-the-last-extension)).
  Series 2 removes this confound.
- **One model, one effort level, one prompt per series.** Series 2 changed two things at once,
  so it cannot attribute its result to either.
- **Only seeds 301–303 were unseen, and only in series 2.** Seeds 201–203 in series 2 are the
  v1.0.0 cases again, so they are a before/after on identical inputs, not a held-out test. By
  series 3 both seed sets had been examined and rerun, so series 3 measures rerun behaviour on
  known cases.
- **Series 3 changed several things at once.** Its one changed outcome cannot be credited to the
  transcript, the progress list, the `complete` wording or the gate, and the gate refused nothing.
- **A PASS is not literal text equality.** At AndroidWorld `2dfc5ca` the note text and the SMS
  text are compared with `fuzzy_match` (case-insensitive, similarity ratio of at least 0.9); the
  file name must match exactly, and so must the phone number apart from dashes and spaces
  ([evaluation.md](evaluation.md#vocabulary)).
- **Failure classes are recorded; full playback is not complete.** A teammate recorded the class
  of all eight episodes that did not pass (PR #40), after watching one of them in full and the
  key steps of the other seven. The project's protocol of watching every video in full (a
  stricter rule than the course's) is not done for the rest. See
  [failure-analysis.md](failure-analysis.md#recorded-annotations).
- **"Agent claimed done" is not success.** All 18 v1.0.0 episodes claimed completion; 12 were
  complete. In series 2, 24 claimed it and 23 were; in series 3, 24 and 24.
