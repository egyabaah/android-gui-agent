# Setup

| What you want | Where it runs | What you need |
| --- | --- | --- |
| Tests, plans, reports, `doctor` | Windows, macOS, Linux | Python 3.11+ (or Docker) |
| A model probe (`doctor --probe`) | anywhere | the provider's key in `.env` |
| Live episodes (`gui-agent run`) | Linux x86-64 host with KVM | the steps under [Live host](#live-host-linux) |

Live runs need the runner, AndroidWorld, adb, the emulator and its recording directory on one
host. The reference host is a Linux laptop: Ryzen 7 8845HS, 27 GiB RAM, emulator 37.2.12,
Pixel 6 AVD on API 33.

## Offline (any OS)

For teammate review, clone the named GitHub branch with an account that has repository access:

```bash
git clone --branch fix/emmanuel-extension-review --single-branch https://github.com/felixapel/agentic-ai-group-project.git agent
cd agent
python -m venv .venv
source .venv/bin/activate          # PowerShell: .venv\Scripts\Activate.ps1
python -m pip install -e ".[anthropic]" -r requirements/test-images.txt
python -B -m unittest discover -s tests
gui-agent --help
```

For the exact packaged snapshot instead, clone `06_git-repository-v1.5.0-rc.1.bundle` from
the extracted ZIP. It lands on `45ceb672`; the GitHub branch includes later tools and documentation.
The local tag and ZIP have not been published as a GitHub release. The existing live host's
environment needs no reinstall for reviewing this branch.

- `.[anthropic]` adds the official Anthropic SDK. The rest of the package uses only the
  standard library.
- `requirements/test-images.txt` pins test-only NumPy/Pillow so coordinate-pixel and normalized
  credential adapter regressions execute. Both Linux 3.11/3.13 candidate suites ran without
  skips. On Windows, two POSIX-only process-group tests skip, and two symlink tests skip unless
  Developer Mode or admin rights allow creating symlinks. Docker intentionally omits image
  libraries and skips four image-dependent tests;
  that Docker check alone is insufficient. See [candidate validation](emmanuel-submission-validation.md).
- `pip install -e ".[dev]"` adds ruff, at the version CI uses.
- With uv: `uv sync --frozen --all-extras`, then
  `uv pip install -r requirements/test-images.txt` and
  `uv run --no-sync gui-agent ...`. The normal offline suite requires zero skips with these
  test dependencies; a later exact sync may remove them, so reinstall them after syncing.
  `uv.lock` pins the project dependencies,
  and uv downloads Python 3.11 itself if your system has an older one.
- Python 3.11 or newer. If `python` is missing or older, try `python3` (macOS, Linux) or
  `py -3.13` (Windows), or use uv.
- If PowerShell refuses to run `Activate.ps1`, run
  `Set-ExecutionPolicy -Scope CurrentUser RemoteSigned` once, or skip activation and call
  `.venv\Scripts\python -m gui_agent ...`.
- Historical CI ran tests on Linux, macOS and Windows with Python 3.11 and 3.13 for every
  release up to `v1.4.4`; it now runs them on Linux (see [CONTRIBUTING](../CONTRIBUTING.md)).
  [Gitea run 6452](http://192.168.0.122:3010/felix/agentic-ai-group-project/actions/runs/6452)
  validates `45ceb672` on Linux 3.11/3.13 with 363 tests/zero skips, and
  [run 6461](http://192.168.0.122:3010/felix/agentic-ai-group-project/actions/runs/6461)
  validates `8049059` with 407 tests/zero skips; both require homelab access. A later HEAD
  needs its own exact-commit CI. See the validation note for
  local/CI/live SDK versions and evidence availability.
  Earlier 3.12/3.14 checks do not establish support for the changed candidate. To check the published numbers offline, see
  [results/README.md](../results/README.md#check-the-numbers-yourself).

## API keys

```bash
cp .env.example .env    # PowerShell: Copy-Item .env.example .env
```

Fill in only the providers you use. The project model, Claude Haiku 5.5, needs
`ANTHROPIC_API_KEY`. Three ways to give `gui-agent` a key; use one:

| Where | How |
| --- | --- |
| `.env` in the repository folder | `ANTHROPIC_API_KEY=...` (the usual way) |
| Your shell | `export ANTHROPIC_API_KEY=...` (PowerShell: `$env:ANTHROPIC_API_KEY="..."`); wins over `.env` |
| Docker | `docker compose run --rm probe` reads `.env`; `docker compose run --rm -e ANTHROPIC_API_KEY probe` takes it from your shell |

Check a key with one real request (about $0.0002):

```bash
gui-agent doctor --probe                                  # the project model
gui-agent doctor --probe --provider openai                # any other provider
docker compose run --rm probe                             # the same, in Docker
docker compose run --rm probe doctor --probe --provider openai
```

The probe ends with `[ok] probe … returned claude-haiku-5-5 (exact)`. In Docker the "Live runs"
section shows `[FAIL]` for AndroidWorld, adb and KVM. That is expected: the image has no
emulator, and those checks only count with `--live`. To reach a model server on your own
machine from Docker (Ollama, LM Studio), use `--base-url http://host.docker.internal:<port>/...`.

`.env` is gitignored. `gui-agent` loads it from the current
directory at start-up, and real environment variables win over it. Key values are never printed
and never written to run outputs: runs record the variable name only. `doctor` shows whether
the configured key is set and `doctor --probe` checks that it works. Which flag selects which
endpoint is in [providers.md](providers.md).

## Docker (any OS)

```bash
docker compose build
docker compose run --rm check   # unit tests inside the image
docker compose run --rm plan    # one planned row, no emulator or model call
```

The image is a digest-pinned `python:3.11.14-slim-bookworm` running as a non-root user. It
contains `src/`, `tests/`, `pyproject.toml`, `README.md`, `.env.example` (key names only),
`scripts/episode_pages.py` (its tests run in the image) and the Anthropic SDK, hash-pinned from `uv.lock` in
[`requirements/docker.txt`](../requirements/docker.txt). `.dockerignore` admits only those
files, so `.env` never enters the image. `check` and `plan` run without network access, mounts
or credentials. `probe` has network access and reads `.env` at run time
([API keys](#api-keys)). The image has no Android emulator, so it cannot run live episodes.

```bash
docker compose run --rm probe   # one real request with your key
```

## Live host (Linux)

Requirements:

- x86-64 Linux with KVM (`/dev/kvm` writable by your user)
- about 16 GB RAM
- about 15 GB of free disk
- git and [uv](https://docs.astral.sh/uv/)

### 0. Prerequisites (once)

Packages: git, unzip, Java 17 or newer (for the SDK manager) and uv.

```bash
sudo apt install git unzip openjdk-17-jre-headless      # Debian, Ubuntu
sudo dnf install git unzip java-17-openjdk-headless     # Fedora
sudo pacman -S git unzip jre17-openjdk uv               # Arch, CachyOS
curl -LsSf https://astral.sh/uv/install.sh | sh         # uv, if your distro has no package
```

KVM access, then log out and in again:

```bash
sudo usermod -aG kvm "$USER"
```

The Android command-line tools: download "Command line tools only" for Linux from
[developer.android.com/studio](https://developer.android.com/studio#command-line-tools-only),
then:

```bash
mkdir -p ~/Android/Sdk/cmdline-tools
unzip commandlinetools-linux-*_latest.zip -d ~/Android/Sdk/cmdline-tools
mv ~/Android/Sdk/cmdline-tools/cmdline-tools ~/Android/Sdk/cmdline-tools/latest
```

The API key, in the repository folder:

```bash
cp .env.example .env    # then set ANTHROPIC_API_KEY in .env
```

### 1. Install

```bash
scripts/setup_androidworld.sh
```

The script is idempotent. Every path it uses can be overridden with `AW_HOME`, `ANDROID_HOME`
or `AVD_NAME`. It installs or checks:

- the SDK pieces: `platform-tools`, `emulator`, `platforms;android-33` and
  `system-images;android-33;google_apis;x86_64`;
- AndroidWorld at the pinned commit `2dfc5ca3dc590efe9c72ce768f2b04182f2f75c7`, in
  `~/.local/share/androidworld/repo`;
- a Python 3.11 venv in `~/.local/share/androidworld/venv` with the exact package set in
  [`requirements/live-linux.txt`](../requirements/live-linux.txt), then AndroidWorld and this
  package as editable installs. The runner checks the installed AndroidWorld commit before
  every run;
- the disposable AVD `AgenticTum_Disposable` (Pixel 6, API 33).

On the reference host this takes about 12 GB: 8.2 GB for the system image, 2 GB for the AVD,
0.9 GB for the emulator and 0.7 GB for the Python environment.

### 2. Start the emulator

Keep it running in its own terminal:

```bash
~/Android/Sdk/emulator/emulator -avd AgenticTum_Disposable -port 5554 -no-snapshot \
  -grpc 8554 -no-window -no-audio
```

It boots in about 12 s on the reference host. To check that it is ready (prints `1`):

```bash
~/Android/Sdk/platform-tools/adb -s emulator-5554 shell getprop sys.boot_completed
```

- **Watch the phone screen.** Drop `-no-window` and a phone window opens. For a headless
  emulator, mirror it instead: `scrcpy -s emulator-5554`.
- **Run it in the background.** `tmux new-session -d -s aw-emulator '<the command above>'`.
- **Stop it** cleanly before a reboot:
  `~/Android/Sdk/platform-tools/adb -s emulator-5554 emu kill`.

### 3. Set up the task apps (once)

```bash
~/.local/share/androidworld/venv/bin/python scripts/setup_task_apps.py
```

This runs AndroidWorld's own app setup for Contacts, Markor and Simple SMS Messenger only:
install, onboarding, default SMS app, and a per-app snapshot that every task restores. It also
denies the Contacts notification prompt for good. AndroidWorld's setup taps "Don't allow" with
an ASCII apostrophe, but API 33 shows "Don’t allow", so the prompt would otherwise reappear.

The opt-in exploration tasks (`ExpenseAddMultipleFromMarkor`, `OsmAndTrack`; never in a published
series) need two more apps. Add `--exploration-apps` to also set up Pro Expense and OsmAnd with its
offline Liechtenstein map; AndroidWorld downloads the OsmAnd APK, about 350 MB, from its storage
bucket. The script then checks that the map is on the device (`SETUP_OK OsmAnd offline map on the
device`), and `gui-agent run` checks it again before a batch with `OsmAndTrack` changes any task
data: an emulator crash once left OsmAnd without its map although setup had succeeded.

This is setup for all five allowed apps, while the CLI still selects the original three tasks
by default. App installation, onboarding, map download and data resets require authorization
under [AGENTS.md](../AGENTS.md); do not run setup as an offline check. The extension's local
registry/serialization checks did not start the AVD or verify its installed apps/map.

### 4. Check, probe, first run

```bash
cd agentic-ai-group-project
export PATH="$HOME/.local/share/androidworld/venv/bin:$PATH"
gui-agent doctor --live --probe
gui-agent run --phase development --tasks ContactsAddContact --trials 1 --variants baseline \
  --reasoning-effort high --emulator-only --allow-task-data-reset
gui-agent report runs/<collection-id> --output-dir runs/<collection-id>/report
```

- Without `--provider` and `--model`, every command uses the project model: Claude Haiku 5.5
  (`anthropic`, `claude-haiku-5-5`), which needs `ANTHROPIC_API_KEY` in `.env`. The effort has
  no default: pass `--reasoning-effort high` as the study did, or the API uses Haiku 5.5's own
  default, `medium`.
- `doctor` prints a fix for every failed check.
- `--emulator-only --allow-task-data-reset` acknowledges that AndroidWorld resets the task apps'
  data, on the named disposable AVD only.
- Watch the first run's video before you start anything longer.
- A good run ends like this; the folder is your `<collection-id>`:

  ```text
  Recorded attempts: /home/you/agentic-ai-group-project/runs/163e1d7b1f844e1abde6d525da26ab6a
  Official verifiers completed: True
  Recording files collected: True
  ```

  The report's `summary.md` then shows `verifier PASS` 1 of 1. A `ContactsAddContact` episode
  takes about a minute and costs about $0.01.
- The final protocol (freeze, then 18 runs, then review) is in [evaluation.md](evaluation.md).

### Run outputs

Each `gui-agent run` creates `runs/<collection-id>/` (gitignored):

| File | Content |
| --- | --- |
| `inputs.json` | the materialized task inputs this collection used |
| `results.json`, `results.csv` | one row per planned case, updated after every attempt |
| `attempts.jsonl` | append-only started/finished events, the order of record |
| `attempts/<id>/trace.jsonl` | per step: observation, model request metadata and raw output, action, outcome |
| `attempts/<id>/recording.webm` | full emulator screen recording of the episode |
| `attempts/<id>/screen_NNN.png` | the screenshot the model saw at each step |
| `attempts/<id>/result.json`, `worker.log` | final row of the attempt and its worker log |

To read an episode the way the model saw it, dump its trajectory:

```bash
python scripts/trajectory.py runs/<collection-id>    # writes runs/trajectories/<collection-id>/
```

One `<attempt_id>.json` per attempt holds the outcome, the system prompt and the action schema, and
per step the request as role-tagged messages (system, user, assistant; the screenshot as a file
name), the model's reply, the action, the evidence register, the progress note and the result.
`<attempt_id>.md` shows each step for reading: the screen as text, the context the model got
(without the element list), its reply, the action, the evidence register and the result. The
default output is under `runs/`, so dumping a published collection never writes into `results/`. The requests are rebuilt from `trace.jsonl` with
the code that made the run; a run of other code, such as a published series, keeps its steps but no
requests. The model's own reasoning is not included: Claude Haiku 5.5 returns its thinking empty by
default, so it was never stored.

Videos and screenshots never go into git. They are published with a release instead.

## Troubleshooting

- **`gui-agent: command not found`.** Activate the environment you installed into
  (`source .venv/bin/activate`), or, on the live host, run
  `export PATH="$HOME/.local/share/androidworld/venv/bin:$PATH"`. Without activation,
  `python -m gui_agent` works too.
- **`/dev/kvm is not usable`.** Enable virtualization (SVM or VT-x) in the firmware, run
  `sudo usermod -aG kvm "$USER"`, then log out and in again.
- **Docker: `Cannot connect to the Docker daemon`.** Start Docker Desktop or the Docker service.
- **Docker: `overlay … invalid argument` or `not supported as upperdir`.** Docker's data
  directory sits on a filesystem that overlayfs cannot stack on, for example a live system or a
  read-only snapshot booted with a RAM overlay. Boot the normal system, or use the Python route
  in the meantime. CI runs the Docker check on every pull request.
- **Something fails in `doctor`.** Follow its `fix:` line. `doctor --live` checks:
  - the AndroidWorld commit and task registry;
  - adb;
  - the AVD name;
  - the three task apps;
  - console recording;
  - KVM.
- **"Accessibility Forwarder keeps stopping".** This only happens while no AndroidWorld
  environment is connected. Each run resets to the home screen before the task starts, so check
  the first frame of the video.
- **The batch stopped with a quarantined lock.** A worker hung, teardown was not confirmed, or
  a step that can change the device failed (from connecting to AndroidWorld on, since connecting
  already freezes the date), and the runner stops on purpose. Do not just delete the lock and rerun. First check that no
  worker is still running. Then look at the last attempt's video and trace (a Save or Send may
  have gone through), and restore the AVD with official setup if in doubt. Only then remove the
  lock file named in `results.json`. Every started attempt stays in the record.
- **The Contacts notification prompt is back.** Rerun `scripts/setup_task_apps.py`.
- **macOS or Windows.** Offline work and Docker are fully supported. The documented live
  environment is the Linux host (x86-64 API 33 image with KVM); use it for any run you compare
  with the published series. On Apple Silicon a native emulator with the arm64 API 33 image
  (`system-images;android-33;google_apis;arm64-v8a`, emulator 37.2.12 or newer) works for
  development runs; label them a separate environment.
- **`rm: …/Documents/Markor/*: No such file or directory` before a Markor task starts (macOS).**
  gRPC's macOS engine prints fork notes to stderr, AndroidEnv merges stderr into each adb
  command's output, and AndroidWorld then takes an empty Markor folder for a full one. The runner
  starts its worker with `GRPC_VERBOSITY=ERROR` to prevent this; do not set it to `INFO` or
  `DEBUG` for a live run on macOS. Docker cannot replace the native emulator here: an Android
  emulator does not run inside Docker on Apple Silicon.
