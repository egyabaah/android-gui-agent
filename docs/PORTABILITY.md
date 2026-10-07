# Portable offline workspace

The same repository can run its **offline tests and plan** on Windows, macOS and Linux with a local Docker/Compose installation. Each member uses their own checkout; no member needs SSH access to Felix's laptop for these commands. This container does not include AndroidWorld, an emulator, an Android SDK, an API key or a model.

From the repository root:

```sh
docker compose build
docker compose run --rm check
docker compose run --rm plan
```

`check` runs the standard-library test suite. `plan` prints the count of pending Contacts baseline rows and zero model/emulator calls. Its JSON file is written inside the disposable container at `/tmp/contact-plan.json`; it is not a benchmark result and is removed with the container. To retain a plan file, use the documented host Python command in `README.md` with an explicit output path. Neither Compose service mounts the checkout, starts a network service, passes environment credentials, or has Docker socket/privileged access. The image contains an allowlisted copy of `agent/*.py`, `tests/*.py`, `project_io.py` and `pyproject.toml`; rebuild after source edits. Temporary test outputs stay in the disposable container filesystem.

| Member host | Offline container | Native AndroidWorld execution |
| --- | --- | --- |
| Windows x64/ARM64 with Docker Desktop | Intended for the commands above; build still needs local verification. | Separate Linux/Android setup; not established by this image. |
| macOS Intel/Apple Silicon with Docker Desktop | Intended for the commands above; build still needs local verification. | Separate Android setup; not established by this image. |
| Linux x86-64/ARM64 with Docker Engine and Compose | Intended for the commands above; build still needs local verification. | A dedicated Linux host with KVM is the intended full-benchmark target; installation and real episode remain unverified. |

The base is the [official multi-platform `python:3.11.14-slim-bookworm` tag](https://hub.docker.com/layers/library/python/3.11.14-slim-bookworm/). The Python patch version is explicit, but the tag alone does not freeze every base layer. After one team member builds and checks the chosen architecture, record the resolved image digest and test it across the team before claiming exact image reproduction. No dependency lock or Linux/AndroidWorld result is implied by these files.

This setup intentionally leaves full Android execution in the host runbook at `docs/SETUP.md`. AndroidWorld, an emulator, installed apps, recordings, and a live provider still need separate verification on the chosen dedicated host. The container's green offline result cannot establish task scores, valid API image/schema behavior, or playable recordings.
