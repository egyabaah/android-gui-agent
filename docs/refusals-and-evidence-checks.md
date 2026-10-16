# Checks of the refusal and evidence-rule fixes (16 October 2026)

Development runs, not a result: no frozen manifest and no series. They check the fixes on branch
`fix/refusals-and-evidence-rules`, which follow the next steps in
[osmand-exploration.md](osmand-exploration.md) ("Possible next steps", 1–3) and issue #67.

- **Host:** the arm64 Mac AVD `AgenticTum_Disposable`, all three animation scales at 0 (recorded in each
  run's environment metadata since the commit "record the emulator's animation scales with each run").
- **Model:** Claude Haiku 5.5, effort high, both variants.
- **Budgets:** course defaults for the three course tasks (80 steps, 60 UI actions); 160 steps,
  120 UI actions, 2400 s policy and 3000 s per attempt for `ExpenseAddMultipleFromMarkor` and
  `OsmAndTrack`, as in OsmAndTrack runs 6–7.
- **Code** is named by the source hash each run recorded (`code_sha256`, first 8 digits).

## What the branch changes

| Change | Commit title | From |
| --- | --- | --- |
| Answers and actions refused before reaching the device (stale screen, invalid answer, disabled target) cost a slot of a refusal budget of 10, not of the 3-slot error budget | refused answers and actions get their own budget | next step 3 |
| A tap by coordinates may cite the screenshot in `evidence_state` | a tap by coordinates may cite the screenshot in evidence_state | issue #67 |
| An issue resolved again is ignored; one never opened is still refused | an issue resolved again is ignored, not refused | next step 1 |
| Elements with no text and no description show their short view-ID name | name elements that show no text with their view ID | local qwen3-vl:4b runs that stalled on unlabeled buttons |
| The animation scales are recorded with each run | record the emulator's animation scales with each run | the Mac/Linux difference |
| A batch with `OsmAndTrack` is refused when OsmAnd's offline map is not on the device | refuse a batch when OsmAnd's offline map is not on the device | this check |
| Notes written as running text are copied; a marker's punctuation stays out of a value | copy notes written as running text, without the marker's punctuation | this check |
| Development may run fresh seeds 101–199 | development may run fresh seeds 101-199 | this check |

## Development seeds 101–103

Course tasks on seed 101 (`runs/check-refusals-course`, `f1ff932e`): **6 of 6**, 7–13 steps, no
error and no refusal.

`OsmAndTrack` (`runs/check-refusals-explore`, `f1ff932e`):

| Seed | Baseline | Evidence State |
| --- | --- | --- |
| 101 | PASS, 34 steps | PASS, 70 steps, 2 refusals |
| 102 | PASS, 28 steps, 1 refusal | PASS, 30 steps |
| 103 | PASS, 33 steps | PASS, 37 steps |

Evidence State passed 3 of 3, where run 7 passed 1 of 3. In seeds 102 and 103 it tapped a button by
coordinates citing only the screenshot, once each, which the old rule refused. No issue was resolved
twice. No episode had more than 2 refusals, so the old 3-slot error budget would have survived too.

`ExpenseAddMultipleFromMarkor`, before (`runs/check-refusals-explore`, `f1ff932e`) and after the two
note rules (`runs/check-expense-notes`, `4b327e98`), in steps:

| Seed | Baseline, before | Evidence State, before | Baseline, after | Evidence State, after |
| --- | --- | --- | --- | --- |
| 101 | PASS, 20 | PASS, 23 | PASS, 24 | PASS, 24 |
| 102 | FAIL, 29: notes "A need." and "Monthly recurring." | PASS, 39 | PASS, 26 | PASS, 55 |
| 103 | FAIL, 23: notes left empty | FAIL, 36: notes left empty | PASS, 23 | PASS, 46 |

Every seed's `my_expenses.txt` is a pipe table, and each marked row ends in "<note>. Reimbursable.".
On seed 102 Baseline left the marker out but kept its full stop on both notes. On seed 103 both
variants typed no note at all; why is not known. The commit message of the note rules says that seed
103 writes each record as running text, and the rule's example ("a note that follows a record's other
values in a sentence") follows from that. That diagnosis was wrong: seed 103 has the same pipe table.
After the rules all six episodes typed every note exactly. With one episode per cell, this does not
show that the rules caused it.

## Fresh seeds 121 and 158

Trials 21 and 58 were drawn with Python's `secrets.SystemRandom` before the run (development seed
= 100 + trial); nobody had looked at these seeds. All five tasks, both variants
(`runs/check-fresh-seeds`, `87c0b99b`):

| Task | Baseline | Evidence State |
| --- | --- | --- |
| Contacts, Markor note, Markor note and SMS | 6 of 6, 7–15 steps | 6 of 6, 7–14 steps |
| `OsmAndTrack` | 2 of 2: 31 steps (2 refusals), 67 steps (8 refusals) | 2 of 2: 40 steps (2 refusals), 55 steps (3 refusals) |
| `ExpenseAddMultipleFromMarkor` | 1 of 2 | 0 of 1, one attempt aborted |

- **The refusal budget decided two `OsmAndTrack` passes on seed 158.** Baseline's 8 refusals (7 stale
  screens or targets in OsmAnd, 1 disabled target) came at steps 3–63; the old budget would have ended
  the episode at step 23. Evidence State's third refusal came at step 52 of 55.
- **Expense did not carry over to these seeds as well.** Neither scored failure had an error or a
  refused action:
  - seed 121, Evidence State: Pro Expense's Education category was never reached in its scrolling
    category row, so the expense was saved under Entertainment, and both notes were typed as "Urgent."
    for "Urgent". The completion gate refused its claim at step 37 (issues from steps 18 and 19 were
    still open), the first "infeasible" was returned at step 43, and the second stood at step 47;
  - seed 158, Baseline: it found both records, then opened Markor and Pro Expense 67 times in all and
    spent the 120 UI actions;
  - seed 158, Evidence State: after 80 recorded steps (one refusal, at step 39) the worker exited
    during step 81 ("missing or invalid parent authority/inputs"), likely because the disk was nearly
    full; aborted, kept, not counted.

## The Pro Expense skill on the fresh seeds

The skill (commit "a Pro Expense skill: the add form, its sideways category row, the Recent list")
describes the add form, that the category row scrolls sideways and how to reach a later category,
and the Recent list. It holds no task value. Expense on seeds 121 and 158 with it
(`runs/check-expense-skill`, `df906cc2`):

| Seed | Variant | Without the skill (`87c0b99b`) | With the skill (`df906cc2`) |
| --- | --- | --- | --- |
| 121 | Baseline | PASS, 34 steps | PASS, 21 steps |
| 121 | Evidence State | FAIL: Education not reached, "Urgent." | PASS, 25 steps |
| 158 | Baseline | FAIL: 67 app openings, UI-action budget | FAIL: 80 app openings, UI-action budget |
| 158 | Evidence State | aborted, not counted | PASS, 74 steps |

- With the skill, Expense passed 3 of 4 on the fresh seeds, where it had passed 1 of 3 scored episodes
  without it. Evidence State on seed 121 reached the Education category, which it had not before.
- The remaining failure is not app knowledge. On seed 158 Baseline wrote both records correctly in a
  progress note at step 3. At step 4 it decided that the note "was not read from the file" because
  "only the first two lines" had been visible, and it went back to Markor to check, again and again.
  One possible cause, not yet tested: the history replays earlier screens as text with each element
  cut to 120 characters (`agent.observation_text`), so the file it read looks partial later.
- One episode per cell; the four cost $0.53.

## OsmAnd's offline map went missing twice

OsmAnd's offline map `Liechtenstein_europe.obf` was missing from the device in the morning,
although setup had reported success. Baseline then searched for 88 steps and claimed infeasible
(`runs/check-refusals-osmand`), so that episode measures the device, not the agent. It is kept and
not counted. The next episode was aborted by an emulator crash.

After setup restored the map, it was missing again before the second fresh-seed batch. The new check
stopped that batch before any task data changed; that batch left no run folder. Both times the map
was lost, a batch of course tasks had just run (08:59–09:10 and 11:30–11:53 UTC), while Expense
episodes ran before `OsmAndTrack` passes without losing it. So the course tasks are the stronger lead.
Still, in AndroidWorld the Markor and Expense cleanup clears only Markor's folder and the snapshot
restore only `/data/data`, never OsmAnd's `Android/data/net.osmand/files`, so the cause is still open.

## Totals and limits

- **Episodes:** 46 started and 44 scored by the official verifier. 37 count, of which 35 passed.
  - Development seeds: 6 course and 6 `OsmAndTrack` on `f1ff932e`, then 6 Expense on `4b327e98`;
    18 of 18 passed.
  - Fresh seeds: 17 of 19 passed.
  - Kept, not counted:
    - the first 6 Expense episodes on `f1ff932e` (3 of 6), superseded by the note rules;
    - the infeasible episode on the missing map;
    - the two aborted attempts.
  - The batch the map check refused started no episode.
  - The Pro Expense skill test adds 4 started and scored episodes, 3 passed, counted on their own.
- **Cost:** about $2.34 for the checks above and $0.53 for the skill test, with the Anthropic
  cache prices.
- **Limits:**
  - Two or three seeds per task, on the Mac AVD with animations off. The Linux reference host keeps
    animations on, where stale-screen refusals are more frequent.
  - The formal Series 4 (seeds 201–203 and 301–303, [protocol](series4-protocol.md)) has not run.
  - Nobody has watched the recordings in full.
