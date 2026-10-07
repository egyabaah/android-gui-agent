# Agentic AI group project: a GUI agent for AndroidWorld

This repository contains the group's GUI agent, offline tests, experiment plan, and project evidence. The agent observes a screen, proposes one validated action at a time, records a trace, and checks the final state with an external task verifier. The study tests whether explicit memory of observed numbers, exact Python arithmetic, and a phase controller help on `BrowserMultiply`.

| Difficulty | Task | Official outcome |
|---|---|---|
| Easy | `ContactsAddContact` | The requested contact exists. |
| Intermediate | `MarkorCreateNote` | The requested note exists. |
| Memory | `BrowserMultiply` | The product of five displayed factors is submitted. |

The [task selection and Codex Desktop handoff](docs/TASK_SELECTION.md) records the full 15-task course menu, AndroidWorld complexity values, why these three were selected, and the pending HyperQwen integration.

**Status, 7 October 2026:** The offline suite passes. On the prepared Linux laptop, the adapter read an AndroidWorld screen and accessibility tree; all three tasks initialized, returned a pre-action verifier score of 0, and cleaned up. A short emulator-console WebM played back. No complete agent episode has been evaluated on AndroidWorld, so there are no official success results yet. The [18-row plan](data/experiment_plan.json) has pending/null outcomes. Any files under `evidence/synthetic/` are explicitly labelled simulator or model-on-simulator data.

## Run the project

Python 3.11 or newer can run the offline tests without AndroidWorld, an emulator, or a model:

```bash
python3 -B -m unittest discover -s tests -v
python3 -B agent/demo.py
python3 -B agent/evaluar_androidworld.py --plan
```

The demo produces 18 **scripted fixture** episodes under `agent/resultados_demo/` and makes zero model calls. The plan command writes pending rows to `agent/plan_evaluacion.json`; it does not operate the emulator. Generated outputs are ignored by Git until the team selects and reviews evidence for `evidence/`.

For a real run, follow [setup and execution](docs/SETUP.md). The current runner schedules 18 sequential episodes: three tasks × three seeds × two variants. Do a single full pilot first and add bounded episode selection before launching a formal batch; the `--execute` command currently starts the full schedule.

## Repository map

- `agent/`: `GuiAgent.step()`, task adapters, Ollama policy, synthetic environment, and AndroidWorld runner.
- `project_io.py`: the project's JSON/CSV and native Ollama HTTP helpers.
- `tests/`: focused offline GUI behavior tests.
- `data/experiment_plan.json`: planned trials, **not results**.
- `docs/`: [assignment brief](docs/ASSIGNMENT.md), [architecture](docs/ARCHITECTURE.md), [setup](docs/SETUP.md), [execution plan](docs/PROJECT_PLAN.md), and [submission checklist](docs/SUBMISSION.md).
- `evidence/`: reviewed project-only data, with simulator and AndroidWorld results kept distinct.

The improvement is a **bundle**: observed-value slots, Python multiplication, and phase constraints. The scripted fixture deliberately fails the baseline memory case; that establishes a software test, not model performance. Any report of improvement must use real paired AndroidWorld trials with the same model, task parameters, observation mode, and budget, with verifier scores and playable videos checked against traces.
