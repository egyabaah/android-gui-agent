# My contributions: a guided tour

Emmanuel Gyabaah. This page walks through what I changed in this project, why, where the code
is, and what the runs showed, including where a change did not help or was never triggered.
The agent loop, the harness and the course study's runs are Felix Apel's work; the rest of the team
is credited in the [README](../README.md#team).

To see every commit of mine: `git log --author="Emmanuel Gyabaah"`. Commits are named by title
below, not hash: the history was rewritten for publication (personal email addresses replaced),
which changed every hash. Issue and PR numbers (#29, #41, #67) refer to the private course
repository.

Pass counts come from AndroidWorld's official verifier on recorded episodes. Apart from Series 3
and Felix's trial runs, they are my own development runs: one to three seeds per task, and their
logs and recordings are not in this repository (`runs/` is not tracked), so they are my account and
show that something can work, not how often. Results from these runs are marked *(own runs)*.

## Contents

| # | Change | Main code | Evidence |
| --- | --- | --- | --- |
| 1 | [Agent memory: transcript, progress list, prompt cache](#1-agent-memory) | `agent.py`, `policy.py`, `providers/anthropic_messages.py` | Series 3: 24/24 |
| 2 | [Completion gate](#2-completion-gate) | `agent.py` | Series 3: 12 claims checked, none refused |
| 3 | [Two harder exploration tasks](#3-two-harder-exploration-tasks) | `tasks.py`, `scripts/setup_task_apps.py` | run and scored end to end; 12/12 on seeds 101–103 after fixes *(own runs)* |
| 4 | [Live-screen handling](#4-live-screen-handling) | `agent.py`, `android_env.py` | OsmAnd tap refusals 4 of 8 → 0 *(own runs)* |
| 5 | [Refusal budget](#5-refusal-budget) | `agent.py` | 2 OsmAnd passes the old budget would have stopped *(own runs)* |
| 6 | [Evidence-rule fixes and element names](#6-evidence-rule-fixes-and-element-names) | `agent.py`, `policy.py`, `android_env.py` | Evidence State OsmAnd 1/3 → 3/3 *(own runs)* |
| 7 | [App skills](#7-app-skills) | `skills/` | OsmAnd 1/3 → 3/3; Expense 1/3 → 3/4 *(own runs)*; not shown in Felix's trial runs |
| 8 | [Safeguards and tooling](#8-safeguards-and-tooling) | `device.py`, `tasks.py`, `scripts/trajectory.py` | one batch stopped before it ran on a broken device *(own runs)* |

## 1. Agent memory

**Problem.** Each step, the model saw the current screen and a summary of earlier steps, but not
its own earlier answers. It could not see what it had planned, so it repeated or contradicted
itself. I found this while reading traces (issue #41).

**Change.**
- An append-only transcript: every earlier step is replayed as the model's own answer plus the
  observation that followed (`agent.transcript_history`, `policy.transcript_messages`). Old
  screenshots are left out, and past a 200,000-character budget the oldest steps are dropped ten
  at a time.
- A progress list the harness rebuilds from the model's own notes on every step and never cuts
  (`agent.harness_status`), so values found in one app survive the trip to another. Before, the
  history held only the last 12 steps, and one episode re-sent an SMS it had sent 16 steps
  earlier.
- Prompt caching: the stable prefix (system prompt, earlier turns) is marked for Anthropic's cache
  (`providers/anthropic_messages.py`).

**Result.** Series 3, the same 24 frozen cases as Series 2, run by Felix on this code plus his
final-review fixes: **24 of 24** (Series 2: 23 of 24). Replaying the transcript raised input tokens
from 3.92M to 4.26M, but 43% were cache reads, so the series cost about $0.34 at cache prices,
against $0.46 for Series 2 (no cache)
([results](results.md#series-3-memory-and-a-completion-gate)).

**Limits.** Series 3 changed several things at once, and its one changed outcome cannot be credited
to any one of them.

## 2. Completion gate

**Problem.** In the course study, six of the eight failed episodes were `lost_value`: a value went
wrong on the way, such as a file name whose dot was lost, and the agent still claimed it was done.
Two were `false_done`: the text was on screen but never saved
([failure analysis](failure-analysis.md)).

**Change.** In `evidence_state`, a `complete` claim must pass a code check before it counts
(`agent.completion_gate_problems`):
- the model's checklist may not be empty, and must include every file name and phone number in the
  goal;
- each item must cite an element seen in this episode that shows the value, and that a later screen
  has not contradicted;
- no open issue (a failed expectation) may remain;
- the app the goal names last must be in front.

It reads only the goal text the agent already has, never task parameters or verifier state.

A refused claim is returned to the model with the reasons, at most twice; then the claim stands and
is marked overridden. Phone numbers compare by digits; after Series 3 I added that a value read
in another app before typing counts.

**Result.** In Series 3 the gate checked all 12 `evidence_state` claims and passed them. It refused
no correct claim, and none needed the override.

**Limits.** Its benefit is **not shown**: it never had to refuse a claim, and it checks shown values,
not saved ones, so it would have passed Series 2's one failure too.

## 3. Two harder exploration tasks

**Problem.** The course tasks (a contact, a note, a note and an SMS) were too easy to separate the
variants: both passed nearly everything.

**Change.** Two opt-in tasks with their apps and setup (`tasks.py`, and `scripts/setup_task_apps.py
--exploration-apps` to install the apps):
- `ExpenseAddMultipleFromMarkor`: find the two reimbursable records among 102 in a Markor note and
  log them in Pro Expense;
- `OsmAndTrack`: plan and save a route through 2–4 towns in the OsmAnd maps app (AndroidWorld
  complexity 12).

**Result.**
- Both run end to end and are scored by the official verifier, including in Felix's independent
  trial runs: there, Expense passed 1 of 2 and OsmAnd 0 of 2
  ([trial runs](emmanuel-extension-results.md#the-ten-trial-runs-d01d10)).
- In my later checks, after the fixes below, OsmAnd passed 6 of 6 on development seeds 101–103.
  Expense first passed 3 of 6; after two prompt rules for copying notes ("copy notes written as
  running text"), 6 of 6. My diagnosis behind those rules was wrong, and one episode per case does
  not show that they caused the change *(own runs,
  [checks](refusals-and-evidence-checks.md#development-seeds-101103))*.
- On fresh seeds the Expense task was harder: see [app skills](#7-app-skills).

## 4. Live-screen handling

**Problem.** OsmAnd broke assumptions that held for static apps
([exploration](osmand-exploration.md#what-the-harness-got-wrong-and-the-fixes)):
- a panned map changes only pixels, so the no-progress guard saw "no change" (issue #29);
- taps by coordinates were refused as stale, because the check wanted identical pixels and a live
  map never repeats them: 4 of 8 refused in run 1;
- the status bar's signal icon changed on its own, and menus appeared just after the screen was
  read.

**Change.**
- A coarse screenshot fingerprint (`android_env.visual_key`, 9 × 19 grey cells) used by the guard
  and taps, tolerating a blinking cursor (`agent.same_view`).
- Loop alerts in the harness status when the agent keeps switching apps or returning to the same
  screen (`agent.loop_alerts`). In Felix's trial runs they worked as a warning; one run cannot show
  whether they change behaviour.
- The tap check ignores the status bar and compares the picture overall plus a 128 px window under
  the finger. (Felix's review added a stricter 16 px check at the centre for small targets.)
- `observe()` reads the screen again, up to twice, until it settles.
- When the device drops accents from typed text (AndroidWorld types ASCII), the result says so
  (`android_env.device_typed`), so the model can fix the value.

**Result.** In OsmAnd run 3, no tap was refused (runs 1–2: 4 of 8 and 5 of 7) *(own runs)*. In
Felix's trial runs on the Linux host, indexed taps were still refused as stale (4 in two OsmAnd
runs), so waiting for the screen to settle was not enough there.

## 5. Refusal budget

**Problem.** An action refused before it reached the phone (a stale screen, an invalid answer, a
disabled button) cost one of only three error slots, so a long OsmAnd episode could end after three
harmless refusals.

**Change.** Such refusals raise `agent.ActionRefused` and count against their own budget of 10
(`GuiAgent(max_refusals=10)`); real errors keep the three slots.

**Result.** On fresh seed 158, drawn at random before the run, two `OsmAndTrack` episodes passed that
the old budget would have stopped. One had 8 refusals, and the old budget would have ended it at step
23 of 67 *(own runs, [checks](refusals-and-evidence-checks.md#fresh-seeds-121-and-158))*.

## 6. Evidence-rule fixes and element names

**Problem.** `evidence_state` failed OsmAnd on its own bookkeeping, not on the task: a tap by
coordinates could not cite an element, an issue resolved twice was an error, and buttons with no
text or description were anonymous to the model.

**Change.**
- A tap by coordinates may cite the screenshot.
- An issue resolved again is ignored; one never opened is still refused.
- Elements with no text and no description show their short Android view-ID name
  (`android_env.unlabeled_name`), found when a local model stalled on unlabeled buttons.

**Result.** `evidence_state` passed OsmAnd on 3 of 3 development seeds, where my earlier run 7 passed
1 of 3; in two of them it used the new coordinate-tap rule *(own runs)*. Other fixes changed in the
same code, so the gain is not this change's alone.

## 7. App skills

**Problem.** Some failures were app knowledge, not reasoning: OsmAnd's route planner, or Pro
Expense's category row that scrolls sideways.

**Change.** A short note per app (`src/gui_agent/skills/<app>/SKILL.md`), loaded only when the goal
names that app. Tests check that no skill contains task values, so a skill cannot leak an answer.
Two skills: OsmAnd and Pro Expense.

**Result.**
- OsmAnd, run 7, one code version with and without the skill: Baseline 1/3 → 3/3, Evidence State
  0/3 → 1/3, at under half the cost *(own runs)*.
- Pro Expense on fresh seeds 121 and 158: 3 of 4 passed with the skill, against 1 of 3 scored
  episodes without it *(own runs)*.
- In Felix's trial runs both OsmAnd episodes had the skill and failed, so it was "not shown to help"
  there.

**Limits.** One to three episodes per cell. The remaining Expense failure was the agent doubting its
own correct notes, which a skill cannot fix.

## 8. Safeguards and tooling

- **Map check:** OsmAnd's offline map disappeared from the device twice for an unknown reason, and
  one episode then searched for 88 steps on a blank map. A batch with `OsmAndTrack` now refuses to
  start without the map (`device.require_task_files`), before any task data changes. It has stopped
  a broken batch since *(own runs)*.
- **Animation settings recorded with each run** (`device.py`): my 16 October checks ran on the Mac
  with animations off, while the Linux reference host keeps them on, where stale-screen refusals
  are more frequent. Earlier runs did not record the setting.
- **Fresh seeds:** development runs accept any seed 101–199, so a fix can be checked on seeds drawn
  at random beforehand, not only on the ones it was tuned on.
- **Trajectory dump:** `scripts/trajectory.py` prints an episode as the requests and replies the model
  saw, for reading failures step by step.
- **Mac replication** of Series 2 on an arm64 Mac, and a 32k context window for local Ollama models
  ([mac-replication.md](mac-replication.md)).
- **Small local model:** Qwen3-VL 4B through Ollama passed 8 of 9 runs of the course tasks in the
  last round and none of the two harder tasks *(own runs,
  [local-model-results.md](local-model-results.md))*.

## How I worked

- **From traces to fixes.** Most changes above started from a failed or suspicious episode, read
  step by step, before any code was written.
- **Checked on fresh seeds.** The 16 October fixes and the Pro Expense skill were also checked on
  seeds drawn at random beforehand, not only on the development seeds they were found on.
- **AI-assisted coding.** AI coding assistants helped write code. I chose the problems, designed and
  reviewed the changes, and planned and analysed the runs.
- **Reviewed.** Felix's review found three defects that my changes introduced or exposed, and he
  fixed each with a test that failed before it
  ([details](emmanuel-extension-results.md#defects-found-in-review-and-fixed)).
