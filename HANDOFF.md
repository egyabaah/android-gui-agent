# Continue on the laptop — 7 October 2026

Read this file, `AGENTS.md`, [status](docs/STATUS.md) and [setup](docs/SETUP.md) before changing or running the project. This handoff describes the working implementation, not a completed benchmark.

## Repository state

- Canonical remote: `http://192.168.0.122:3010/felix/agentic-ai-group-project`.
- Delivery branch: `codex/option-b-runtime`, based on `feature/project-evidence-handoff` at `cb3b9016bf67f62a386125fda752f1d245564f94`.
- Main was `42c80767e79d510b2e97d22d5abec0c8bbf3f4d4` when rechecked. The delivery uses a separate branch; it does not replace the original handoff or main.
- Runtime source SHA-256 checked locally: `d24b5bc75649ca6eb627d93a9532b3edb8e3b3aa04b94e766120b7db0e8210df`. This hashes `agent/*.py` and `project_io.py` bytes. Recompute on the execution host; line-ending changes can alter it. Freeze on the host that will collect the runs.
- Delivery configuration uses empty credential placeholders and environment-variable names. This session did not save the supplied SSH password. Configure credentials privately on the execution host; this handoff makes no claim about an audit of all historical commits.

The final chat confirmation contains the pushed commit SHA. A successful push does not establish a green CI job or a live Android result.

## Preserve the existing CLI checkout

From the laptop's existing project repository, first inspect:

```bash
git status --short
git branch --show-current
git log -3 --oneline
git remote -v
git worktree list
```

Keep any local or unpushed work. Fetching does not merge it. If the following local branch and sibling directory do not already exist, create an isolated worktree:

```bash
git fetch origin refs/heads/codex/option-b-runtime:refs/remotes/origin/codex/option-b-runtime
git worktree add -b codex/option-b-laptop ../agentic-ai-option-b origin/codex/option-b-runtime
cd ../agentic-ai-option-b
git log -1 --oneline
```

If either name already exists, inspect/reuse it or choose another unused name. Do not reset, clean, stash or overwrite existing work to make these commands pass. A separate clone of the delivery branch is also acceptable if there is no existing clone. No SSH is required by the project: run these commands directly in the laptop terminal.

## Accepted scope and decisions

Felix accepted **ContactsAddContact / MarkorCreateNote / MarkorCreateNoteAndSms**, one task per course row. The other four members still need a group briefing and explicit role allocation. Felix + Codex own engineering; the teammates can own task walkthroughs, evidence review, analysis and presentation.

Minimum course evidence: three recorded evaluated attempts per task, nine total. Proposed experiment: baseline and `evidence_state`, three matched cases per task, **18 final episodes**. Development cases use seeds 101–103; final cases use 201–203. These are pending cases, not results. Every started failure remains part of the evidence. The composite can score partially; only 1.0 is full verified completion.

Presentation: Friday 9 October, approximately 30 minutes according to Felix. Prepare 28 minutes plus buffer and a 15-minute cut. Exact slot, submission channel/deadline and Q&A timing remain unconfirmed. See [presentation](docs/PRESENTATION.md).

Model choice remains open. The default CLI ID is provisional `gpt-6.1-sol`; OpenAI Responses, OpenAI-compatible chat and native Ollama are implemented. HyperQwen is optional and depends on endpoint reachability and actual checkpoint/image support. See [model selection](docs/MODEL_SELECTION.md); do not silently switch models mid-series.

## Implemented and checked

- One bounded `GuiAgent.step()` loop with shared observed history, validated actions, independent final verifier and separate completion claim.
- Provider image/schema transports, explicit returned-model identity checks, bounded redacted error traces, no hidden retry or fallback.
- SMS action support; fresh-target validation; policy/request/action limits; phase and parent-process watchdogs.
- Exact task selectors; materialized paired inputs; original manifest digest; immutable attempt IDs and ledger.
- Recording before the first agent observation; per-emulator exclusive lock; quarantine after uncertain action/recorder/cleanup outcomes.
- **71 offline tests passed on Windows Python 3.14.4**. Provider, core, runner lifecycle and portability received independent read-only review after edits. See [status](docs/STATUS.md) for the measured scope.
- Docker/Compose offline workspace and instructions. YAML and file paths were checked; Docker itself was not installed here, so no image was built or run.

The old BrowserMultiply simulator and its evidence remain historical. It is not a substitute for the accepted SMS composite or a measured model result.

## Next executable gate

1. Inspect the selected host, existing AndroidWorld checkout, AVD and Python environment without overwriting them. Previously reported laptop paths are in [setup](docs/SETUP.md), but current state has not been inspected from this Windows session. Expected AndroidWorld SHA: `2dfc5ca3dc590efe9c72ce768f2b04182f2f75c7`.
2. Run offline checks in the actual Python environment. If Docker is already available, also build and run the common container; do not treat it as the Android backend.

```bash
python -B -m unittest discover -s tests -v
python -B agent/evaluar_androidworld.py --plan --tasks ContactsAddContact --trials 1 --variants baseline
docker compose build
docker compose run --rm check
docker compose run --rm plan
```

The Python commands assume the AndroidWorld virtual environment is activated. Docker is optional for native live execution. Missing Docker/KVM is a platform setup issue, not a reason to change the benchmark.

3. Confirm the disposable AVD identity, app installation (especially Simple SMS Messenger), gRPC/ADB connection, emulator acceleration and recorder support. Walk through the three tasks manually using synthetic data. The harness does not install Android apps because it connects with `emulator_setup=False`.
4. Configure a provider key through a private environment variable; never put it into source, handoff, logs or a command committed to Git. No key was configured and no paid inference was made here.
5. Run **one** Contacts development episode using the exact command in [setup](docs/SETUP.md). The command's named disposable AVD and reset acknowledgement are required. Inspect real model output, official score, full recording and cleanup. Preserve errors and partial evidence.
6. Verify an actual recording longer than three minutes and full playback before trusting the console recorder for long episodes. The offline 400-second fixture only checks bookkeeping.
7. Continue to Markor and the SMS composite; perform the bounded model/intervention comparison. Freeze only after code, model, observation mode and budgets are fixed. Keep `final_inputs.json` and its `.sha256` sidecar unchanged.
8. Collect/review the paired final runs. Every abnormal worker exit or uncertain cleanup stops the batch and quarantines the AVD lock. Reconcile the emulator and possible Save/Send outcomes before releasing a lock or starting a new attempt; never invoke `--worker-request` directly.

Native Linux is the live reference target. The common container currently supports offline development only. A full Linux/KVM benchmark image and equivalent Mac/Windows live execution remain unimplemented/unverified; the upstream remote API is not a drop-in replacement for accessibility observations, frozen params, recording and lifecycle control. See [portability](docs/PORTABILITY.md).

## Evidence and delivery work

Each live collection is written to `agent/resultados_androidworld/<collection>/` (ignored by Git). Keep original videos, screenshots, traces, attempts and partial results. Review/redact before publishing any curated evidence; store full videos in durable group storage with a hash index and tested access. No real run or final score exists for this implementation yet.

Complete the [requirements](docs/REQUIREMENTS.md), model card, failure analysis, contribution log and report templates from real evidence. Explain unchanged or worse treatment outcomes honestly. Never substitute the historical injected failure for a genuine AndroidWorld failure.

For the next Codex CLI session, ask it to read this handoff and the actual branch state, verify the existing environment, and continue at the first incomplete gate. Do not restart the project, replace the accepted tasks without discussion, or claim the offline tests establish a completed project.
