# Setup and live runbook

Start with [the common Docker/offline workflow](PORTABILITY.md) on any group member's Windows, macOS or Linux machine. SSH is optional remote administration, not part of the agent or the course requirements. The Docker image in this repository does not contain AndroidWorld or an emulator.

For **live evaluation**, select one prepared execution host. Native Linux with accelerated Android is the current reference target; portability of live runs on other platforms remains to be validated. Keep the runner, AndroidWorld, ADB, emulator and recording directory together. The runner has no remote benchmark client, and exposing ADB alone would not satisfy its recording and lifecycle contract.

Use Python 3.11 in a dedicated environment, install the pinned [AndroidWorld revision](https://github.com/google-research/android_world/tree/2dfc5ca3dc590efe9c72ce768f2b04182f2f75c7) following its installation instructions, and prepare a dedicated Pixel 6 / API 33 AVD and task apps before execution. Check your platform's emulator acceleration. The runner uses `emulator_setup=False`; it does not perform first-time SDK/app installation. Do not upgrade an existing environment or touch personal devices just to follow an example.

The commands below use `python` from that activated environment. The AVD name `AgenticTum_Disposable` is an example that must match the dedicated AVD you create; it is not a hardcoded laptop dependency. Prior laptop repository notes report these optional existing resources:

- Python: `~/.local/share/androidworld/venv/bin/python`
- AndroidWorld: `~/.local/share/androidworld/repo`, expected revision `2dfc5ca3dc590efe9c72ce768f2b04182f2f75c7`
- SDK: `~/Android/Sdk`; AVD: `AgenticTum_Disposable`; console 5554; gRPC 8554.

If reusing the laptop, recheck these, its branch and dirty/unpushed work. These paths are documented history, not newly verified access. Otherwise use the paths on your selected host. Run from this repository root with the AndroidWorld environment active. Do not run the historical setup commands against personal device data.

## 1. Read-only checks and offline tests

```bash
git status --short
git branch --show-current
git log -1 --oneline
python -B -m unittest discover -s tests -v
python -B agent/evaluar_androidworld.py --plan --tasks ContactsAddContact --trials 1 --variants baseline
```

Verify the selected disposable AVD and that Contacts, Markor and Simple SMS Messenger are installed. Check locale/timezone/display/app versions and complete a manual task walkthrough. No personal accounts or real SMS recipients. The benchmark's synthetic setup and its verifier define success.

## 2. Configure one provider privately

OpenAI uses `OPENAI_API_KEY` from the process environment. Set it securely on the execution host; do not paste a credential into a committed script or trace. `.env.example` is documentation only: the runner does not automatically load `.env`.

Default CLI: `--provider openai --model gpt-6.1-sol`. Astra uses the same transport with an explicitly selected model. Neither has been benchmarked here.

HyperQwen is an optional candidate if reachable from the selected execution host: `--provider compatible --base-url http://192.168.0.122:8000/v1 --model qwen3.8-27b`. That private LAN address is not a portable default for teammates outside the network. If it requires authentication, specify a variable name with `--api-key-env GUI_API_KEY`; keyed LAN HTTP additionally needs `--allow-insecure-http`. This does not restart or reconfigure the server. Verify the real checkpoint/quantization separately. Native Ollama: `--provider ollama --base-url http://localhost:11434 --model EXACT_INSTALLED_ID`. Hosted APIs avoid requiring each member to own a model GPU, but still require account access and an actual inference test.

Missing credentials are rejected before task initialization. API/schema errors and returned-model mismatches remain real development failures with trace evidence. If an API returns a snapshot name for an alias, inspect it and explicitly add `--expected-returned-model EXACT_RETURNED_ID` to both freeze and execution. Never loosen identity validation merely to hide an unexpected backend model.

## 3. One recorded development pilot

This command is implemented. It restores benchmark task data on **only the named disposable AVD** and executes one selected attempt:

```bash
python -B agent/evaluar_androidworld.py --execute --phase development --tasks ContactsAddContact --trials 1 --variants baseline --provider openai --model gpt-6.1-sol --emulator-only --allow-task-data-reset --avd-name AgenticTum_Disposable --androidworld-revision 2dfc5ca3dc590efe9c72ce768f2b04182f2f75c7
```

Replace the provider arguments as a group when selecting another candidate. Credential presence/configuration is not a successful inference smoke. Start with one pilot; review the real response, task score, full video and cleanup before the hard-task pilot or any full batch. The runtime verifies the installed Git SHA and rejects tracked changes in AndroidWorld.

## 4. Freeze inputs after development

`--freeze` uses official task classes to generate actual params once per case, then gives paired variants identical copies. It calls no model or emulator. Do not freeze before model settings, code, budgets and intervention are fixed. Keep development and final cases separate.

```bash
python -B agent/evaluar_androidworld.py --freeze data/final_inputs.json --phase final --provider openai --model gpt-6.1-sol --androidworld-revision 2dfc5ca3dc590efe9c72ce768f2b04182f2f75c7
```

The command refuses to overwrite an existing freeze. Save provider settings/flags consistently. Source hash, params and their hashes are checked on execution; a changed configuration is a new study series. The stored manifest still contains pending results, never actual task success.

The command also writes the original byte digest to `data/final_inputs.json.sha256`. Preserve both files. Execution requires that digest, or the same explicitly recorded `--manifest-sha256`, and retains it in every selected attempt even across separate subset runs. Editing task params and recomputing their internal hash does not bypass the original manifest digest.

## 5. Collect the paired evaluation

```bash
python -B agent/evaluar_androidworld.py --execute --phase final --manifest data/final_inputs.json --provider openai --model gpt-6.1-sol --emulator-only --allow-task-data-reset --avd-name AgenticTum_Disposable --androidworld-revision 2dfc5ca3dc590efe9c72ce768f2b04182f2f75c7
```

Three tasks × three cases × two variants = 18 selected attempts, sequentially, with alternate pair order. `--tasks`, `--trials` and `--variants` can select a pilot/subset from the frozen file; planning and execution use the same selector. A repeated command creates new attempt IDs and a new collection directory. It does not resume or erase prior attempts. Document any replacement and retain all original results.

## 6. Review artifacts and recover

Each collection under `agent/resultados_androidworld/<id>/` contains inputs.json, results.json/CSV, attempts.jsonl and attempt folders. Each attempt keeps request.json (no API key), worker.log, phase/result checkpoints, screenshots, trace, recording metadata and WebM when available. Scores may be null, 0, partial or 1; do not reduce all non-success conditions to the same failure.

Check every full video for start/end, readability and continuity; compare it to the trace and verifier. File presence and a stop acknowledgement do not prove full capture. Keep original WebMs and an immutable hash index in durable group storage. A demo clip is an additional artifact, not a replacement recording.

On a hung phase, abnormal worker exit or uncertain cleanup, the parent quarantines its shared lock and stops. Its path is recorded in results metadata. Do not simply delete the lock and retry. First confirm the worker/child operations are stopped, inspect the partial recording/last action, reconcile possible Save/Send completion, and restore the named disposable task state through reviewed official setup. Release the lock only after that explicit operational review. Never kill an unrelated process or reset another AVD.

A recorder command may take effect even when its acknowledgement is lost. The worker attempts to reconcile stop; if stop is not positively acknowledged, the lock remains quarantined. A confirmed stop with a missing file is a separate evidence failure. The internal worker entry point checks parent PID, active lock ownership, explicit reset flags and exact frozen case before task setup; never invoke it directly.

The supervisor does not claim to reverse a submitted device action. Replacements receive new IDs and stay outside the primary first-attempt count. Missing score is unverified; missing video is incomplete evidence even when a score exists. No automatic model failover, dependency upgrade or service restart occurs.

## Environment reproduction still pending

Record actual `python --version`, `python -m pip list --format=json`, AndroidWorld SHA, emulator/image/app versions and tested provider identity on the selected host. Create dependency pins from that verified environment; do not invent a lock from Windows tests. Existing setup notes are preserved in [historical setup](historical/2026-10-07-before-option-b-SETUP.md). Dockerizing live evaluation is a separate acceptance gate: build, app initialization, one scored recorded pilot, long-video playback, cleanup and a second-machine reproduction must all pass before claiming it works for the whole group.
