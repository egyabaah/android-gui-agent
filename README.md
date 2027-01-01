# GUI agent for AndroidWorld

An LLM agent that operates Android apps on an emulator. Each step it reads the screen (a screenshot and
the accessibility tree), asks a vision-language model for one JSON action, checks that action in
code, and executes it. When it stops, AndroidWorld's official verifier scores the
episode, and every episode is screen-recorded.

Built as a group project for the TUM *Agentic AI in Modern Business* block course (October 2026), then
extended by me, Emmanuel Gyabaah, beyond the course submission: harder tasks, harness fixes for
live screens, app skills and checks on randomly drawn seeds.

<p align="center">
  <img src="docs/assets/demo-markor.gif" width="300"
       alt="The agent creates a Markor note: opens Markor, names the file, types the text, saves">
  <br>
  <sub>MarkorCreateNote, seed 203: PASS in 8 steps and 46 s, shown at 2.5× speed.</sub>
</p>

## Highlights

- **New tasks:** beyond the course submission I added support for `OsmAndTrack`, the task with
  AndroidWorld's highest complexity score (12), and `ExpenseAddMultipleFromMarkor`, a two-app task. In
  development runs across all five tasks the agent passed 17 of 19 scored episodes on two randomly
  drawn fresh seeds ([details](#beyond-the-course-submission-development-runs)).
- **Course study:** 66 recorded episodes in three frozen series (task parameters, model and code
  fixed before the first attempt), each scored by AndroidWorld's official verifier; every number
  rebuilds from the raw traces in git.
- **Research question:** with the same model and observations, does making the
  agent state and check its own expectations (`evidence_state`) beat a plain agent (`baseline`)?
  No advantage was shown.
- **Harness work:** a separate budget for harmless refusals (two hard-task passes would otherwise
  have been stopped), a code check of the agent's "done" in `evidence_state`, and app skills; the
  project's offline suite has 418 tests.
- **Cost:** the 50 started episodes of the 16 October development runs cost about $2.90
  (estimated from token counts at Anthropic's prompt-cache prices).

**Tech stack:** Python · Android emulator and adb · AndroidWorld benchmark · Anthropic API
(vision, prompt caching) · OpenAI-compatible APIs and Ollama for local models · Docker

## What I built

A guided tour of each change, with the problem, the code and what the runs showed:
[docs/my-contributions.md](docs/my-contributions.md).

**During the course**
- **Agent memory and completion gate:** an append-only transcript with the model's own earlier
  answers, prompt caching with a stable prefix, a progress list kept by the harness, and, in
  `evidence_state`, open issues from failed expectations and a completion gate that checks the
  goal's values against cited screen elements. Series 3 ran 24 of 24 with it (Series 2: 23 of
  24), but the one changed outcome is not attributable and the gate refused no claim, so its
  benefit is not shown yet.
- **Trajectory dump:** every episode as a readable list of requests and replies.

**Beyond the course submission**
- **Exploration tasks:** two harder, opt-in tasks with their apps and setup, `OsmAndTrack` (plan
  and save a route through 2–4 towns) and `ExpenseAddMultipleFromMarkor` (find the 2 reimbursable
  records among 102 in a note and log them in another app).
- **Live-screen handling:** noticing progress that shows only in pixels (a panned map), tap checks
  that tolerate animation, waiting for a screen to settle, ignoring the status bar, and telling
  the model when the device drops accents from typed text.
- **Refusal budget:** answers and actions refused before anything reaches the phone (a stale
  screen, an invalid answer, a disabled button) get a budget of 10 instead of using up the 3
  error slots. On a fresh seed, two `OsmAndTrack` episodes passed that the old budget would
  have stopped (one had 8 such refusals).
- **Evidence-rule fixes:** a tap by screen position may cite the screenshot, an issue resolved
  twice is ignored, and unlabeled buttons show their Android view-ID name.
- **App skills:** short notes on how one app works (`src/gui_agent/skills/<app>/SKILL.md`),
  loaded only when the goal names that app, with tests that keep task values out of them; one for
  OsmAnd and one for Pro Expense.
- **Safeguards:** a run refuses to start when OsmAnd's offline map is missing, each run records
  the emulator's animation settings, and development runs accept any seed
  101–199, so fixes can be checked on seeds drawn at random beforehand.

I built on the agent loop, the harness and the course study runs by Felix Apel (see
[Team](#team)).

**AI-assisted coding:** AI coding assistants were used during development. I designed the
changes, reviewed them, and planned and analysed the experiments; every pass/fail count reported
here comes from an episode scored by AndroidWorld's official verifier, not by the agent or an
assistant.

## Results

### Course study (three frozen series)

Passes by AndroidWorld's verifier, out of 3 per task and variant (`baseline` · `evidence_state`),
Claude Haiku 5.5:

| Task | Series 1 (v1.0.0) | Series 2 | Series 3 |
| --- | --- | --- | --- |
| `ContactsAddContact` | 3/3 · 3/3 | 3/3 · 3/3 | 3/3 · 3/3 |
| `MarkorCreateNote` | 3/3 · 3/3 | 3/3 · 2/3 | 3/3 · 3/3 |
| `MarkorCreateNoteAndSms` | 0/3 · 0/3 (all partial) | 3/3 · 3/3 | 3/3 · 3/3 |
| `MarkorCreateNoteAndSms`, seeds 301–303 | – | 3/3 · 3/3 | 3/3 · 3/3 |
| **All** | **12 of 18** | **23 of 24** | **24 of 24** |

Series 1's composite failures had one cause: the first composite episode typed `txt` for `.txt`, and Markor
remembers the extension between episodes, so the later ones started from that setting. Series 2
reset it before each Markor episode and added a prompt rule to type values exactly; the two
changes were made together, so their effects cannot be separated. Series 3 added the agent memory
and completion gate (#51, with a reworded `complete` rule for both variants); its one changed
outcome cannot be credited to any of these changes. The study shows no
advantage for `evidence_state`; three cases per cell could not show a difference either way. Details: [results](docs/results.md), [failure analysis](docs/failure-analysis.md).

### Beyond the course submission (development runs)

Claude Haiku 5.5 on an arm64 Mac emulator with animations off; both variants, one episode per
cell, `OsmAndTrack` with its app skill. These runs are not a frozen series and their traces are
not in git.

| | Development seeds | Fresh seeds 121, 158 |
| --- | --- | --- |
| Course tasks | 6 of 6 (seed 101) | 12 of 12 |
| `OsmAndTrack` | 6 of 6 (seeds 101–103) | 4 of 4 |
| `ExpenseAddMultipleFromMarkor` | 6 of 6 (seeds 101–103, after the note-copying rules; 3 of 6 before; the gain is not shown to come from the rules) | 1 of 3 scored, 1 aborted; 3 of 4 with the Pro Expense skill |

- **Refusal budget:** on seed 158 both `OsmAndTrack` episodes passed with 8 and 3
  refusals; the old 3-slot error budget would have stopped them.
- **App skills:** with a Pro Expense skill, written from these fresh-seed episodes and holding no
  task value, the Expense task passed 3 of 4 on the same seeds, where it had passed 1 of 3 scored episodes
  without it; one episode per cell.
- **Variants:** on `OsmAndTrack` with its skill, `evidence_state` lost mainly to
  its own bookkeeping rules (an author-reported account whose logs are not in git); after the
  rule fixes it passed 3 of 3 on the same development seeds (one episode each; the fixes were made
  on these seeds).
- **Earlier trials:** in Felix's trial runs on the Linux reference host, with animations on and
  before the refusal budget, `OsmAndTrack` passed 0 of 2 (both stopped at the 3-error limit, mostly by refused answers and actions) and the
  Expense task 1 of 2
  ([trial runs](docs/emmanuel-extension-results.md)).
- **Small local model:** Qwen3-VL 4B, running on the Mac through Ollama, passed 8 of 9 runs of the
  course tasks in the last round (5 of 9 in the first) and none of the two harder tasks
  ([every run](docs/local-model-results.md)).
- **Full account:** [refusals-and-evidence-checks.md](docs/refusals-and-evidence-checks.md) and
  [osmand-exploration.md](docs/osmand-exploration.md).

## How it works

```text
observe (screenshot + accessibility tree)
  → model returns one JSON action (+ an evidence register in evidence_state)
  → harness validates it: schema, target exists and is enabled, screen not stale
  → execute on the emulator, or refuse and tell the model why
  → repeat until the model answers done or infeasible, or a budget or a safety stop ends it;
    in evidence_state the completion gate checks a done claim
  → AndroidWorld's verifier scores the final state
```

- **Context:** a stable cached prefix (system prompt, schema, app skills), the transcript of
  earlier steps, and a harness status with the progress list, open issues (`evidence_state`) and
  loop alerts last.
- **Two variants, same observations:** `baseline` returns an action; `evidence_state` also cites the
  elements it relies on, predicts the next screen and judges its previous prediction.
- **Providers:** Anthropic by default; OpenAI, Gemini, OpenRouter, vLLM, LM Studio, Ollama and
  compatible endpoints through one flag ([providers](docs/providers.md)).

More: [architecture](docs/architecture.md), [evaluation protocol](docs/evaluation.md).

## Get started

Tests need Python 3.11+ but no emulator, model or key:

```bash
git clone https://github.com/egyabaah/android-gui-agent.git
cd android-gui-agent
python3 -m venv .venv && source .venv/bin/activate
python -m pip install -e ".[anthropic]" -r requirements/test-images.txt
python -B -m unittest discover -s tests      # Ran 418 tests … OK
gui-agent plan --phase final                 # 18 pending rows; 0 model/emulator calls
```

Docker: `docker compose run --rm check`. Live episodes need the Android emulator and an API key:
[setup](docs/setup.md) (Linux host, with notes for an arm64 Mac).

## Repository layout

```text
src/gui_agent/   agent loop, policy and prompt, providers, AndroidWorld adapter, runner, skills/
tests/           offline unittest suite (no emulator, no network)
scripts/         emulator and app setup, reports, episode pages, trajectory dumps
results/         report tables, episode pages and raw traces of the three series
docs/            results, failure analysis, architecture, evaluation, setup, exploration notes
docs/course/     course records: submission index, handover and validation notes
```

## Team

Five students: Felix Apel, Fiorella Medina, Emmanuel Gyabaah, Yihan Xue and Gary Onofre.

- **Felix Apel** built the agent and the harness, ran the course study, and reviewed and extended
  the work beyond the submission (ten trial runs on the Linux host, three defect fixes and tooling
  for a planned fourth series).
- **Emmanuel Gyabaah** built the agent memory, prompt caching and completion gate (#49, merged with
  Felix's review fixes as #51) and the trajectory dump (#50, merged as #53), ran the
  [Mac replication](docs/mac-replication.md), and built the extension described above.
- **Fiorella Medina** checked the proposed failure classes of the eight episodes that did not
  pass against the videos and recorded them (one watched in full, the key steps of seven).
- Task walkthroughs, video review, slides and the talk were shared across the team.

## Licence

No licence is assigned yet.

## Citation

The benchmark, its tasks and verifiers are AndroidWorld (Google Research):
Rawles et al., *AndroidWorld: A Dynamic Benchmarking Environment for Autonomous Agents*,
[arXiv:2405.14573](https://arxiv.org/abs/2405.14573).
