# Mac replication: series 2 and series 3 on the same machine

On 8 Oct 2026 the 24 frozen series-2 episodes (12 task and seed cases, each in both variants)
ran twice on one Apple Silicon Mac: once with the
series-2 code (tag `v1.1.0`) and once with the series-3 code (branch
`feat/agent-memory-and-completion-gate`, commit `c694641`). The model, budgets, emulator and task
parameters were the same; only the agent code differed. These are development results from a
second environment. They do not replace the published Linux numbers and are never pooled with
them. "Series 3" on this page means that Mac run of commit `c694641`. The Linux Series 3 ran
later on the merged code with the review fixes (tag `v1.4.0`), in
[results/series3](../results/series3/README.md); its code differs from `c694641`, so the two are
not the same experiment either.

Generated tables: [results/mac-replication](../results/mac-replication) (`gui-agent report` and
`scripts/episode_pages.py`, copied unchanged). Run folders, videos and traces are local to the
Mac (`runs/mac-replication`, `runs/mac-replication-2`) and not published. No archive of the
manifests, attempt ledgers, per-attempt results and traces has been shared, so these numbers are
author-reported: the tables are consistent with each other, but their source traces, the order
of freeze and runs, and the cache figures below are not independently audited.

After commit `970a572` (the final-app rule), the author also reports nine successful
`evidence_state` composite checks on the Mac (seeds 101–103, 201–203 and 301–303). Those are
development checks, not part of this comparison, and not audited from raw evidence either.

## What series 3 changes

| Change | What it does | Docs |
| --- | --- | --- |
| Append-only transcript | Every earlier step is replayed: its screen as text, then the model's own answer. Replaces the 12-step history | [architecture](architecture.md#the-step-loop-agentpy) |
| Progress list | The harness keeps the model's progress notes for the whole episode | [architecture](architecture.md#the-step-loop-agentpy) |
| Completion gate (`evidence_state`) | `complete` is checked in code: no open `not_met` issue, and a checklist of the goal's values, each shown by a current, cited screen element | [architecture](architecture.md#policy-variants-policypy) |
| Prompt caching | The stable transcript prefix is cached; Anthropic gets explicit cache marks | [providers](providers.md#prompt-caching) |

## Setup and how it differs from the reference host

| | Reference host (published series) | This replication |
| --- | --- | --- |
| Machine | Linux x86-64 with KVM | Apple M5 Mac, macOS |
| System image | `android-33;google_apis;x86_64` | `android-33;google_apis;arm64-v8a` |
| Emulator | 37.2.12 | 37.2.12 (36.6.11 refused the 4-hour recording limit) |
| Animations | not changed | first run: on; second run: off (all three scales 0) |
| gRPC logging | default | `GRPC_VERBOSITY=ERROR` for both code versions ([why](setup.md#troubleshooting)) |

Series 2 ran from a git worktree at `v1.1.0` with its frozen manifests. Series 3 needed new
manifests for its new source hash. They were frozen with the same command and match the series-2
manifests case by case: the same 24 episodes, identical parameter hashes, the same pair order and
the same configuration.

## Results

### Second run, animations off (the comparison)

| Episodes | Series 2 (`v1.1.0`) | Series 3 (`c694641`) |
| --- | --- | --- |
| Final seeds 201–203, 18 episodes | 15 PASS, 1 partial, 2 fail | **17 PASS, 1 partial** |
| Confirmation seeds 301–303, 6 composite episodes | 6 PASS | 6 PASS |
| **All 24** | **21 PASS** | **23 PASS** |
| `baseline` | 10 of 12 | 12 of 12 |
| `evidence_state` | 11 of 12 | 11 of 12 |
| Claimed done, verifier disagreed | 0 | 1 (see failures) |
| Ended by the 3-error budget | 2 | 0 |
| Cost at list price, every input token at full price | $0.38 | $0.51 |

- **Where the gain is.** The net gain of two is in `baseline`: two composite episodes that series 2
  lost now pass. `baseline` has no gate, so the gate did not cause them. Several changes reach
  `baseline` (the transcript with the model's own answers, the progress list, the prompt text
  that introduces both), and
  the series-2 failures were coordinate taps (see failures); this run cannot tell which change
  helped. `evidence_state` moved both ways and nets zero: composite 203 went from FAIL to PASS,
  composite 201 from PASS to PARTIAL.
- **The gate refused no completion claim.** It checked all 12 `evidence_state` claims and passed
  every one. It also passed the one claim the verifier scored 0.5: the
  agent had gone back to Markor to show the full file name, and AndroidWorld's SMS check needs
  Simple SMS Messenger in front (see failures). Its benefit is not shown by this run.
- **Repeated SMS:** none in either series. Every composite episode that sent its SMS sent it once.
- **Cost.** Series 3 sends more tokens, the replayed transcript, and 42% of its input tokens are
  cache reads (1.8M of 4.3M). The rest is 2.5M tokens (2.2M fresh, 0.3M written to the cache),
  against 3.3M fresh tokens for series 2, which uses no cache.
  `episode_pages.py` prices every input token at the full list price. With Anthropic's cache
  prices (reads 0.1×, writes 1.25×), the usage fields in the traces put series 3 at about 9% below
  series 2. These cache figures were computed by hand from the Mac traces, which are not in the
  repository, so they cannot be re-derived from the published tables. For runs whose traces are
  available, `scripts/usage_breakdown.py` computes the same split and estimate
  ([providers](providers.md#prompt-caching)).

### First run, animations on (kept, not used for the comparison)

| Episodes | Series 2 | Series 3 |
| --- | --- | --- |
| Final seeds, 18 episodes | 16 PASS, 1 partial, 1 fail | 14 PASS, 2 partial, 2 fail |
| Confirmation, 6 episodes | 0 PASS, 3 partial, 2 fail, 1 aborted | not run: the emulator lock was quarantined |
| Cost at list price | $0.40 | $0.34 |

With animations on, the Mac emulator finished screen transitions after the agent had already
observed the screen. The model saw the old screen and repeated its last tap, and the stale-target
guard refused the repeat (correctly, as it prevented a double tap). Each refusal cost one of 3
error slots, so episodes ended on the error budget in both series. One confirmation episode was
stopped by the watchdog when a single screen read took longer than 10 s. This run measures the
environment more than the code, which is why the second run turned animations off.

## Failures

Proposed failure classes, read from the traces. A teammate must still confirm each one by
watching the video and filling the `annotations.csv` of its batch (reviewer and video timestamp),
as for the published series ([CONTRIBUTING](../CONTRIBUTING.md#reviewing-a-run-video)).

### Second run (animations off)

| Series | Case | Score | What happened | First divergence | Proposed class |
| --- | --- | --- | --- | --- | --- |
| 2 | composite 203, `baseline` | FAIL | Two waits, then the same coordinate tap three times. The pixel guard refused it at steps 4 and 5, because a coordinate tap needs an unchanged screen, pixels included; the no-progress check stopped the third at step 6 | step 4 | `grounding` |
| 2 | composite 202, `baseline` | PARTIAL | The note was saved. On the way to the SMS, two coordinate taps were refused as stale and one answer named an element that did not exist. Error budget | step 9 | `grounding` |
| 2 | composite 203, `evidence_state` | FAIL | An answer without its evidence indices, then two coordinate taps refused as stale. Error budget at step 7 | step 2 | `grounding` |
| 3 | composite 201, `evidence_state` | PARTIAL, claimed done | Created `kind_tiger_arUR.txt`, saved the exact text and sent it by SMS through Markor's Share menu (step 14). Then it opened Markor again (step 15) and claimed done from Markor's file list, which showed `File kind_tiger_arUR.txt` (step 16). The note check passed. The SMS check also requires Simple SMS Messenger in the foreground, so it failed | step 15 | `wrong_app` |

The three series-2 failures share one mechanism: taps by coordinate, not by element index. The
harness refuses a coordinate tap when any pixel has changed since the observation (a blinking
cursor counts), so on this emulator those taps fail where index taps do not. Series 2 tapped by
coordinate 7 times in this run, series 3 once. The Day 1 course slides recommend tapping by index
for the same reason.

The series-3 failure is a side effect of the gate's file-name rule. The goal's file name must be
covered by the checklist. The other five gated composite episodes cited the name from the editor
title and the extension from the new-file dialog, and ended in the SMS app. This one cited the full name from Markor's file
list, the only screen that shows `name.ext` in one element, so it went back to Markor, and the
episode ended in the wrong app. AndroidWorld's SMS check reads the foreground app
(`in_correct_app` in `sms_validators.py`), which the gate did not check then. Both ways to close
it were built after this replication, on the same branch: the evidence
instruction now asks the model to finish in the app where the task ends and to cite earlier
screens rather than navigate back, and the gate refuses `complete` when the app in front is not
the last app the goal names. The replication's numbers come from the code before that change.

### First run (animations on)

12 episodes did not pass: 8 in series 2 (2 final, all 6 confirmation, one of them aborted) and 4
in series 3 (all final; its confirmation did not run). All but two ended on the error budget,
mostly after stale-screen or stale-coordinate refusals of repeated taps; in 3 of the 10 an answer
without evidence indices also cost a slot (2 of the 3 errors in series-3 `MarkorCreateNote` 201).
Proposed class for those: `too_early` (the screen was observed before the previous action had
finished). The other two:

- **Series 2, `MarkorCreateNote` 201, `evidence_state`:** claimed done, verifier FAIL. Proposed
  `false_done`. The same case failed the same way in the published series 2
  ([failure analysis](failure-analysis.md#series-2-the-fix-before-and-after)).
- **Series 2, composite 303, `evidence_state`:** aborted by the watchdog (an observation took
  more than 10 s). An infrastructure stop, not an agent failure; no score.

### Found before the replication

These came up in single development episodes while series 3 was being built. Each was fixed
before the replication:

| Problem | Effect | Fix |
| --- | --- | --- |
| Emulator 36.6.11 accepts at most 30 minutes of recording | every episode stopped before its first step | emulator updated to 37.2.12 |
| Ollama's default 4,096-token context window | every request to the local Qwen model failed | `num_ctx` 32,768 (commit `67fae31`) |
| macOS gRPC notes in adb output | Markor's setup took an empty folder for a full one; the composite task never started | `GRPC_VERBOSITY=ERROR` for the worker (commit `f75c8d2`) |
| Gate compared `+18570839347` with `+1 857-083-9347` verbatim | a correct `complete` was refused twice, and the agent then gave up (verifier 1.0) | phone numbers compared by digits (commit `3eea8d6`) |
| Evidence-state schema pinned the observation ID | Anthropic's prompt cache was voided on every step (0 reads on 11 of 12) | schema made stable (commit `3eea8d6`) |
| Gate accepted a hint and old screens as evidence | the dotless `md` of v1.0.0 would have passed | hints never count, overwritten fields are stale (commit `c694641`) |

## What this supports, and what it does not

**Supports**

- On one machine, with everything else held equal, the series-3 code passed 23 of 24 episodes
  and the series-2 code 21 of 24. The net difference is in `baseline` composite episodes.
- The completion gate refused no completion claim on 12 gated episodes after its fixes.
- With animations on, the Mac emulator adds failures to both code versions. Turn animations off
  for any run on this setup.

**Does not support**

- A significant difference: 2 episodes out of 24, 3 trials per cell.
- Any claim about the published Linux results, or a pooled number.
- A benefit of the gate: it refused nothing here.
- Which series-3 change caused the `baseline` gain: several differ from `v1.1.0` at once.
- Provenance beyond the author's report: the raw evidence has not been shared (see above).

## Reproduce

```bash
# on the disposable emulator, once
adb -s emulator-5554 shell settings put global window_animation_scale 0
adb -s emulator-5554 shell settings put global transition_animation_scale 0
adb -s emulator-5554 shell settings put global animator_duration_scale 0
export GRPC_VERBOSITY=ERROR

# series 2: v1.1.0 code from a worktree, its frozen manifests
git worktree add ../wt-v1.1.0 v1.1.0
PYTHONPATH=../wt-v1.1.0/src python -m gui_agent run --phase final \
  --manifest data/series2_final_inputs.json --provider anthropic --model claude-haiku-5-5 \
  --reasoning-effort high --emulator-only --allow-task-data-reset --adb <path to adb>

# series 3: freeze the same cases for the new source hash, then run them
gui-agent freeze runs/mac-replication/series3_final_inputs.json --phase final \
  --provider anthropic --model claude-haiku-5-5 --reasoning-effort high
gui-agent run --phase final --manifest runs/mac-replication/series3_final_inputs.json \
  --provider anthropic --model claude-haiku-5-5 --reasoning-effort high \
  --emulator-only --allow-task-data-reset --adb <path to adb>
```

The confirmation phase runs the same way, with `--phase confirmation`,
`--tasks MarkorCreateNoteAndSms` and the confirmation manifests.
