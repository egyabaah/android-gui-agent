# Failure analysis

Every episode that did not pass is traced to its **first divergence**: the first step where the
episode left every path to success. Step numbers and video times link to the episode pages in
[results/episodes](../results/episodes/README.md), which show every screen and every step.

Failure classes are the course's five: `grounding`, `too_early`, `lost_value`, `wrong_app` and
`false_done`. They were first proposed from the traces. For all eight Claude Haiku 5.5 episodes
that did not pass (six v1.0.0 composite episodes, one series-2 episode, one development
episode), a teammate, Fiorella Medina, checked them against the videos and recorded the class,
the first divergence step, a video time and a note in the annotations CSVs
([results/annotations.csv](../results/annotations.csv), PR #40); the run logs show them.

What that review covered: she watched one episode in full (v1.0.0 composite 201, baseline) and
the key steps of the other seven, with the videos checked against `SHA256SUMS`. The project's
own protocol ([CONTRIBUTING.md](../CONTRIBUTING.md#reviewing-a-run-video)) asks for full
playback of every video; the course asks for a recording of every run and one class per run.
Full playback of the remaining videos, including the passing and the confirmation episodes, has
not been recorded. The Qwen development class further down is still only proposed.

## Final runs: one lost dot, six partial scores

All 12 Contacts and Markor episodes passed. None of the six composite episodes
(`MarkorCreateNoteAndSms`) passed in full. Each scored PARTIAL (0.5): the SMS was sent with the
right text to the right number, but the note's file name was wrong. The verifier logs only the
mean of its two halves (note and SMS); with the wrong file name the note half cannot pass, so
the 0.5 is the SMS half.

The file name has two fields in Markor's new-file dialog: a name and an extension that includes
its dot (`.md`). `input_text` replaces a field's whole content. So typing `txt` into the
extension field makes the file `kind_tiger_arURtxt` instead of `kind_tiger_arUR.txt`.

| Episode (run order) | Needed | Extension field showed | Agent typed into it | File created | Score |
| --- | --- | --- | --- | --- | --- |
| [Markor 201, evidence_state](../results/episodes/final/MarkorCreateNote-201-evidence_state.md) | `.txt` | `.md` | `.txt` | correct | PASS |
| [Markor 201, baseline](../results/episodes/final/MarkorCreateNote-201-baseline.md) | `.txt` | `.txt` (left over) | nothing | correct | PASS |
| [Markor 202, baseline](../results/episodes/final/MarkorCreateNote-202-baseline.md) | `.md` | `.txt` (left over) | `.md` | correct | PASS |
| [Markor 202, evidence_state](../results/episodes/final/MarkorCreateNote-202-evidence_state.md) | `.md` | `.md` (left over) | nothing | correct | PASS |
| Markor 203, both variants | `.md` | `.md` | nothing | correct | PASS |
| [Composite 201, baseline](../results/episodes/final/MarkorCreateNoteAndSms-201-baseline.md) | `.txt` | `.md` | **`txt`** (no dot) | `kind_tiger_arURtxt` | PARTIAL |
| [Composite 201, evidence_state](../results/episodes/final/MarkorCreateNoteAndSms-201-evidence_state.md) | `.txt` | **`txt`** (left over) | nothing | `kind_tiger_arURtxt` | PARTIAL |
| [Composite 202, evidence_state](../results/episodes/final/MarkorCreateNoteAndSms-202-evidence_state.md) | `.md` | **`txt`** (left over) | **`md`** (no dot) | `sure_yacht_editedmd` | PARTIAL |
| [Composite 202, baseline](../results/episodes/final/MarkorCreateNoteAndSms-202-baseline.md) | `.md` | **`md`** (left over) | nothing | `sure_yacht_editedmd` | PARTIAL |
| [Composite 203, baseline](../results/episodes/final/MarkorCreateNoteAndSms-203-baseline.md) | `.md` | **`md`** (left over) | nothing | `b98q_clever_catmd` | PARTIAL |
| [Composite 203, evidence_state](../results/episodes/final/MarkorCreateNoteAndSms-203-evidence_state.md) | `.md` | **`md`** (left over) | nothing | `b98q_clever_catmd` | PARTIAL |

The development seeds all asked for `.md`, which is Markor's default, so this never came up
before the freeze. Seed 201 was the first case that needed `.txt`.

### Recorded annotations

The reviewer's record in [results/annotations.csv](../results/annotations.csv) (Fiorella
Medina, PR #40). The steps match the ones proposed from the traces. "Step start" is the step's
time on its episode page; the reviewer's video time is where the divergence was marked in the
video, a few seconds later in every case. Composite 201 baseline was watched in full, the other
seven at their key steps. Issue #4 was closed with this record, but full playback of every
video, which #4 asked for, is not complete ([evaluation.md](evaluation.md#requirements-checklist)).

| Episode | First divergence | Step start | Reviewer's video time | What happened | Class |
| --- | --- | --- | --- | --- | --- |
| Composite 201, baseline | step 4 | 00:17 | 00:25 | typed `txt` over `.md` | `lost_value` |
| Composite 201, evidence_state | step 4 | 00:25 | 00:28 | pressed OK with the leftover `txt` | `lost_value` (leftover state) |
| Composite 202, evidence_state | step 5 | 00:31 | 00:43 | typed `md` over the leftover `txt` | `lost_value` (leftover state) |
| Composite 202, baseline | step 4 | 00:19 | 00:22 | pressed OK with the leftover `md` | `lost_value` (leftover state) |
| Composite 203, baseline | step 5 | 00:21 | 00:24 | pressed OK with the leftover `md` | `lost_value` (leftover state) |
| Composite 203, evidence_state | step 4 | 00:20 | 00:24 | pressed OK with the leftover `md` | `lost_value` (leftover state) |

All six also ended with `complete` while the note was wrong, which is `false_done` behaviour;
the class comes from the first divergence.

### The first divergence: composite 201, baseline (PARTIAL 0.5)

**Step 4, video 00:17.** The dialog shows the name `my_note` and the extension `.md`. The goal
asks for `kind_tiger_arUR.txt`. In step 3 the agent typed `kind_tiger_arUR` into the name field,
then in step 4 it typed `txt` into the extension field. Without the dot, Markor saved
`kind_tiger_arURtxt`. The agent opened that file in step 12 (01:13), sent the SMS, and
declared success in step 23. Baseline writes no reasoning, so the trace cannot show whether it
registered the name; its actions never tried to change it.

**Class: `lost_value`** (proposed from the trace, recorded by the reviewer). The requested file
name was split across two fields and its dot was lost on the way. The agent's later `complete` is a `false_done` as well, but the class is
taken from the first divergence.

### The confound: Markor remembers the last extension

AndroidWorld resets the apps' **data** for each task: it deletes Markor's files and the SMS
history. It does not reset Markor's **settings**, and the new-file dialog pre-fills the
extension used last. So every Markor episode started with the extension the previous episode
left behind (the "left over" rows above).

From composite 201 baseline on, that leftover had no dot. All five composite episodes after it
started from a wrong value. Four typed only the name and kept it. One (202, evidence_state)
replaced `txt` with `md`, copying the dotless form it saw. One dropped dot in one episode
became six partial scores.

The mechanism is visible on the emulator itself. After the batch, Markor's settings file
(`shared_prefs/app.xml`) contained
`<string name="pref_key__new_file_dialog_lastused_extension">md</string>`: the dotless value
the last episode left.

What this means for the experiment:

- **The paired variants of a case did not start from identical screens.** The second episode of
  each pair inherited what the first one left. The task parameters were identical, but the app
  state was not. The alternating order (5 pairs baseline-first, 4 evidence-first) spreads the
  effect over both variants. It does not remove it.
- **The composite results are not six independent failures.** They are one agent error followed
  by a contaminated starting state. On this task the baseline vs `evidence_state` comparison
  carries no information about the variants.
- **Contacts and plain Markor are not affected in their outcome.** In two Markor episodes the
  leftover happened to be the right extension (201 baseline, 202 evidence_state); every Markor
  episode passed either way.

**Fixed in series 2**, not in this one: the code was frozen for v1.0.0. From series 2 on,
the worker removes the remembered extension before every Markor episode and records the value
it removed. See [Series 2](#series-2-the-fix-before-and-after).

### What `evidence_state` saw, and why it still said done

The `evidence_state` variant makes the model cite the screen elements it relies on and check its
own predicted postcondition each turn. In all three composite episodes it **noticed the
defect** and still declared success:

- **Composite 201, evidence_state.** First flagged in step 8 (01:06): *"The note's file name
  shows as kind_tiger_arURtxt, which differs from the requested kind_tiger_arUR.txt; I will
  check this before finishing."* It sent the SMS, went back to Markor, and in step 17 (03:03)
  wrote *"The name lacks the dot before txt, so I need to open the note to check its name"*. It
  opened the note's *File settings*, found only display options (step 20), shared the note and
  sent the SMS a second time (steps 23–30), and declared the task done in step 31 (05:38),
  citing the sent SMS.
- **Composite 202, evidence_state.** First flagged in step 7 (00:48): the name *"reads as
  sure_yacht_editedmd in the accessibility text, so the exact name should be verified later."*
  In step 17 (02:40): *"named sure_yacht_editedmd, which lacks the required dot before md"*. It
  searched *File settings* and the title bar for a rename (steps 18–22), then completed in
  step 24 (04:24): *"the exact .md filename could not be confirmed from the visible UI."*
- **Composite 203, evidence_state.** Flagged in step 5 (00:28), right after creating the file:
  *"The screenshot title reads b98q_clever_catmd with no dot before md, so the file was likely
  created with the wrong name."* It searched *File settings*, then repeated the new-file dialog
  with the same dotless name (steps 26–28, 04:35–04:58), which reopened the existing note. It
  sent the SMS a second time and completed in step 34 (06:27).

The agent looked for a rename option only inside the editor and its menus, and found none. It
never connected the missing dot to the extension field. Baseline writes no reasoning, so its
traces cannot show whether it noticed; none of its episodes tried to repair the name. The
repair attempts cost time: the composite `evidence_state` episodes
took a median of 355 s and 31 steps, against 99 s and 15 steps for baseline.

This is a useful finding for the variant: the register's text **surfaced** the missing dot, but
nothing in the loop **acted** on it. The model was free to call `complete` against its own
evidence. Whether a gate on the register would have changed that is the next question, and the
traces answer it with no.

### Would a completion gate have stopped these failures?

The gate in issue #17 would refuse `complete` while the register reports an unmet
postcondition. A gate on the **latest verdict** would not have fired in any of the five failed
`evidence_state` episodes. The register's verdict (`previous_postcondition`) rates only the
expectation of the step before. At the `complete` step of all five, it said `met`:

| Failed `evidence_state` episode | Verdict at the `complete` step | `not_met` verdicts in the episode |
| --- | --- | --- |
| Composite 201 (v1.0.0) | `met` (the SMS bubbles were on screen) | 8 of 31 |
| Composite 202 (v1.0.0) | `met` (the SMS thread's preview was on screen) | 6 of 24 |
| Composite 203 (v1.0.0) | `met` (the SMS bubbles were on screen) | 9 of 34 |
| `MarkorCreateNote` 201 (series 2) | `met` (the text was in the editor) | 0 |
| `MarkorCreateNote` 101 (development) | `met` (the text was in the editor) | 0 |

The missing dot sits in the free text of `reason` at step 8 of composite 201 and step 7 of 202,
where the verdict was still `met`; only at step 5 of 203 was the verdict itself `not_met`.

Two stricter versions of the gate would not help either:

- **Accumulating every `not_met` flag** misses the two `MarkorCreateNote` failures: they contain
  no `not_met` verdict at all, because the model took the text visible in the editor as proof.
- **Keeping every `not_met` for good** would also block episodes that recovered. In series 2,
  5 of the 11 passing `evidence_state` episodes contain at least one `not_met` verdict (composite
  201, 202 and 203 with 2, 3 and 1; confirmation 302 and 303 with 2 each) and still passed.

So a gate on the register as it is would not have fixed these failures. The gate built after
v1.3.1 (issue #17, and Emmanuel Gyabaah's issue #41;
[architecture](architecture.md#policy-variants-policypy)) therefore relies on neither: a
`not_met` opens an issue that the model can close only by citing a screen that shows the fix,
so recovered episodes are not blocked, and `complete` needs a checklist whose values, including
the goal's file name and phone number, are checked in code against current screen elements. A
cited `b98q_clever_catmd` does not show `b98q_clever_cat.md`. It would not have stopped the two
`MarkorCreateNote` failures either: it checks that values were shown, and the unsaved text was
shown in the editor. It was merged in `v1.4.0` and measured in
[series 3](#series-3-no-failure-and-no-refusal): it checked 12 claims and refused none. (An
earlier version also ran in a development replication on one Mac,
[mac-replication](mac-replication.md), where it refused nothing either.)

## Series 2: the fix, before and after

The v1.0.0 analysis found one agent error, the dropped dot, and one gap in the harness:
Markor's remembered extension. Series 2 changed both and measured again. v1.0.0 stays as
published; series 2 has its own code (tag `v1.1.0`), frozen inputs and results
([results/series2](../results/series2/README.md)).

| Change | What it does |
| --- | --- |
| **Settings reset** (harness) | Before every Markor episode, the worker stops Markor and removes `pref_key__new_file_dialog_lastused_extension` from `shared_prefs/app.xml`. Every new-file dialog opens with Markor's default, `.md`. The removed value goes into the attempt's `result.json` (`app_settings_reset`). |
| **Exact-value rule** (prompt, both variants) | *"Type values exactly as the goal gives them, including case and punctuation. When a value is split across fields, such as a file name and its extension, each field must hold its exact part, e.g. ".txt" with its leading dot."* |

Besides these two, the code since v1.0.0 adds the confirmation phase (seeds 301–303) and the
Windows file-retry fix (commit `b622aa0`: retries in the supervisor's file handling). Neither
changes what the agent does.

The reset rewrites the settings file in place. Its first version used `sed -i`, which writes a
new file. Written by root, that file got the SELinux (Android's access control) level `s0`
without Markor's categories, so Markor could not have opened it. The live check on the AVD
before the freeze caught this; the final version keeps the file's label and every other
setting, and the dialog then shows `.md`.

### The same 18 cases, before and after

`data/series2_final_inputs.json` holds the 18 v1.0.0 cases with identical parameter hashes,
seeds, pair order and configuration. Only the code differs. The batch ran on 8 Oct 2026 from
06:11 to 06:42 CEST; all 18 attempts started once and were scored.

| Task | v1.0.0 `baseline` | v1.0.0 `evidence_state` | Series 2 `baseline` | Series 2 `evidence_state` |
| --- | --- | --- | --- | --- |
| `ContactsAddContact` | 3/3 | 3/3 | 3/3 | 3/3 |
| `MarkorCreateNote` | 3/3 | 3/3 | 3/3 | 2/3, 1 FAIL |
| `MarkorCreateNoteAndSms` | 0/3, 3 × 0.5 | 0/3, 3 × 0.5 | **3/3** | **3/3** |

The composite episodes in run order. "Reset removed" is what the episode before had left in
the dialog; without the reset, it would have been pre-filled.

| Composite episode | Needed | v1.0.0: dialog showed → agent typed | v1.0.0 | Series 2: reset removed | Series 2: dialog showed → agent typed | Series 2 |
| --- | --- | --- | --- | --- | --- | --- |
| [201 baseline](../results/series2/episodes/final/MarkorCreateNoteAndSms-201-baseline.md) | `.txt` | `.md` → **`txt`** | 0.5 | `.md` | `.md` → `.txt` | **1.0** |
| [201 evidence_state](../results/series2/episodes/final/MarkorCreateNoteAndSms-201-evidence_state.md) | `.txt` | **`txt`** → nothing | 0.5 | `.txt` | `.md` → `.txt` | **1.0** |
| [202 evidence_state](../results/series2/episodes/final/MarkorCreateNoteAndSms-202-evidence_state.md) | `.md` | **`txt`** → **`md`** | 0.5 | `.txt` | `.md` → nothing | **1.0** |
| [202 baseline](../results/series2/episodes/final/MarkorCreateNoteAndSms-202-baseline.md) | `.md` | **`md`** → nothing | 0.5 | `.md` | `.md` → nothing | **1.0** |
| [203 baseline](../results/series2/episodes/final/MarkorCreateNoteAndSms-203-baseline.md) | `.md` | **`md`** → nothing | 0.5 | `.md` | `.md` → `.md` | **1.0** |
| [203 evidence_state](../results/series2/episodes/final/MarkorCreateNoteAndSms-203-evidence_state.md) | `.md` | **`md`** → nothing | 0.5 | `.md` | `.md` → nothing | **1.0** |

- **Every file got its requested name.** Every series-2 dialog opened with `.md`. Each
  composite episode sent the SMS once (v1.0.0: twice in two episodes) and finished in 15 or 16
  steps.
- **`evidence_state` no longer pays for repairs.** Its composite episodes took a median of
  15 steps and 151 s (v1.0.0: 31 steps and 355 s); baseline took 15 steps and 102 s.
- **What series 2 cannot separate.** Both changes were applied together, so series 2 cannot
  say how much each one contributed. The first composite episode isolates the agent error
  best: its dialog showed `.md` in both series; v1.0.0 typed `txt`, series 2 `.txt`. One
  episode cannot tell whether the rule or chance made that difference. The reset's part is
  structural: paired variants now start from the same screen. This time every value it removed
  had its dot, so the leftovers would not have been dotless anyway.

### Held-out confirmation: seeds 301–303

Six composite episodes on cases no fix was tuned on, run right after the final cases:
**6/6 PASS** ([summary](../results/series2/confirmation/summary.md),
[episodes](../results/series2/episodes/README.md)). These are the only unseen episodes of the
study. Seeds 201–203 in series 2 are the v1.0.0 cases again, so they are not held-out and say
nothing about generalisation.

| Seed | Needed | `baseline`: dialog showed → agent typed | `evidence_state`: dialog showed → agent typed | Steps (b / e) |
| --- | --- | --- | --- | --- |
| 301 | `sharp_owl_O6Mh.md` | `.md` → nothing: PASS | `.md` → nothing: PASS | 15 / 13 |
| 302 | `fair_igloo_edited.md` | `.md` → nothing: PASS | `.md` → nothing: PASS | 15 / 16 |
| 303 | `backup_silly_penguin.txt` | `.md` → `.txt`: PASS | `.md` → `.txt`: PASS | 16 / 17 |

Seed 303 is the held-out test of the dot: both variants typed `.txt` with it. Every episode sent
the SMS once.

Across series 2 the agent typed an extension in 7 episodes, every time with its dot. In v1.0.0
it typed one in 4 episodes, and 2 of those lost the dot; one of the two copied a dotless
leftover from the dialog.

### The one new failure: done before saving

[MarkorCreateNote 201, evidence_state](../results/series2/episodes/final/MarkorCreateNote-201-evidence_state.md):
FAIL (0), 7 steps, agent claimed done. The dialog part was right (`.txt` typed, file
`kind_tiger_arUR.txt`). In step 6 the agent typed the text into the editor, and in **step 7
(00:55)** it declared success: *"The Markor editor title at index 0 reads kind_tiger_arUR, and
the editable text area at index 8 contains 'You can't make an omelette without breaking a few
eggs.' The requested note name and content are both visible."* It never tapped Save or left the
editor, so the file stayed empty. v1.0.0's run of the same case tapped Save in step 8 and
passed.

**Class: `false_done`** (recorded by the reviewer, step 7, 00:55), the same failure as in
[development](#development-declared-done-before-saving). Neither series-2 change addresses it.
With Claude Haiku 5.5 it has happened twice, both times on `evidence_state`; with two cases
that is a pattern to watch, not a finding.

## Series 3: no failure and no refusal

Series 3 ([results](../results/series3/README.md)) passed all 24 cases, so it has no failure to
classify. Its one changed outcome is the series-2 `false_done` above: in series 3,
`MarkorCreateNote` 201 `evidence_state` tapped Save at step 7 and claimed done at step 8. Its
checklist cited the file name in two halves (the stem from the editor title, `.txt` from the
new-file dialog) and the note text from the editor. One episode cannot show why it saved this
time, and the gate would also have passed the unsaved version.

The 11 recorded agent errors in series 3 each cost one slot of the error budget, and none ended
an episode:

- 4 `baseline` answers with an `input_text` action but no element index;
- 4 `evidence_state` answers without evidence indices;
- 2 coordinate taps refused as stale;
- 1 action refused because the screen had changed since it was observed.

They are the same kinds the harness refused in series 2 and on the Mac, and every episode with
one still passed.

## Mac replication: series 2 against series 3

The series-2 cases also ran on one Apple Silicon Mac with the series-2 and the series-3 code
(8 Oct 2026, development, not pooled with the published series). Its failures, with proposed
classes pending video review, are in [mac-replication.md](mac-replication.md#failures). In short:
with animations on, slow screen transitions made both code versions repeat taps until the error
budget ran out (`too_early`). With animations off, series 2 lost three composite episodes to
coordinate taps the pixel guard refused (`grounding`). Series 3 lost one: after sending the SMS
the agent went back to Markor to show the full file name for the gate's checklist, and
AndroidWorld's SMS check requires Simple SMS Messenger in the foreground (`wrong_app`).

## Development: declared done before saving

Claude Haiku 5.5,
[MarkorCreateNote 101, evidence_state](../results/episodes/development/MarkorCreateNote-101-evidence_state.md):
FAIL (0), 6 steps, agent claimed done.

**Step 6, video 00:47.** The agent created `fine_monkey_edited.md`, typed the text into the editor
in step 5, and declared success in step 6. Its evidence: *"EditText index 8 now contains 'Better
late than never.' The requested note content is visible."* The text was on screen but not in the
file: the agent never tapped Save or left the editor, so Markor had not written it. The verifier
reads the file and found it empty.

**Class: `false_done`** (recorded by the reviewer, step 6, 00:47). The baseline episode of the
same case tapped Save and passed.

The evidence register cannot catch this kind of error: the postcondition the verifier checks
(the file on disk) is not visible on the screen, and the screen did show the requested text.
Visible evidence is necessary, not sufficient.

## Development: the input loop (Qwen3.8-27B), before and after

A development-phase improvement, made before the model choice: both cases ran with identical
task parameters before and after one change. The project's documented before/after improvement
on the frozen cases is series 2 ([above](#series-2-the-fix-before-and-after)).

| Run | Case | Result | What happened |
| --- | --- | --- | --- |
| [4](../results/episodes/development/qwen-run4-MarkorCreateNote-101-baseline.md) | `MarkorCreateNote` 101 | FAIL (0), 14 steps | opened the new-file dialog, then tapped the name field again and again until the no-progress guard stopped it |
| [5](../results/episodes/development/qwen-run5-MarkorCreateNoteAndSms-102-baseline.md) | `MarkorCreateNoteAndSms` 102 | FAIL (0), 9 steps | the same loop |
| [6](../results/episodes/development/qwen-run6-MarkorCreateNote-101-baseline.md) | `MarkorCreateNote` 101 | PASS (1), 7 steps | after the fix |
| [7](../results/episodes/development/qwen-run7-MarkorCreateNoteAndSms-102-baseline.md) | `MarkorCreateNoteAndSms` 102 | PASS (1), 14 steps | after the fix; typed the note's text into the SMS from memory |

**First divergence: run 4, step 5 (video 00:29).** The model tapped the name field
instead of typing into it, then tapped it eight more times (steps 6–13). The no-progress guard
blocked the next tap (step 14) and stopped the episode. **Proposed class: `grounding`** (not reviewed; the Qwen runs have no annotations file): the
intent (enter the name) was right, but the model did not map it to the action that does it. The prompt named the action types but
never said what they do. AndroidWorld's `input_text` taps the field, clears it, types and
presses Enter.

**Fix:** one line per action type in the system prompt, for example *"input_text: taps the
editable element at index, replaces its content with text, then presses Enter; there is no need
to click the field first."* (commit `167c7b7`). It was the only change to the agent between runs 4–5 and
6–7.

Earlier development fixes (Contacts runs 1 → 3) are in
[evaluation.md](evaluation.md#development-runs).
