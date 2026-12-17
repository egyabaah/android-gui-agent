# Did Emmanuel's extension work? Results of the trial runs

Status on 15 October 2026, for runtime source SHA-256
`0e67be27d12ad9afde5986aa988689d74db9699f35f596abd37ca19110d8a99e`. That runtime is Emmanuel
Gyabaah's PRs #62–#66 plus three later fixes. This page gives the evidence in plain terms; the full
records, IDs and hashes are in the [validation note](course/emmanuel-submission-validation.md).

## Short answer

- **The original three course tasks still pass with Emmanuel's changes.** All six trial runs
  (both variants) scored 1.0. In `evidence_state`, the completion gate accepted each correct
  claim on the first try.
- **His new Expense task works end to end, and the agent solved it once.**
  - `baseline` passed (1.0).
  - `evidence_state` failed (0.0). It opened Markor or Pro Expense 31 times (30 switches between
    them) until its 60-action budget ran out, with one of the two expenses saved.
- **His new OsmAnd task runs, but the agent did not solve it here.** Both variants scored 0.0
  and ended at the limit of three errors.
  - The harness refused indexed taps because the screen changed between observation and tap.
    The trace does not show why the screen changed.
  - `evidence_state` also made two errors in its own evidence register.
- **Three defects were found in review and fixed before the trial runs.** Each fix came with a
  test that failed before it. Two of the defects were in the new code (#63 and #64). One was a
  gap in the existing credential guard. All ten runs used the corrected code.
- **Several new features were never triggered in these runs**, so they are untested live:
  - the first-infeasible retry;
  - accent feedback;
  - cross-app value provenance;
  - a positive unsourced-typing alert.

These are **ten development trial runs, not the formal Series 4**. Each task and variant ran
once, on development seed 101, with Claude Haiku 5.5 on the Linux reference host. One run per
case cannot give a success rate or show that one variant is better than the other.

The formal Series 4 has **not** started. It is 36 episodes on seeds 201–203 and 301–303; see the
[protocol](series4-protocol.md).

## The ten trial runs (D01–D10)

All ten passed the engineering checks: complete trace, recording, official verifier score and
device cleanup. No action had an uncertain outcome. Nobody has watched the videos in full yet.

| Run | Task | New task? | Variant | Official result | Steps | How it ended |
| --- | --- | --- | --- | --- | ---: | --- |
| D01 | Contacts: add a contact | no | baseline | **PASS** (1.0) | 7 | agent said done |
| D02 | Contacts: add a contact | no | evidence_state | **PASS** (1.0) | 7 | done; gate passed first claim |
| D03 | Markor: create a note | no | evidence_state | **PASS** (1.0) | 7 | done; gate passed first claim |
| D04 | Markor: create a note | no | baseline | **PASS** (1.0) | 8 | agent said done |
| D05 | Markor note + SMS | no | baseline | **PASS** (1.0) | 13 | agent said done |
| D06 | Markor note + SMS | no | evidence_state | **PASS** (1.0) | 13 | done; gate passed first claim |
| D07 | Expense from Markor | yes | evidence_state | **FAIL** (0.0) | 60 | UI-action budget; 31 app openings; one of two expenses saved |
| D08 | Expense from Markor | yes | baseline | **PASS** (1.0) | 24 | agent said done; both expenses logged |
| D09 | OsmAnd track | yes | baseline | **FAIL** (0.0) | 29 | error budget: 3 indexed taps refused, screen changed (steps 2, 26, 29) |
| D10 | OsmAnd track | yes | evidence_state | **FAIL** (0.0) | 21 | error budget: 1 refused tap (step 2), 2 evidence-register errors (steps 4, 21) |

In total there were 7 passes and 3 failures, all on the two new tasks.

According to the trace review, the failures were not caused by any of these:

- a crash or a verifier error;
- a wrong final claim;
- a bug in Emmanuel's checks.

All four "screen changed" refusals came from the indexed-target check that already existed on
`main`. D10's two register errors were also caught by checks that already existed on `main`:

- Step 4 was a coordinate tap on the speed-camera dialog's "Keep active" that cited no element.
- Step 21 ("Resolved issue 16 is not an open issue") re-listed an issue the model had already
  closed at step 19.

## Each feature: did it work?

The verdicts used below:

- **worked:** seen working in a trial run.
- **not triggered:** the situation never arose, so it is untested live.
- **fixed:** a defect was found in review and corrected.

| Feature (PR, commit) | What the trial runs show | Verdict |
| --- | --- | --- |
| Expense task, task-parameter serialization (#62, `29fc7a6`) | D07 and D08 set up, ran and were scored by the official verifier | worked |
| OsmAnd task, exploration apps (#62, `7c961ce`) | D09 and D10 set up, ran and were scored | worked (task unsolved) |
| Progress notes for values needed in another app, fill every field (#62, `a889bc9`) | D08 wrote 12 notes and logged both expenses; D07 wrote 41 notes but kept switching apps | mixed |
| Loop alerts (#62, `43a34a7`) | D07: alerts on 40 of 60 steps (32 app-switch, 30 same-screen). The model paused switching at steps 34–38 and saved the first expense, then resumed at step 39 | worked as a warning; one run cannot show whether it changes behaviour |
| Scroll inside an element (#62, `43a34a7`) | Used in D07 (1), D08 (2) and D10 (1), none refused | worked |
| Pixel-aware progress, visual fingerprint (#63, `4c0cfbc`) | Recorded on every step of all ten runs; no false "no progress" stop | worked |
| Coordinate tap check (#63, `4c0cfbc`) | Two coordinate taps (D09, D10), both allowed; review found a small-target gap | fixed in `b8b89c1` |
| Wait for the screen to settle (#63, `463f284`) | Part of every observation; OsmAnd still had four indexed-target refusals (D09: 3, D10: 1) from the existing check | not enough to prevent them; effect not measured |
| Feedback when typed accents are lost (#63, `c7e1d50`) | No accented text in seed 101 | not triggered |
| Completion gate accepts values read in another app (#64, `816d159`) | D07 never claimed done | not triggered; defect fixed in `6ad9204` |
| Leave selection markers out of copied values (#63 `4c0cfbc` prompt; #64 `c4eb31e` test) | D08 passed; the rule cannot be credited on its own | consistent with D08 |
| First "infeasible" returned once (#64, `2d21a8a`) | No run claimed infeasible | not triggered |
| Alert for typed values with no source (#64, `2d21a8a`) | Checked 17 typed values in the `evidence_state` runs; no false alerts, no positive case | not triggered (positive case); refused-typing cutoff fixed in `6ad9204` |
| Keep unsaved work; confirm a form only when complete (#64, `45cac82`) | Prompt rules; no run isolates their effect | not measurable here |
| App skills and the OsmAnd skill (#65, `8d9b923`, `13aa2f3`) | Added to D09 and D10, both of which failed | not shown to help here |
| OsmAnd exploration account (#66) | Emmanuel's own runs on a Mac; raw logs not in the repository | author-reported |

## Emmanuel's own OsmAnd runs compared with these trial runs

In [his account](osmand-exploration.md), with the skill, run 7 passed 3 of 3 seeds (101–103)
in `baseline` and 1 of 3 in `evidence_state`. His logs and videos are not available, so these
numbers cannot be checked. These trial runs differ from his in three ways:

- the host: Linux x86-64 instead of his arm64 Mac;
- the code: hash `0e67be27` instead of `652b16b0`, which adds the stricter tap check from `b8b89c1`;
- the attempts: a single one per variant.

So D09 failing seed 101 neither confirms nor refutes his `baseline` result.

The `evidence_state` failure **matches what he described**. His run-7 `evidence_state` also
failed seed 101, with the same three kinds of error:

- a "Keep active" coordinate tap that cited no element (D10's step 4 is the same tap);
- a resolved issue that was no longer open;
- a stale screen.

`baseline` (D09) stopped on three stale-screen refusals.

Both runs point to one limit to decide on before Series 4. Each refusal uses one of only three
error slots, and the OsmAnd budgets raise steps and actions but not errors.

## Defects found in review and fixed

| Fix | Code it corrects | Problem | Evidence |
| --- | --- | --- | --- |
| `8ab5461` | The existing provider credential guard. AndroidWorld's ASCII typing predates #63, but #63's `typed_as` result could carry the converted key | A key written in fullwidth or escaped characters could become the real key after the device's ASCII conversion | 28 failing subcases before, all pass after |
| `6ad9204` | #64's provenance cutoff (`816d159`, `2d21a8a`) | A typing action refused before it was sent still counted as typing, so a later real reading was rejected | 5 failing tests before, all pass after |
| `b8b89c1` | #63's coordinate tap check (`4c0cfbc`) | A 20×20 target that moved 30 px could still be tapped | 1 failing subcase before, all pass after |

Felix made all three fixes as separate commits (Codex-assisted, independently reviewed).
Emmanuel's original commits are unchanged.

## What is still unknown

- **Success rates:** how often either variant succeeds on the new tasks, and whether the
  OsmAnd skill helps. That needs the formal Series 4 or more seeds.
- **Untriggered features:** whether they work live.
- **Video review:** nobody has watched the ten videos in full. The engineering review looked
  at screenshots, not the full recordings.
- **Comparison with Series 3:** the comparison tool exists (`scripts/compare_series.py`), but
  there are no Series 4 episodes to compare yet.
