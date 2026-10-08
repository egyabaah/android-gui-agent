# Contributing

## Workflow

1. Branch from `main`: `feat/…`, `fix/…`, `docs/…` or `results/…`.
2. Commit with [Conventional Commits](https://www.conventionalcommits.org/):
   `type(scope): subject`.
   - Types: `feat`, `fix`, `docs`, `test`, `refactor`, `chore`, `ci`, `perf`.
   - Scopes: `agent`, `policy`, `providers`, `runner`, `cli`, `report`, `doctor`, `results`, `docs`.
3. Open a pull request. CI must be green: ruff, the tests on Linux, macOS and Windows, and the
   Docker build.
4. Squash-merge. The branch is deleted on merge.

Before you push:

```bash
python -B -m unittest discover -s tests
uvx ruff@0.16.10 check . && uvx ruff@0.16.10 format --check .   # or: pip install -e ".[dev]"
```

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

1. Get the videos from the release (v1.0.0, or v1.1.0 for series 2), or from Felix before it
   exists.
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
