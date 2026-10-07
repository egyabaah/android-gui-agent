# GUI agent for AndroidWorld — TUM Agentic AI

Continuing from another machine or Codex session? Start with [HANDOFF.md](HANDOFF.md) for the branch, preserved work, completed checks and next live gate.

One `GuiAgent.step()` loop observes the Android screen and accessibility tree, asks a vision-language model for one action, validates it, and executes it. AndroidWorld's official verifier runs after the agent stops. Felix accepted **option B on 7 October 2026**:

| Course row | Task | Official outcome |
| --- | --- | --- |
| Warm-up | `ContactsAddContact` | Requested contact exists. |
| Real work | `MarkorCreateNote` | Requested note exists with its content. |
| Multi-app | `MarkorCreateNoteAndSms` | Note and SMS satisfy both official validators. |

The note workflow is shared; the composite adds cross-app transfer and completion checks. Its instruction already contains the text, so this is not a hidden-information memory benchmark. See [task decision](docs/TASK_SELECTION.md).

**Status:** option B runtime implemented and covered by offline tests. No complete live model-driven AndroidWorld episode or success score has been measured for this version. Laptop setup evidence from the earlier branch applies to the old task set, not to SMS integration. Model choice remains provisional pending development runs; API adapters exist for OpenAI Responses, OpenAI-compatible HyperQwen and native Ollama. No fallback model is selected silently.

## Common start on Windows, macOS and Linux

SSH and Felix's laptop are not project dependencies. With Docker Engine/Desktop and Compose available, use the same offline environment:

```bash
docker compose build
docker compose run --rm check
docker compose run --rm plan
```

This image contains the agent and its offline tests; it does **not** include an Android emulator or establish a benchmark score. Docker build/run validation is still pending. See [portability and platform limits](docs/PORTABILITY.md) before setting up live AndroidWorld. The live runner currently needs Python, AndroidWorld, ADB and the emulator's recording directory on the same execution host; an arbitrary remote ADB endpoint is not supported.

## Start without Docker, a model or emulator

Python 3.11+; these commands use the standard library. On Windows use `python` in place of `python3`:

```bash
python3 -B -m unittest discover -s tests -v
python3 -B agent/evaluar_androidworld.py --plan --tasks ContactsAddContact --trials 1 --variants baseline
python3 -B agent/evaluar_androidworld.py --plan --phase final
```

The first plan has **one** pending row. The second has 18 paired rows, with null results. Plans do not call a model, import AndroidWorld or initialize an emulator. `--trials 1,3` selects trial IDs, not a run count. Invalid or duplicate selectors are rejected.

Follow [setup and live runbook](docs/SETUP.md) for credentials, a named disposable AVD, one recorded development pilot, and frozen final inputs. The live default is a provisional `gpt-6.1-sol` request; use an explicit provider/model when selecting another candidate. A model catalogue is not an inference test.

## Experiment

Both variants receive the same goal, current image/accessibility information, and bounded prior-observation history. `baseline` proposes an action. `evidence_state` also cites current observed elements, predicts a postcondition and assesses its previous prediction on the next turn. These assessments are model claims, never official verifier results. The treatment is a structured evidence/checking bundle, not a proof of better performance.

Use separate development cases, freeze one model/settings/task configuration, then collect three matched cases per task and variant: **18 final episodes**. The course minimum is three recorded evaluations for each of three tasks (nine total); success is not required. Preserve all failures and infrastructure interruptions. See [evaluation](docs/EVALUATION.md), [requirements](docs/REQUIREMENTS.md) and [status](docs/STATUS.md).

## Repository map

- `agent/core.py`: bounded `step()` loop, canonical history, trace and independent final score.
- `agent/model_policy.py`, `providers.py`: shared action contract, image requests and explicit transports.
- `agent/task_registry.py`: accepted task set and installed app-contract checks.
- `agent/evaluar_androidworld.py`, `runtime_support.py`: selectors, materialized inputs, recording, immutable attempts, phase deadlines and exclusive AVD lock.
- `agent/androidworld_adapter.py`: screenshot/accessibility observation and stale-target checks.
- `tests/`: offline fixtures, transport mocks and harmless subprocess watchdog tests.
- `data/experiment_plan.json`: pending final plan, **not measured results**.
- `docs/`, `requirements.json`, `templates/`: technical design, runbook, team work, acceptance and report forms.
- `evidence/`: previous labelled simulator evidence; new live outputs require review before publication.

`agent/demo.py`, `demo_env.py` and `ollama_policy.py` retain the historical BrowserMultiply experiment for regression/provenance. Its fixtures intentionally create a memory failure and do not simulate the new SMS task. Historical `base`/`memoria_calculo` labels are not renamed or merged with new `baseline`/`evidence_state` results.

CI is configured for offline checks only. A workflow file or local green suite does not establish a successful Gitea CI run, provider compatibility or a playable evaluation video. Freeze the live dependency set and runtime image digest from a verified execution environment. No software licence is assigned on the group's behalf.
