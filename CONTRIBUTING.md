# Contributing

## Where the code lives and how changes land

- This repository (`egyabaah/android-gui-agent`) is the public continuation of the course
  project. Its history up to October 2026 comes from the team's private course repository;
  pull request numbers in older commit messages and docs refer to that repository.
- Changes land on `main` by pull request, once CI is green. GitHub Actions
  (`.github/workflows/ci.yml`) runs ruff, the offline tests on Linux, macOS and Windows with
  Python 3.11 and 3.13, the `plan` and `doctor` smoke checks, and a check and build of the offline
  Docker image. `.gitea/workflows/ci.yml` is the Linux subset of the same checks for the
  self-hosted Gitea runner the team used during the course.
- A teammate's pull request is merged as their own pull request, so that GitHub keeps them as
  the commit author; a squash of their work under another author lists them only as co-author.
- The published results belong to tags: `v1.0.0` (final study), `v1.1.0` (series 2) and
  `v1.4.0` (series 3: the code and its manifests, tagged before the first counted attempt; the
  results were added after it). `v1.2.0` to `v1.3.1` change code and docs only and hold no
  results. Any change under `src/gui_agent` changes the source hash, so rerunning a published
  series means checking out its tag; a later `main` refuses those manifests. The package version in `pyproject.toml`
  (0.2.0) is not the release name; releases are named by tag.

## Workflow

1. Branch from `main`: `feat/…`, `fix/…`, `docs/…`, `test/…` or `chore/…`.
2. Commit with [Conventional Commits](https://www.conventionalcommits.org/):
   `type(scope): subject`.
   - Types: `feat`, `fix`, `docs`, `test`, `refactor`, `chore`, `ci`, `perf`.
   - The scope is optional and names the touched module or area, e.g. `agent`, `policy`,
     `providers`, `runner`, `supervisor`, `device`, `report`, `doctor`, `cli`, `pages`,
     `docker`, `ci`, `results`.
3. Open a pull request; fill in the template.
4. When CI is green, squash-merge.

Before you push:

```bash
python -B -m unittest discover -s tests
uvx ruff@0.16.10 check . && uvx ruff@0.16.10 format --check .   # or: pip install -e ".[dev]"
```

The three tests in `tests/test_anthropic_wire.py` check the request the real Anthropic SDK
sends. They are skipped unless the `anthropic` extra is installed (`pip install -e
".[anthropic]"`); CI installs it.

## Rules

- **No secrets or bulky outputs in git.** That means `.env`, keys, `runs/`, videos and APKs.
  `.gitignore` covers them, but check `git status` before you commit.
- **One writer per emulator.** Only one `gui-agent run` may use an AVD at a time, and a lock
  enforces this. Never delete a quarantined lock without the review described in
  [docs/setup.md](docs/setup.md#troubleshooting).
- **Numbers come only from tools.** Outcomes from `gui-agent report`, cost and latency from
  `scripts/episode_pages.py`. Never edit result numbers by hand.
- **The freeze is final.** After it, any change to code, prompts, model or budgets starts a
  new, separately labelled series.
- **Tests stay offline.** They use the standard library's `unittest`, with no network, no
  emulator and no keys. Write the failing test first.

## Reviewing a run video

1. Get the videos from the release: v1.0.0, v1.1.0 for series 2, v1.4.1 for series 3.
2. Open `results/annotations.csv` (series 2: `results/series2/final/annotations.csv` and
   `results/series2/confirmation/annotations.csv`). There is one row per counted attempt, and
   `gui-agent report` writes the template.
3. For each attempt, watch the whole video next to its `trace.jsonl`. For a run that did not
   PASS, fill in:
   - `failure_class`: one of `grounding`, `too_early`, `lost_value`, `wrong_app`,
     `false_done`;
   - `first_divergence_step`: the step number;
   - `video_timestamp`: as `mm:ss`;
   - `reviewer` and a short `note`.

   For a PASS, add a `note` if anything looked off.
4. Open a pull request with the CSV. `gui-agent report` validates it and regenerates
   `results/`.
