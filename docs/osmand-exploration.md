# Exploration: OsmAndTrack (13–14 October 2026)

**Author-reported exploration; supporting raw evidence unavailable here.** Emmanuel Gyabaah
wrote this account in PR #66 from his development work on 13–14 October. The cited
`runs/osmand-*` collections, recordings and verifier logs were absent from the inspected
checkout. Every numerical score, step count, cost, time and episode narrative below is his
reported observation, not independently verified evidence for the delivered candidate.
They are excluded from the verified 66-episode tables and the candidate's live-validation gates.

Runs 1–5 use one development seed per variant, runs 6–7 three seeds. These are exploratory
observations, with no frozen study manifest, different code/budgets across runs and no direct
comparison with published Series 1–3. Preserve failed and aborted attempts when the supporting
logs become available; do not infer reliability or a causal effect from these small comparisons.

Code versions are named by the source hash each run recorded (`code_sha256`, first 8 digits) and by
commit title, since commit hashes change when the branch is regrouped into pull requests.

## The task

AndroidWorld's `OsmAndTrack` (complexity 12; our course tasks are 1.2–1.8), pinned at `2dfc5ca`:

> Save a track with waypoints Nendeln, Liechtenstein, Schaan, Liechtenstein, Planken, Liechtenstein,
> Ruggell, Liechtenstein in the OsmAnd maps app in the same order as listed.

That is seed 101: four towns. A seed draws 2–4 of 12 Liechtenstein towns.

- **Verifier:** some GPX file in OsmAnd's `tracks/` folder must contain, in order, a track point within
  0.001° of each town's fixed coordinates. That is about 110 m north–south and 76 m east–west. A point
  dropped roughly on the map is not enough: each must sit on the town itself.
- **Setup:** `scripts/setup_task_apps.py --exploration-apps` installs OsmAnd 4.6.13 (a 352 MB APK) and
  the offline Liechtenstein map from AndroidWorld's storage bucket. OsmAnd's first-run screen timed out in
  AndroidWorld's setup (logged, not fatal). The app installs and runs on the arm64 Mac AVD.
- **Model and budgets:** Claude Haiku 5.5, effort high, as in the series: 80 steps, 60 UI actions,
  3 errors. From run 4 on: 160 steps, 120 UI actions, 3 errors.
- **AndroidWorld's own numbers for this task:** a step budget of `10 × complexity` = 120 steps
  (`suite_utils.py`), and `optimal_steps` 60 in `task_metadata.json`, counted on a two-town example
  (Ruggell, Bendern). The budget is about twice the human time (AndroidWorld's README).

## Runs 1–5: one seed each

| Run | Harness | Baseline | Evidence State | Cost |
|---|---|---|---|---|
| 1 (`runs/osmand-exploration-1`) | exact-pixel tap check | 0.0, error budget at step 23 (3 taps refused as stale); Nendeln added as point 1 | 0.0, gave up at step 44; typed coordinates "from memory", 2.8 km off | $0.11 |
| 2 (`runs/osmand-exploration-2`) | coarse picture check for taps | 0.0, error budget at step 19 (3 refused taps) | 0.0, error budget at step 7 (2 refused taps) | $0.03 |
| 3 (`runs/osmand-exploration-3`) | + settle before observing, status bar ignored | 0.0, UI-action budget at step 60, 0 errors; **2 of 4 waypoints in a planned route** at step 37 | 0.0, gave up at step 27 | $0.13 |
| 4 (`runs/osmand-exploration-4`) | + the first infeasible refused, a rule to keep partial work, the typing alert; 120 UI actions, 160 steps | **1.0**: a saved track through all four towns, done at step 77 (76 UI actions), 0 errors | 0.0, infeasible refused at step 28, gave up again at step 43 | $0.22 |
| 5 (`runs/osmand-exploration-5-skill`) | + an OsmAnd app skill, same budgets as run 4 | **1.0** at step 37 (36 UI actions) | **1.0** at step 36 (35 UI actions), completion check passed on the first claim | $0.11 |

The five runs cost about $0.60. Run 5 used an app skill, so it measures the agent with app knowledge we
wrote and is not comparable with runs 1–4.

## What the harness got wrong, and the fixes

1. **The no-progress guard could not see a panned map** (issue #29). It hashed the elements only, and a
   map moves only in pixels. Fix ("see changes that only show in pixels"): a coarse screenshot
   fingerprint (`visual_key`, 9 × 19 grey cells below the status bar) in the guard and the loop alerts,
   with a blinking cursor tolerated (`same_view`).
2. **Taps by coordinates were refused as stale on a live screen.** Run 1: 4 of 8 refused (Baseline 3 of
   6, Evidence State 1 of 2), each a budgeted error, and Baseline ended on its error budget. The check
   wanted identical pixels, and OsmAnd's map and fading dialogs never repeat a pixel. Fix (same commit):
   the same picture overall (`same_view`) and a nearly unchanged 128 px window under the finger.
3. **They still were (run 2: 5 of 7), for two other reasons.**
   - The status bar's signal icon flipped between "Phone three bars." and "Phone signal full." on its own.
   - Twice, the menu opened by the previous tap appeared only after the screen was read, so the model
     decided on a screen that was already gone.

   Fix ("wait for a screen to settle before observing"): the tap check ignores the status bar, and
   `observe()` reads the screen up to twice more, 0.5 s apart, until the app's elements repeat. It does
   so only within 6 s of the 10 s observe phase.

   In run 3, no tap was refused.

## Run 4: the first pass

Baseline opened OsmAnd's directions screen and saved the route with "Save as new track file" (steps 75 and
76). The route ran:
- **from** "Public transport stop Nendeln", a bus stop close enough to pass the 0.001° check;
- **through** Schaan, Planken and Ruggell as intermediate stops, with the country "Liechtenstein" between
  them;
- **to** the country "Liechtenstein".

Its last note: "Route saved as track 'Sun 15 Oct 2023' with waypoints Nendeln, Liechtenstein, Schaan,
Liechtenstein, Planken, Liechtenstein, Ruggell, Liechtenstein in order".

- **It misread the goal's list.** It read "Nendeln, Liechtenstein, Schaan, Liechtenstein, ..." as eight
  stops and added the country "Liechtenstein" between the towns. The verifier only needs each town's point
  in order, with anything in between, so it passed. A stricter check would not have.
- **The larger budget was needed.** It used 76 UI actions, and the course budget of 60 would have ended it
  mid-route. No tap was refused in 77 steps.
- **The new rules played a smaller part.**
  - Baseline saved as soon as the route was complete and never confirmed Exit or Discard.
  - The typing alert never fired: neither variant typed a value without a source.
  - Evidence State's first "infeasible" was refused (step 28). Its next notes listed what it had tried
    (step 30) and then what was untried (steps 32 and 38: zooming out and panning, then "the
    Liechtenstein country result from the Search tab"), but it gave up again at step 43. After "Select on
    map" its map was centred on California (step 32). It panned as far as Alaska and Japan, and searched
    only up to a 50 mi radius; Baseline found Nendeln only after raising it beyond 50 mi.

One pass on one seed is exploration, not a success rate.

## Run 5: with an OsmAnd app skill

An app skill is a folder `src/gui_agent/skills/<name>/SKILL.md` (front matter `name`, `description`,
`app`, then notes). The notes reach the system prompt when the goal names that app. Only OsmAnd has one,
so adding this skill alone leaves the three course goals' prompts unchanged (tested). The full
extension also changes shared instructions for those goals; see [architecture](architecture.md).
The notes describe app behaviour only,
distilled from Baseline's run-4 pass:
- search only lists places near the map, so increase the search radius, possibly past 50 mi;
- results mix places labelled Village or Town with streets and stops (reworded after run 6, see
  "Seed 102" below);
- build the route in Directions (start, destination, Add for the places in between);
- save it with Details, then "Save as new track file", then Save;
- Navigation and Exit lose a route;
- how to close the two dialogs.

They hold no task values: a test forbids the towns, the country and coordinate-like numbers.

Both variants followed the notes and passed:
1. They increased the search radius until the villages appeared.
2. They picked the Village and Town entries (Nendeln and Ruggell are villages, Schaan a town).
3. They built From Nendeln, via Schaan and Planken, to Ruggell, with no extra stops.
4. They saved via Details.

Each took about half the steps of Baseline's run-4 pass and stayed within the course budget of 60 UI
actions. Evidence State's checklist passed the completion check on its first claim.

The reported run is consistent with app instructions helping on this seed. Without its raw
evidence it cannot be independently checked, and one development seed cannot establish
reliability, a general skill effect or that the agent learns the app by itself.

## Runs 6 and 7: three seeds, with and without the skill

Seeds 101–103 for both variants, once without and once with the OsmAnd skill: 12 episodes per run, budgets
as in run 4 (160 steps, 120 UI actions, 2400 s for the policy, 3000 s per attempt). The seeds:

| Seed | Towns, in order |
|---|---|
| 101 | Nendeln, Schaan, Planken, Ruggell |
| 102 | Schönberg, Schaanwald |
| 103 | Ruggell, Nendeln, Bendern, Schaanwald |

- **Run 6 (13 October)** compares two code versions. Without the skill: run 4's code (`8485d153`),
  `runs/osmand-compare-noskill-3`. With it: the code with the skill (`1444ac2d`),
  `runs/osmand-compare-skill-3`.
- **Run 7 (14 October)** is one code version, after the accent fix below, so the skill is the only
  difference. Without the skill: the same tree with `SKILL.md` removed (`1de42689`),
  `runs/osmand-compare-noskill-4`. With it: `652b16b0`, `runs/osmand-compare-skill-4` and `-4b`.

| Run | Skill | Variant | Passed | Steps of the passes | Cost | Time |
|---|---|---|---|---|---|---|
| 6 | no | Baseline | 2/3 | 62, 44 | $0.26 | 24 min |
| 6 | no | Evidence State | 0/3 | – | $0.30 | 28 min |
| 6 | yes | Baseline | 2/3 | 39, 35 | $0.13 | 13 min |
| 6 | yes | Evidence State | 2/3 | 37, 35 | $0.17 | 17 min |
| 7 | no | Baseline | 1/3 | 38 | $0.30 | 28 min |
| 7 | no | Evidence State | 0/3 | – | $0.46 | 40 min |
| 7 | yes | Baseline | **3/3** | 37, 30, 34 | $0.13 | 12 min |
| 7 | yes | Evidence State | 1/3 | 29 | $0.18 | 19 min |

Steps include refused actions and the final `complete`. Every pass took fewer steps than AndroidWorld's
budget of 120, and all passes with the skill (29–39 steps, 26–38 UI actions; 27 in the seed-102 check
below) took fewer than its 60 `optimal_steps`. That count is not a lower bound for this agent: our
`input_text` taps the field, types and presses Enter in one action.

- **Reported improvement on three known development seeds.** In run 7, Baseline went from 1/3 to 3/3 and Evidence State from 0/3 to 1/3, at
  under half the cost and time (counting scored episodes; Evidence State's aborted attempt with the skill
  adds $0.10 and 10 minutes).
  This is an author-reported small comparison with unavailable logs, not an independently
  established causal improvement or an unseen evaluation.
- **Three seeds are noisy.** Between runs 6 and 7, Evidence State with the skill fell from 2/3 to 1/3 and
  Baseline without it from 2/3 to 1/3. The code also changed between them (the accent fix below, and
  without the skill run 6 used older code), so these are not pure noise either; one episode either way
  is still within chance.

### Seed 102: typed accents (fixed after run 6)

AndroidWorld types through `adb shell input text`, which takes ASCII only, so its `type_text` decomposes
the text and drops every non-ASCII part (`_adb_text_format` in `adb_utils.py`): "Schönberg" arrives as
"Schonberg". OsmAnd's search ignores accents, so the search still worked, but the field showed other
letters than the agent typed, and the agents spent steps on it:
- **Run 6 without the skill:** Evidence State made six tries at steps 7–13 ("Schönberg" three times,
  then a literal `Scho\u0308nberg`, "Schoenberg", "Schö") and ended on the error budget at step 18.
  Baseline tried "Schoenberg" and "Schoenberg Austria" too, and still passed in 44 steps.
- **Run 6 with the skill:** Evidence State typed "Schönberg" five times. At step 24 it picked "Mountain
  peak Schönberg", then at step 26 set out to replace it because it "is not the village-type place": the
  skill's bullet on Village and Town results had sent it looking for a village, while the task's
  coordinate matches the mountain peak. It
  ended on the error budget at step 30 (one stale screen, two evidence errors). Baseline typed it twice,
  took the mountain peak, and ended on three stale-screen refusals at step 30 while tapping Details.

The fix (commit "say when typed text loses its accents", and the skill rewording "the OsmAnd skill names
no search result types"):
- `device_typed()` mirrors the conversion, and an `input_text` that the device changes gets `typed_as` in
  its result, which the model sees as that step's result;
- one line in the system prompt says that typing is ASCII only and that app searches usually ignore
  accents (the three course tasks get it too);
- the skill no longer names result types.

A check on seed 102 alone (`runs/osmand-seed102-typed-as-2`) passed for both variants, in 30 and 27 steps,
each typing the name once. In run 7 with the skill both variants passed seed 102 again, in 30 and 29
steps.

### Why Evidence State fails with the skill: its own bookkeeping

All three of Evidence State's failures with the skill (run 6 seed 102, run 7 seeds 101 and 103) ended on
the error budget of 3. In both run-7 failures the route was complete: every town was in the planned route
in the right order, and the last action was a scroll to reach Details and save. The three errors in each:

| Error | Seed 101 | Seed 103 | What it was |
|---|---|---|---|
| "Targeted action needs visible evidence indices." | step 3 | step 4 | A tap by coordinates on the speed-camera dialog's "Keep active", with no element index cited. |
| "Resolved issue N is not an open issue." | step 26 | step 21 | The issue was closed in the step before; the model listed the same issue numbers again. |
| "The screen changed since this observation…" | step 46 | step 33 | The route panel was still updating after the last waypoint was added. |

None of them changed the device: a refused action is not sent. Across the 24 scored episodes of runs 6–7:

| Errors | Baseline | Evidence State |
|---|---|---|
| Stale screen (our own tap and target checks) | 14 | 8 |
| Evidence register rules | – | 19 |
| Action shape (a click without coordinates, a scroll with an index) | 0 | 2 |

Of the 19 evidence-register errors, 11 were taps by coordinates with no index cited (all 11 of that
message), 6 a resolved issue that was not open (4 of them repeating the issue numbers from the step
before), 1 an indexed action not citing its own target and 1 a reference to another observation. Baseline
has no evidence fields, so it cannot make these errors; its stale refusals ended 2 of its 12 episodes on
the budget.

So, with the skill, the low Evidence State score measures how strict our evidence rules are more than how
well it navigates. Each of its three failures ended on two evidence-register errors and one stale screen:
without the register errors none would have reached the budget, and in run 7 both routes were complete.
Without the skill, 2 of its 6 failures were navigation give-ups (seed 101 declared infeasible at steps 76
and 51). Making the register rules less brittle is the next step (below); any such change also means the
earlier series ran under different rules.

Two attempts were aborted by local emulator faults, not by the agent: a macOS graphics crash
(`runs/osmand-seed102-typed-as`) and an adb timeout at step 55 of Evidence State on seed 101
(`runs/osmand-compare-skill-4`). Both are kept in the record and not counted. The seed-102 check ran again
as `runs/osmand-seed102-typed-as-2`; the aborted episode and the four left pending after it ran in
`runs/osmand-compare-skill-4b`.

Runs 6 and 7 with the seed-102 check cost about $2.13 in all, the aborted attempts included.

## What the agent got wrong

- **Baseline found a working method.**
  1. Search each town: OsmAnd's map starts far from Liechtenstein, so it needed "Increase search radius"
     2–3 times per search.
  2. Open **Plan a route**, centre the map on the town, and tap the add button.

  It had Nendeln and Schaan in the route by step 37. For Planken it then tapped **Navigation** on the
  town's card (step 41). That opened OsmAnd's directions screen ("From: My Position, To: Planken") in
  place of the planned route. It circled for about 10 steps (the loop alerts for this loop fired from
  step 46, after earlier ones at steps 29–31, and it quoted them in its notes). At step 54 it tapped
  **Exit**, which discarded the route; its next note says so. It ran out of UI actions at step 60 without
  saving a track.
- **Evidence State gave up twice on a feasible task** (runs 1 and 3, at steps 44 and 27). It tried the
  Directions screen, increased the search radius two or three times, tried the Address tab, and then
  answered "infeasible". In run 1 it typed coordinates "from memory" (47.21667, 9.56667 for Nendeln,
  which is really at 47.1974, 9.5431: 2.8 km off, and about 250 m from Schaanwald). Nothing checks a
  value when it is typed, only when the agent claims done.
- **The completion check never came into play:** neither variant ever claimed done.

## Known limits of the verifier

AndroidWorld's `is_successful` reads every entry of `tracks/` as XML. A missing `tracks/` folder, or a
subfolder chosen in the save dialog, raises an error instead of scoring 0, and the episode would be
recorded as unverified. It did not happen in these runs.

## Possible next steps

Steps 1–3 below are built on branch `fix/refusals-and-evidence-rules` and checked on development
seeds 101–103 and fresh seeds 121 and 158: [refusals-and-evidence-checks.md](refusals-and-evidence-checks.md).

After runs 6 and 7, ordered from the smallest change:

1. **Ignore an already-resolved issue** in `resolved_issues` instead of refusing the action. Repeating a
   resolution is harmless.
2. **Let a tap by coordinates cite the screenshot**, for buttons with no element (dialog buttons), or warn
   instead of refusing.
3. **Keep refused actions out of the error budget**, or give them their own allowance: nothing reached the
   device, and the reason is returned to the model. This changes the harness for every task.

Each needs a new run, labelled as such. Steps 1–5 below were built and used in runs 4 and 5. They are
ordered by evidence and cost.

1. **Refuse the first "infeasible".** Evidence State gave up twice on a feasible task. The harness would
   return it once, as it does a refused "done": list what you tried and what is still untried (other
   screens, search options). The second "infeasible" stands. It is general and cheap, and the step and
   action budgets still bound the episode.
2. **A rule to keep partial work.** When an app can save partial work (a draft, a route, a track), save it
   as soon as it has content and again after each addition. Never confirm Exit or Discard while unsaved
   work is on screen. Baseline lost a 2-point route to "Navigation" and "Exit".
3. **A warning when a typed value has no source.** It would fire for a value that is in neither the goal,
   nor any screen so far, nor the progress notes, such as the remembered coordinates of run 1. It warns
   and does not block, because a partial search word is legitimate. This is the first of the code-side
   checks to add next to the model's self-assessment (Evidence State).
4. **A larger UI-action budget for this exploration task only** (for example 120). Baseline was still
   adding points when it reached 60. Changing the course tasks' budgets would change their protocol.
5. Not recommended for results: an OsmAnd how-to in the prompt. It would likely help, but it teaches one
   app instead of testing the agent. It is worth it only as a separately labelled "app knowledge"
   experiment.
