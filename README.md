# GUI agent for AndroidWorld

[![CI](https://github.com/felixapel/agentic-ai-group-project/actions/workflows/ci.yml/badge.svg)](https://github.com/felixapel/agentic-ai-group-project/actions/workflows/ci.yml)

Group project for the TUM Agentic AI block course. One `GuiAgent.step()` loop reads an Android
screen (screenshot plus accessibility tree), asks a vision-language model for one JSON action,
validates the action and executes it on an emulator. When the agent stops, AndroidWorld's
official verifier scores the episode. Every episode is screen-recorded.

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

**Experiment.** Two policy variants get the same observations, model and budgets. `baseline`
proposes one action. `evidence_state` also cites the screen elements it relies on, predicts the
next screen, and checks that prediction on the following turn. The final study ran 3 tasks ×
3 frozen cases × 2 variants = 18 recorded episodes on held-out seeds 201–203, with Claude Haiku
5.5 (`claude-haiku-5-5`, effort `high`). Series 2 ran the same 18 cases again after a fix,
plus 6 composite episodes on new held-out seeds 301–303. See [evaluation](docs/evaluation.md).

## Results

8 Oct 2026, verifier PASS out of 3 per task and variant. v1.0.0 is the frozen final study;
series 2 ran the same cases, with identical task parameters, after two fixes from the failure
analysis.

| Task (course row) | v1.0.0 `baseline` | v1.0.0 `evidence_state` | Series 2 `baseline` | Series 2 `evidence_state` |
| --- | --- | --- | --- | --- |
| `ContactsAddContact` (warm-up) | **3/3** | **3/3** | **3/3** | **3/3** |
| `MarkorCreateNote` (real work) | **3/3** | **3/3** | **3/3** | 2/3 |
| `MarkorCreateNoteAndSms` (multi-app) | 0/3, 3 partial (0.5) | 0/3, 3 partial (0.5) | **3/3** | **3/3** |
| `MarkorCreateNoteAndSms`, new seeds 301–303 | – | – | **3/3** | **3/3** |

- **Single-app tasks: 23 of 24 across both series.** v1.0.0 passed all 12 in 7–9 steps and
  40–82 s. Series 2 passed 11; one `evidence_state` episode typed the note and declared done
  without saving it.
- **Composite task, v1.0.0: one lost dot, six partial scores.** The SMS reached the right
  number with the right text every time (in two episodes it was sent twice). But the first
  composite episode typed `txt` instead of `.txt` into Markor's extension field, and Markor
  carried that dotless extension into every later episode. AndroidWorld resets app data, not
  app settings.
- **Composite task, series 2: 12 of 12.** Before every Markor episode the worker now removes
  the extension Markor remembers, and the prompt asks for values typed exactly, including
  punctuation. Every note got its exact name, `.txt` on a held-out seed included, and every
  SMS went out once.
- **`evidence_state` noticed, but did not fix.** In v1.0.0 its evidence register flagged the
  wrong file name in all three of its composite episodes; it still declared success. Neither
  series shows a difference between the variants.
- **Cost:** $0.44 for the 18 v1.0.0 episodes and $0.46 for the 24 of series 2, at list price.

Details: [results](docs/results.md), [failure analysis](docs/failure-analysis.md),
[model card](docs/model-card.md).

## Find everything

| You want | Go to |
| --- | --- |
| The results and what they mean | [docs/results.md](docs/results.md) |
| Every episode: goal, video, every screen, every step | v1.0.0: [results/episodes](results/episodes/README.md) · series 2: [results/series2/episodes](results/series2/episodes/README.md) |
| Videos and full-size screenshots | the [v1.0.0](https://github.com/felixapel/agentic-ai-group-project/releases/tag/v1.0.0) and [v1.1.0](https://github.com/felixapel/agentic-ai-group-project/releases/tag/v1.1.0) (series 2) releases, `SHA256SUMS` included |
| Raw logs: traces and per-attempt results | [results/raw](results/raw) and [results/series2/raw](results/series2/raw), explained in [results/README.md](results/README.md) |
| The course run log, one row per run | [results/run-log.md](results/run-log.md) · series 2: [final](results/series2/final/run-log.md), [confirmation](results/series2/confirmation/run-log.md) |
| Failure analysis and the before/after improvement | [docs/failure-analysis.md](docs/failure-analysis.md) |
| Model, configuration, cost, latency | [docs/model-card.md](docs/model-card.md) |
| Where each course requirement is met | [docs/evaluation.md](docs/evaluation.md#course-requirements-and-where-they-are-met) |
| Protocol: tasks, seeds, freeze, counting | [docs/evaluation.md](docs/evaluation.md) |
| How the agent works | [docs/architecture.md](docs/architecture.md) |
| Slides | [docs/slides/slides.pdf](docs/slides/slides.pdf) (source: [slides.md](docs/slides/slides.md)) |
| Talk plan and Q&A preparation | [docs/presentation.md](docs/presentation.md) |
| Run it yourself | [Get started](#get-started) below, details in [docs/setup.md](docs/setup.md) |
| Use another model or endpoint | [docs/providers.md](docs/providers.md) |
| How we work, how to review a video | [CONTRIBUTING.md](CONTRIBUTING.md) |
| Who does what | [issues](https://github.com/felixapel/agentic-ai-group-project/issues) |

## Get started

Pick what you want to do. Everything except live runs works on Windows, macOS and Linux.

| I want to | Needs | Time | How |
| --- | --- | --- | --- |
| Run the tests and see the plan | Python 3.11+ (or uv) | 2 min | [A](#a-run-the-tests-any-os) |
| Check the published numbers myself | the same | 1 min | [B](#b-check-the-published-numbers) |
| Use Docker instead of a local Python | Docker | 3 min | [C](#c-docker-any-os) |
| Look at the recorded episodes | a browser | – | [episodes](results/episodes/README.md), [releases](https://github.com/felixapel/agentic-ai-group-project/releases) |
| Run a live episode on the emulator | Linux x86-64 with KVM, 16 GB RAM, 15 GB disk, an Anthropic key | first setup, then ~1 min and ~$0.01 per episode | [D](#d-live-episode-linux-with-kvm) |
| Reproduce the whole study | the same | ~45 min, ~$0.45 for 18 episodes | [evaluation.md](docs/evaluation.md#protocol) |

### A. Run the tests (any OS)

No emulator, model or key. macOS and Linux:

```bash
git clone https://github.com/felixapel/agentic-ai-group-project.git
cd agentic-ai-group-project
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -e ".[anthropic]"
python -B -m unittest discover -s tests
gui-agent plan --phase final
```

Windows (PowerShell):

```powershell
git clone https://github.com/felixapel/agentic-ai-group-project.git
cd agentic-ai-group-project
py -3.13 -m venv .venv
.venv\Scripts\Activate.ps1
python -m pip install -e ".[anthropic]"
python -B -m unittest discover -s tests
gui-agent plan --phase final
```

Or, with [uv](https://docs.astral.sh/uv/) on any OS (it fetches Python 3.11 itself):
`uv sync --all-extras`, then `uv run python -B -m unittest discover -s tests` and
`uv run gui-agent plan --phase final`.

**It worked if** the tests end with `Ran … tests` and `OK` (a few skips are fine), and the plan prints
`18 pending rows; 0 model/emulator calls.` Problems: [setup.md](docs/setup.md#troubleshooting).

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
`scripts/setup_androidworld.sh`, start the emulator, set up the task apps, and put your
`ANTHROPIC_API_KEY` in `.env`. After that, each live episode is:

```bash
export PATH="$HOME/.local/share/androidworld/venv/bin:$PATH"
gui-agent doctor --live            # every check must say [ok]
gui-agent run --phase development --tasks ContactsAddContact --trials 1 --variants baseline \
  --reasoning-effort high --emulator-only --allow-task-data-reset
gui-agent report runs/<collection-id> --output-dir runs/<collection-id>/report
```

The run prints its folder (`Recorded attempts: …/runs/<collection-id>`). The video, the
screenshots the model saw and the step trace are in its `attempts/` folder.

## Model providers

The project uses `anthropic` (the default). One flag picks another endpoint. Every setting is
frozen into each run, and each decision makes exactly one request: no retries, no redirects, no
fallback model. Details are in [docs/providers.md](docs/providers.md).

| `--provider` | API | Key variable |
| --- | --- | --- |
| `anthropic` (default) | Anthropic Messages (official SDK) | `ANTHROPIC_API_KEY` |
| `openai` | OpenAI Responses | `OPENAI_API_KEY` |
| `gemini` | Gemini OpenAI-compatible endpoint | `GEMINI_API_KEY` |
| `openrouter` | OpenRouter | `OPENROUTER_API_KEY` |
| `deepseek` | DeepSeek (text only) | `DEEPSEEK_API_KEY` |
| `opencode` | opencode Go (Anthropic-compatible) | `OPENCODE_API_KEY` |
| `vllm`, `lmstudio`, `ollama` | local servers | none |
| `openai-compatible`, `anthropic-compatible` | any such endpoint, with `--base-url` | optional |

## Repository layout

```text
src/gui_agent/
  agent.py         GuiAgent.step() loop, action contract, episode evaluation
  policy.py        prompt, action schema, output normalization, model identity check
  providers/       OpenAI Responses, OpenAI-compatible chat, Anthropic Messages, Ollama, presets
  android_env.py   AndroidWorld observation and action adapter with stale-screen guards
  tasks.py         the three tasks, seeds and the paired plan
  runner.py        freeze, manifest, one supervised worker per episode, collection files
  device.py        adb, AVD identity, emulator console recording
  supervisor.py    watchdog, phase deadlines, emulator lock, atomic files
  report.py        run log, task x variant table, CSV/JSON
  doctor.py        readiness checks and the one-request probe
  cli.py           gui-agent plan | freeze | run | report | doctor
tests/             stdlib unittest; no emulator and no network
scripts/           live-host setup; episode pages, usage table and release assets
requirements/      exact package sets: live-linux.txt (live host), docker.txt (image)
data/              the frozen final inputs and their SHA-256
results/           report tables, episode pages, raw traces (videos: release)
docs/              results, failure analysis, model card, evaluation, architecture,
                   setup, providers, presentation, slides
```

## Team

Five students. Felix Apel built the agent, the harness and the runs. The other roles are task
walkthroughs, video review and failure annotation, failure analysis, slides and rehearsal.
They are assigned in the repository issues. See [CONTRIBUTING.md](CONTRIBUTING.md) for how we
work.

**AI assistance.** The code and docs were written with AI coding assistants (Claude Code,
Codex), directed and reviewed by the team. Every reported result comes from a recorded
AndroidWorld episode scored by the official verifier. Failure classes are proposed from the
traces and confirmed by human review of the videos (pending for the final study).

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
