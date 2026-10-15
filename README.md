# GUI agent for AndroidWorld

**UNVALIDATED CANDIDATE — Emmanuel's post-presentation extension, available for teammate review.**
All 17 original commits in PRs [#62–#66](https://github.com/felixapel/agentic-ai-group-project/pull/66)
are preserved, followed by separately credited reviewer fixes. The review branch is
[`fix/emmanuel-extension-review`](https://github.com/felixapel/agentic-ai-group-project/tree/fix/emmanuel-extension-review).
Its commit `8049059` passed [Gitea CI run 6461](http://192.168.0.122:3010/felix/agentic-ai-group-project/actions/runs/6461):
407 tests without skips on both Linux 3.11 and 3.13, and 407 with four documented image-library skips
in Docker. A CI run validates its named commit only; a later branch HEAD needs its own run. The
older packaged commit `45ceb672` (`v1.5.0-rc.1`) passed run 6452 with 363 tests. Development
engineering checks are complete; see the current [evidence and limits](docs/emmanuel-submission-validation.md).
**What worked and what failed** in the ten trial runs (7 passes, 3 failures, all on the new
tasks) is summarised in [emmanuel-extension-results.md](docs/emmanuel-extension-results.md).
Start with [the handoff to Emmanuel](docs/emmanuel-handoff.md) and
[the guide](docs/emmanuel-testing.md). Historical results below measure their original
tags, not this candidate. [SUBMISSION.md](SUBMISSION.md) indexes the verified local `v1.5.0-rc.1`
ZIP, pinned to `45ceb672`; new CI/live evidence is separate.
The evaluated `v1.4.7` upload and talk remain unchanged. The CI badge below tracks the repository
workflow; use the commit-specific evidence above when reviewing this branch.

**Separate extension and Series 4 preparation.** The route keeps `main` unchanged. On
15 October 2026 Felix chose `fix/emmanuel-extension-review` as the branch for Emmanuel's five
PRs and handed the work to him; see [the handoff](docs/emmanuel-handoff.md). This replaces the
earlier plan of a new `test/emmanuel-submission` branch.
The `fix/emmanuel-extension-review` branch also adds an offline provenance comparison and
reusable package checks, covered by run 6461. The selected Series 4 design has
36 candidate episodes: 24 historical matched cases and 12 new-task cases, with a longer OsmAnd
budget. No formal episode has started and no final manifest or RC2 ZIP exists. See the
[protocol and gates](docs/series4-protocol.md) and [package-tool instructions](scripts/submission/README.md).

Preparation through `04969d3` adds audited comparison and package guards: 407 tests with
zero skips on Python 3.11/3.13, independently reviewed. All ten development episodes are
recorded: seven official scores of 1.0, an Expense score of 0.0 at its UI-action budget and
both OsmAnd variants scoring 0.0 at their error budgets. D10 includes two invalid policy responses.
Engineering reviews pass; human playback remains pending. These do not establish submission
readiness. Emmanuel's five original PR heads also have separate green Gitea runs (6455 and 6457–6460),
with optional test skips disclosed in the validation note.

Human playback is deferred to teammate review and remains a submission-readiness gate.

[![CI](https://github.com/felixapel/agentic-ai-group-project/actions/workflows/ci.yml/badge.svg)](https://github.com/felixapel/agentic-ai-group-project/actions/workflows/ci.yml)

Group project for the TUM Agentic AI block course. One `GuiAgent.step()` loop reads an Android
screen (screenshot plus accessibility tree), asks a vision-language model for one JSON action,
validates the action and executes it on an emulator. When the agent stops, AndroidWorld's
official verifier scores the episode. Every episode is screen-recorded.

**Research question.** With the same model and the same observed inputs, does evidence-linked
postcondition checking (`evidence_state`) raise verified task completion over `baseline`?

| Course row | AndroidWorld task | Passes when (official verifier) |
| --- | --- | --- |
| Warm-up | `ContactsAddContact` | the requested contact exists |
| Real work | `MarkorCreateNote` | the requested note exists with its content |
| Multi-app and memory | `MarkorCreateNoteAndSms` | the note exists and the SMS was sent (partial score 0.5 possible) |

<p align="center">
  <img src="docs/assets/demo-markor.gif" width="300"
       alt="The agent creates a Markor note: opens Markor, names the file, types the text, saves">
  <br>
  <sub>Final episode <a href="results/episodes/final/MarkorCreateNote-203-baseline.md">MarkorCreateNote, seed 203, baseline</a>:
  PASS in 8 steps and 46 s, shown at 2.5× speed.</sub>
</p>

**At a glance**

- **66 counted episodes in three frozen series.** v1.0.0 ran 18 cases; series 2 and 3 repeated
  them and added 6 on seeds 301–303. They passed 12 of 18, 23 of 24 and 24 of 24. Every
  episode is screen-recorded and scored by AndroidWorld's own verifier, never by the agent.
- **Frozen before the first attempt.** Each series has a manifest of task parameters with its
  SHA-256 and the code's source hash. Every started attempt counts; nothing was re-run.
- **One documented improvement, before and after on identical inputs.** In series 2 the
  composite task went from 0 of 6 to 6 of 6. Series 3 added agent memory and a code-checked
  completion gate; the gate refused no claim.
- **Checkable offline.** Every report table rebuilds byte for byte from the raw traces in git
  ([results/README.md](results/README.md)).

**Experiment.** Two policy variants get the same observations, model and budgets. `baseline`
proposes one action. `evidence_state` also writes a small *evidence register* with every
action: the screen elements it relies on, the screen it expects next (its *postcondition*), and
whether its previous expectation came true. The final study ran 3 tasks × 3 frozen cases ×
2 variants = 18 recorded episodes on the final seeds 201–203 (not used during development), with
Claude Haiku 5.5 (`claude-haiku-5-5`, effort `high`). Series 2 ran the same 18 cases again after
two changes, plus 6 composite episodes on the confirmation seeds 301–303, the only unseen
seeds then: no change had seen them. Series 3 ran all 24 again with the merged agent memory and
completion gate. Terms are defined in the
[vocabulary](docs/evaluation.md#vocabulary); the protocol is in [evaluation](docs/evaluation.md).

**Read in 20 minutes:** this page; [results](docs/results.md) for what happened;
[failure analysis](docs/failure-analysis.md) for why; one episode page, e.g. the demo above;
[evaluation](docs/evaluation.md) for the protocol and the course requirements.

## Results

Results of 8–9 Oct 2026: three series on the same frozen cases. Each cell counts the episodes
the official verifier scored PASS, out of 3 per task and variant (`baseline` · `evidence_state`).
v1.0.0 is the frozen final study. Series 2 re-ran the same cases, with identical task
parameters, after two fixes derived from the failure analysis. Series 3 ran them again with
agent memory and a completion gate (Emmanuel Gyabaah's #41/#49, merged in #51).

| Task (course row) | v1.0.0 | Series 2 (`v1.1.0`) | Series 3 (`v1.4.0`) |
| --- | --- | --- | --- |
| `ContactsAddContact` (warm-up) | **3/3** · **3/3** | **3/3** · **3/3** | **3/3** · **3/3** |
| `MarkorCreateNote` (real work) | **3/3** · **3/3** | **3/3** · 2/3 | **3/3** · **3/3** |
| `MarkorCreateNoteAndSms` (multi-app) | 0/3 · 0/3, all partial (0.5) | **3/3** · **3/3** | **3/3** · **3/3** |
| `MarkorCreateNoteAndSms`, seeds 301–303 | – | **3/3** · **3/3** | **3/3** · **3/3** |
| **All episodes** | **12 of 18** | **23 of 24** | **24 of 24** |

Partial (0.5) is AndroidWorld's own score for the composite task: the mean of its note check and
its SMS check, so one of the two passed. It counts as not passed.

- **Single-app tasks: 35 of 36 across the three series.** v1.0.0 passed all 12 in 7–9 steps and
  40–82 s. Series 2 passed 11; one `evidence_state` episode typed the note and declared done
  without saving it. Series 3 passed all 12.
- **Composite task, v1.0.0: one lost dot, six partial scores.** The SMS reached the right
  number with the right text every time (in two episodes it was sent twice). But the first
  composite episode typed `txt` instead of `.txt` into Markor's extension field, and Markor
  carried that dotless extension into every later episode. AndroidWorld resets app data, not
  app settings.
- **Composite task, series 2: 12 of 12.** Before every Markor episode the worker now removes
  the extension Markor remembers, and the prompt asks for values typed exactly, including
  punctuation. Every note got its exact name and every SMS went out once. The two changes were
  applied together, so the improvement cannot be attributed to either one alone. In series 2
  only the 6 episodes on seeds 301–303 were unseen; seeds 201–203 are the v1.0.0 cases again.
- **Series 3: 24 of 24, one changed outcome.** The model now sees its own earlier answers, the
  harness keeps its progress notes, and `evidence_state` has to pass a completion gate checked
  in code. Against series 2, row by row, only `MarkorCreateNote` 201 `evidence_state` changed: it
  saved before claiming done (FAIL → PASS). The gate checked all 12 `evidence_state` claims and
  refused none. One changed episode cannot show that the new code is better, and several changes
  arrived together. By series 3 neither seed set is unseen
  ([results/series3](results/series3/README.md)).
- **No `evidence_state` advantage is shown, and no disadvantage.** v1.0.0: each variant 6 PASS
  and 3 PARTIAL of 9. Series 2: `baseline` 9 of 9, `evidence_state` 8 of 9 (one `false_done`,
  `MarkorCreateNote` 201); confirmation 3 of 3 each. Series 3: 12 of 12 each. Three cases per
  cell cannot show a difference either way.
- **`evidence_state` noticed, but did not fix.** In v1.0.0 its evidence register flagged the
  wrong file name in all three of its composite episodes; it still declared success. In every
  release up to v1.3.1 the register is advice to the model, not a gate on `complete`.
- **A completion gate would not have stopped the recorded failures.** All five failed
  `evidence_state` episodes (v1.0.0 composite 201, 202, 203; series-2 `MarkorCreateNote` 201;
  development `MarkorCreateNote` 101) ended with the register's verdict on its previous step
  `"met"`. The two `MarkorCreateNote` failures contain no `not_met` verdict at all
  ([why](docs/failure-analysis.md#would-a-completion-gate-have-stopped-these-failures)). The gate
  merged in `v1.4.0` (issue #17, and Emmanuel Gyabaah's changes to agent context and completion,
  issue #41) works differently: open issues stay open until resolved, and a checklist of the
  goal's values is checked against cited screen elements
  ([architecture](docs/architecture.md#policy-variants-policypy)). It checks that values were
  shown, not that they were saved, so the two `MarkorCreateNote` failures would pass it. In series 3
  it refused no claim; a development replication on one Mac
  ([mac-replication](docs/mac-replication.md)) also ran older gate code.
- **A PASS is the official verifier's check, not literal text equality.** AndroidWorld compares
  note and SMS texts approximately (case-insensitive, similarity of at least 0.9); the file name
  must match exactly, and so must the phone number apart from dashes and spaces
  ([details](docs/evaluation.md#vocabulary)).
- **Cost:** $0.44 for the 18 v1.0.0 episodes, $0.46 for the 24 of series 2 and $0.50 for the 24
  of series 3, at list price. With Anthropic's cache prices series 3 comes to about $0.34
  ([usage-cache](results/series3/usage-cache.md)).

Details: [results](docs/results.md), [failure analysis](docs/failure-analysis.md),
[model card](docs/model-card.md).

## Find everything

| You want | Go to |
| --- | --- |
| Review Emmanuel's extension and the separate fixes | [Teammate guide](docs/emmanuel-testing.md) · [verification and remaining gates](docs/emmanuel-submission-validation.md) |
| Planned separate extension branch and 36-episode comparison | [Series 4 protocol](docs/series4-protocol.md) · [offline package tools](scripts/submission/README.md) |
| The results and what they mean | [docs/results.md](docs/results.md) |
| Every episode: goal, video, every screen, every step | v1.0.0: [results/episodes](results/episodes/README.md) · series 2: [results/series2/episodes](results/series2/episodes/README.md) · series 3: [results/series3/episodes](results/series3/episodes/README.md) |
| Videos and full-size screenshots | the [v1.0.0](https://github.com/felixapel/agentic-ai-group-project/releases/tag/v1.0.0), [v1.1.0](https://github.com/felixapel/agentic-ai-group-project/releases/tag/v1.1.0) (series 2) and [v1.4.1](https://github.com/felixapel/agentic-ai-group-project/releases/tag/v1.4.1) (series 3) releases, `SHA256SUMS` included |
| Raw logs: traces and per-attempt results | [results/raw](results/raw), [results/series2/raw](results/series2/raw) and [results/series3/raw](results/series3/raw), explained in [results/README.md](results/README.md) |
| The course run log, one row per run | [results/run-log.md](results/run-log.md) · series 2: [final](results/series2/final/run-log.md), [confirmation](results/series2/confirmation/run-log.md) · series 3: [final](results/series3/final/run-log.md), [confirmation](results/series3/confirmation/run-log.md) |
| Series 3: protocol frozen before the run, results, cache and gate figures | [results/series3/README.md](results/series3/README.md) |
| Failure analysis and the before/after improvement | [docs/failure-analysis.md](docs/failure-analysis.md) |
| Series 2 against series 3 on one Mac, with its failures (development, not a published series) | [docs/mac-replication.md](docs/mac-replication.md) |
| Model, configuration, cost, latency | [docs/model-card.md](docs/model-card.md) |
| The requirements checklist: course deliverables, our extra protocol, open items | [docs/evaluation.md](docs/evaluation.md#requirements-checklist) |
| The local candidate package: what each file holds | [SUBMISSION.md](SUBMISSION.md) |
| Protocol: tasks, seeds, freeze, counting | [docs/evaluation.md](docs/evaluation.md) |
| How the agent works | [docs/architecture.md](docs/architecture.md) |
| Slides | [docs/slides/slides.pdf](docs/slides/slides.pdf) (source: [slides.md](docs/slides/slides.md)) |
| Talk plan and Q&A preparation | [docs/presentation.md](docs/presentation.md) |
| Run it yourself | [Get started](#get-started) below, details in [docs/setup.md](docs/setup.md) |
| Use another model or endpoint | [docs/providers.md](docs/providers.md) |
| How we work, how to review a video | [CONTRIBUTING.md](CONTRIBUTING.md) |
| Who does what | [issues](https://github.com/felixapel/agentic-ai-group-project/issues), roles in [presentation.md](docs/presentation.md) |

The repository and its releases (videos) are private: teammates and graders need an invitation
to the GitHub repository.

## Get started

Pick what you want to do. Everything except live runs works on Windows, macOS and Linux.

| I want to | Needs | Time | How |
| --- | --- | --- | --- |
| Run the tests and see the plan | Python 3.11+ (or uv) | 2 min | [A](#a-run-the-tests-any-os) |
| Check the published numbers myself | the same | 1 min | [B](#b-check-the-published-numbers) |
| Use Docker instead of a local Python | Docker | 3 min | [C](#c-docker-any-os) |
| Look at the recorded episodes | a browser | – | [episodes](results/episodes/README.md), [releases](https://github.com/felixapel/agentic-ai-group-project/releases) |
| Run a live episode on the emulator | Linux x86-64 with KVM (hardware virtualization), 16 GB RAM, 15 GB disk, an Anthropic key | first setup, then ~1 min and ~$0.01 per `ContactsAddContact` episode (composite task: up to ~$0.07) | [D](#d-live-episode-linux-with-kvm) |
| Reproduce the whole study | the same, at tag `v1.0.0` (series 2: `v1.1.0`, series 3: `v1.4.0`); a `main` with other `src/` refuses a series' manifests | ~45 min, ~$0.45 for 18 episodes | [evaluation.md](docs/evaluation.md#protocol) |

### A. Run the tests (any OS)

No emulator, model or key. Clone the review branch with a GitHub account that has access to
this private repository. On macOS and Linux:

```bash
git clone --branch fix/emmanuel-extension-review --single-branch https://github.com/felixapel/agentic-ai-group-project.git agent
cd agent
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -e ".[anthropic]" -r requirements/test-images.txt
python -B -m unittest discover -s tests
gui-agent plan --phase final
```

Windows (PowerShell):

```powershell
git clone --branch fix/emmanuel-extension-review --single-branch https://github.com/felixapel/agentic-ai-group-project.git agent
cd agent
py -3.13 -m venv .venv
.venv\Scripts\Activate.ps1
python -m pip install -e ".[anthropic]" -r requirements/test-images.txt
python -B -m unittest discover -s tests
gui-agent plan --phase final
```

To inspect the exact packaged snapshot instead, clone `06_git-repository-v1.5.0-rc.1.bundle`
from the extracted local ZIP. It lands on `45ceb672` (363 tests); the GitHub branch also carries
the later comparison and package tools and documentation. The candidate tag and ZIP have not been
published as a GitHub release.

`py -3.13` picks an installed Python 3.13; any 3.11 or newer works (`py -0` lists them). If
PowerShell refuses to run `Activate.ps1`, allow scripts for this window first:
`Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass`.

Or, with [uv](https://docs.astral.sh/uv/) on any OS (it fetches Python 3.11 itself):
`uv sync --frozen --all-extras`, then
`uv pip install -r requirements/test-images.txt`,
`uv run --no-sync python -B -m unittest discover -s tests` and
`uv run --no-sync gui-agent plan --phase final`. Reinstall the test-only image pins after any
later exact sync that removes them.

**It worked if** the local suite ends with `Ran 407 tests` and `OK`, and the plan prints
`18 pending rows; 0 model/emulator calls.` Problems: [setup.md](docs/setup.md#troubleshooting).
Linux CI has zero skips with the SDK and image pins installed; macOS is expected to match but
has not been rerun on this branch. Windows skips four: two POSIX-only process-group tests, and two
symlink tests unless Developer Mode or admin rights allow creating symlinks. Docker's four
intentional image-library skips are documented separately in the validation note.

### B. Check the published numbers

After A, rebuild a report from the raw run files in git and compare it with the published one:

```bash
gui-agent report results/raw/d1e76b71df9d42839743a68054acd00a --output-dir runs/check
git diff --no-index results/summary.md runs/check/summary.md   # no output: identical
```

More in [results/README.md](results/README.md#check-the-numbers-yourself).

### C. Docker (any OS)

Docker Desktop (Windows, macOS) or Docker Engine (Linux) must be running. The image contains
no keys; `check` and `plan` run without network access.

```bash
docker compose build
docker compose run --rm check   # the test suite
docker compose run --rm plan    # a plan, without emulator or model calls
```

To test your API key from Docker, put it in `.env` (`cp .env.example .env`) and run
`docker compose run --rm probe`: one real request to the model, about $0.0002. Details:
[setup.md](docs/setup.md#api-keys).

### D. Live episode (Linux with KVM)

Follow [docs/setup.md](docs/setup.md#live-host-linux) once: install the prerequisites, run
`scripts/setup_androidworld.sh` (it also creates the AVD, the Android Virtual Device that
emulates the phone), set up the task apps, and put your `ANTHROPIC_API_KEY` in `.env`. After that, start the
emulator ([setup step 2](docs/setup.md#2-start-the-emulator)) and run an episode. For this
candidate, each live episode needs its own reviewed command, limits and approval under
[AGENTS.md](AGENTS.md); the example below is not authorization to start any episode.

```bash
tmux new-session -d -s aw-emulator "$HOME/Android/Sdk/emulator/emulator -avd AgenticTum_Disposable -port 5554 -no-snapshot -grpc 8554 -no-window -no-audio"
sleep 20                           # the emulator boots in about 12 s
export PATH="$HOME/.local/share/androidworld/venv/bin:$PATH"
gui-agent doctor --live            # every check must say [ok]
gui-agent run --phase development --tasks ContactsAddContact --trials 1 --variants baseline \
  --reasoning-effort high --emulator-only --allow-task-data-reset
gui-agent report runs/<collection-id> --output-dir runs/<collection-id>/report
```

The run prints its folder (`Recorded attempts: …/runs/<collection-id>`). The video, the
screenshots the model saw and the step trace are in its `attempts/` folder.

## Model providers

The study uses `anthropic` (the default). `--provider` picks another endpoint: OpenAI, Gemini,
OpenRouter, DeepSeek, opencode, local vLLM, LM Studio or Ollama servers, or any OpenAI- or
Anthropic-compatible URL. Every setting is frozen into each run, and each decision makes exactly
one request: no retries, no redirects, no fallback model. The provider list, key variables and
flags are in [docs/providers.md](docs/providers.md).

## Repository layout

```text
src/gui_agent/
  agent.py         GuiAgent.step() loop, action contract, episode evaluation
  policy.py        prompt, action schema, output normalization, model identity check
  providers/       OpenAI Responses, OpenAI-compatible chat, Anthropic Messages, Ollama, presets
  android_env.py   AndroidWorld observation and action adapter with stale-screen guards
  tasks.py         three default tasks, two opt-in tasks, seeds and the paired plan
  runner.py        freeze, manifest, one supervised worker per episode, collection files
  device.py        adb (Android Debug Bridge), AVD identity, emulator recording, Markor reset
  supervisor.py    watchdog, phase deadlines, emulator lock, atomic files
  report.py        run log, task x variant table, CSV/JSON
  doctor.py        readiness checks and the one-request probe
  cli.py           gui-agent plan | freeze | run | report | doctor
  dotenv.py        .env loader (real environment variables win)
  __main__.py      python -m gui_agent; also the entry point of each worker process
tests/             stdlib unittest; no emulator and no network
scripts/           live-host setup; episode pages, usage and cache tables (usage_breakdown.py),
                   per-episode trajectory dumps (trajectory.py), release assets
requirements/      exact package sets: live-linux.txt (live host), docker.txt (image)
data/              the frozen inputs of each series (final, series 2, series 3) and their SHA-256
results/           report tables, episode pages, raw traces (videos: release)
docs/              results, failure analysis, model card, evaluation, architecture,
                   setup, providers, presentation, slides
```

## Team

Five students: Felix Apel, Fiorella Medina, Emmanuel Gyabaah, Yihan Xue and Gary Onofre. Felix
Apel built the agent, the harness and the runs. Emmanuel Gyabaah analysed how the agent keeps
context and decides it is done (issue #41). He built the transcript memory with prompt
caching, the progress list, open issues and the completion gate measured in series 3 (PR #49,
merged with review fixes as #51), the trajectory dump (PR #50, merged as #53), and ran the Mac
replication; #56 adds his original commits to `main`'s history. Fiorella Medina recorded
the failure classes of the episodes that did not pass, after checking the videos (PR #40). The other roles are
task walkthroughs, video review and failure annotation, failure analysis, slides and
rehearsal (defined in [presentation.md](docs/presentation.md); people are assigned in the
repository issues). See [CONTRIBUTING.md](CONTRIBUTING.md) for how we work.

Emmanuel Gyabaah also designed and authored the post-presentation extension itself, in 17
original commits that keep his authorship:

- [#62](https://github.com/felixapel/agentic-ai-group-project/pull/62): the opt-in
  `ExpenseAddMultipleFromMarkor` and `OsmAndTrack` tasks, task-parameter serialization,
  cross-app progress notes, loop alerts and scrolling inside an element.
- [#63](https://github.com/felixapel/agentic-ai-group-project/pull/63): pixel-aware progress
  and tap checks, screen settling, status-bar exclusion and feedback on typed accents.
- [#64](https://github.com/felixapel/agentic-ai-group-project/pull/64): cross-app value
  provenance in the completion gate, selection markers, unsourced-typing alerts,
  first-infeasible feedback and preserving partial work.
- [#65](https://github.com/felixapel/agentic-ai-group-project/pull/65): app skills, with the
  OsmAnd skill.
- [#66](https://github.com/felixapel/agentic-ai-group-project/pull/66): the OsmAnd exploration
  account in [osmand-exploration.md](docs/osmand-exploration.md).

Felix's separate follow-up commits on top of them were Codex-assisted, with independent
read-only agent reviews. They hold three defect fixes, regressions, CI dependency setup,
documentation and candidate packaging tools; a later Windows review and documentation update
was assisted by Claude Code. The ten separately labelled development episodes (D01–D10) ran
under Felix's specific authorization. Their official scores, recordings and
engineering reviews remain separate from full playback or human sign-off.

**AI assistance.** The code and docs were written with AI coding assistants (Claude Code,
Codex), directed and reviewed by the team. Every verified historical result comes from a recorded
AndroidWorld episode scored by the official verifier. The separately labelled OsmAnd account
is author-reported and its supporting logs are unavailable here. Failure classes were proposed from the
traces; a teammate recorded the class of every episode that did not pass after checking the
videos (one watched in full, the key steps of the others).

## Citation

The benchmark and its task verifiers are AndroidWorld (Google Research):

```bibtex
@misc{rawles2024androidworlddynamicbenchmarkingenvironment,
      title={AndroidWorld: A Dynamic Benchmarking Environment for Autonomous Agents},
      author={Christopher Rawles and Sarah Clinckemaillie and Yifan Chang and Jonathan Waltz and Gabrielle Lau and Marybeth Fair and Alice Li and William Bishop and Wei Li and Folawiyo Campbell-Ajala and Daniel Toyama and Robert Berry and Divya Tyamagundlu and Timothy Lillicrap and Oriana Riva},
      year={2024},
      eprint={2405.14573},
      archivePrefix={arXiv},
      primaryClass={cs.AI},
      url={https://arxiv.org/abs/2405.14573},
}
```

No license is assigned: this is a private course repository.
