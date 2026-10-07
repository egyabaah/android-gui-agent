# Prepare and run AndroidWorld

The [official AndroidWorld installation guide](https://github.com/google-research/android_world#installation) is the authority for its dependencies, Pixel 6/API 33 AVD, app preparation, and emulator launch. Use a dedicated test AVD. The project runner calls `env_launcher.load_and_setup_env(..., emulator_setup=False)`, so AndroidWorld and the task apps must already be installed and prepared. Live evaluation also needs NumPy, Pillow (via AndroidWorld), ADB, an emulator with console screen recording, and a reachable Ollama-compatible native `/api/chat` endpoint with the selected model installed. Use the Python environment in which `import android_world` succeeds.

The group's intended model is homelab HyperQwen (`qwen3.8-27b`) at `http://192.168.0.122:8000/v1`, using an OpenAI-compatible `/v1/chat/completions` endpoint. Its catalogue and one image/JSON request worked on 7 October 2026, but the project runner does not yet support that transport. Add and test a provider adapter and provider-aware preflight before attempting a HyperQwen AndroidWorld episode; the Ollama command below applies only to the current native transport.

## Verified laptop setup on 7 October 2026

This Linux laptop has an AndroidWorld checkout at `~/.local/share/androidworld/repo`, a Python 3.11 virtual environment at `~/.local/share/androidworld/venv`, Android SDK at `~/Android/Sdk`, and a dedicated API 33 AVD named `AgenticTum_Disposable`. The installed AndroidWorld revision was `2dfc5ca3dc590efe9c72ce768f2b04182f2f75c7`. The required apps for the three selected tasks were prepared. The adapter read a real screen/accessibility tree, each selected task initialized and cleaned up with pre-action score 0, and a short WebM was playable. This is an environment smoke test; no complete agent episode or official task success was measured.

On this laptop, start the dedicated AVD with `androidworld-emulator` (add `-no-window -no-audio -gpu software` for a headless launch). The launcher uses console port 5554 and gRPC 8554. Use `~/.local/share/androidworld/venv/bin/python` for the runner. The evaluator verifies AVD identity, model catalogue, and console recorder support before resetting task apps.

For another machine, install and prepare AndroidWorld following upstream instructions. Check the exact AVD name with `adb -s emulator-5554 emu avd name`, and record the checkout revision with `git -C PATH_TO_ANDROIDWORLD rev-parse HEAD`. Keep ADB console and AndroidWorld gRPC attached to the same test emulator. On Windows, use the equivalent SDK tools and Python paths; do not copy this laptop's home-directory paths.

## Before a live run

1. Run `python3 -B -m unittest discover -s tests -v` from this repository.
2. Run `python3 -B agent/evaluar_androidworld.py --plan` to inspect pending rows. This is offline.
3. Confirm your model's exact name through its `/api/tags` catalogue and perform one real inference call. Set `OLLAMA_HOST` and, if useful, `OLLAMA_THINK=false` in the terminal running the evaluator. Do not mix vision and `--text-only` within a comparison.
4. Pilot **one** episode from initialization through real inference, verifier, trace, recording, and teardown. The current runner cannot select a single row; add and test that option before using `--execute`.
5. Inspect the pilot video with `ffprobe` and playback, including whether it spans the attempt. Freeze code, model, perception mode, prompts, seeds, and budgets before the comparative batch.

After the pilot and episode-selection work, the full runner command is:

```bash
OLLAMA_HOST=http://YOUR_OLLAMA_HOST:11434 \
~/.local/share/androidworld/venv/bin/python agent/evaluar_androidworld.py \
  --execute --emulator-only --allow-task-data-reset \
  --avd-name AgenticTum_Disposable --console-port 5554 \
  --model YOUR_INSTALLED_MODEL --max-steps 50 \
  --androidworld-revision 2dfc5ca3dc590efe9c72ce768f2b04182f2f75c7
```

`--allow-task-data-reset` authorizes initialization and cleanup of apps on the selected disposable AVD. The runner does not permit a physical-device serial. Change names, paths, and revision to match the actual host. The full command launches 18 sequential episodes and may take hours; do not use it for a pilot. Episodes are written under `agent/resultados_androidworld/<id>/`. Review `results.json`, every `trace.jsonl`, and each complete WebM before adding a curated, clearly labelled subset to `evidence/`.
