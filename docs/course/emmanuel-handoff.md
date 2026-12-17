# Handoff to Emmanuel — 15 October 2026

Felix is handing the extension over to you. This page says where the work stands, what is
verified, how your pull requests get attached to this branch without touching `main`, and what
is still open. Work on
[`fix/emmanuel-extension-review`](https://github.com/felixapel/agentic-ai-group-project/tree/fix/emmanuel-extension-review).
**Leave `main` alone**: it is the evaluated `v1.4.7` submission at `7e495289`.

## Where the branch stands

- Your 17 original commits from PRs #62–#66 are in this branch unchanged, with your authorship
  (`git log --format='%h %an %s' 7e495289..975563498`). The README's Team section credits each PR.
- On top of them are Felix's separately attributed follow-ups: three defect fixes with
  regressions (`8ab5461`, `6ad9204`, `b8b89c1`), CI image pins, the offline Series 4 comparison
  (`scripts/compare_series.py`) and package guards (`scripts/submission/`), and documentation.
- `8049059` passed Gitea CI run 6461: Ruff, 407 tests with zero skips on Linux 3.11 and 3.13,
  Docker 407 with four documented image-library skips. Runtime source SHA-256:
  `0e67be27d12ad9afde5986aa988689d74db9699f35f596abd37ca19110d8a99e`.
- Three later commits change only tests, docs and a script comment; the runtime hash is
  unchanged. They make the two symlink tests skip on Windows hosts that cannot create symlinks,
  bring the docs up to date and add this page. A Windows 11 review ran the suite: 407 tests,
  OK, four skips. No Linux CI has run for these commits yet.
- Ten development episodes on seed 101 (D01–D10): seven scored 1.0. D07 (Expense,
  `evidence_state`) ran out of UI actions. D09 and D10 (OsmAnd, both variants) ran out of error
  slots. [What worked and what failed, feature by feature](../emmanuel-extension-results.md);
  full records in the [validation note](emmanuel-submission-validation.md). Human video
  playback is still pending.

## Attaching your PRs to this branch (without touching `main`)

Your PRs are open and stacked: #62 targets `main`, #63 targets `feat/exploration-tasks`, #64
`fix/live-screen-actions`, #65 `feat/long-task-rules` and #66 `feat/app-skills`. **Do not merge
#62 as it is: that would change `main`.**

On 15 October 2026 Felix chose this branch as the place for your PRs. That replaces the earlier
plan to merge them into a new `test/emmanuel-submission` branch, which older text in
[series4-protocol.md](../series4-protocol.md) still describes. All of their commits are already in
`fix/emmanuel-extension-review`. To attach them here:

1. On each PR page (#62 to #66), click **Edit** next to the title and change the base branch to
   `fix/emmanuel-extension-review`.
2. GitHub may then show no remaining changes; how it reacts is untested (see below). If it marks
   the PR as merged, you are done. If it offers a merge, use **Create a merge commit**, never
   squash or rebase: both replace your original commits (squash collapses them into one),
   losing the exact commits and history. If it says there is nothing to merge, close the PR
   with a comment that its commits are in this branch (e.g. `29fc7a6…7c961ce` for #62).
3. Check that `main` still points to `7e495289` afterwards.

These steps were not tried before this handoff: a reviewer without GitHub access could not
check how GitHub reacts to the base change. The repository's merge settings may only allow
squash merges. Do not change the settings or `main`; closing with a comment keeps your commits
and credit in this branch either way.

## Run the checks

```bash
git clone --branch fix/emmanuel-extension-review --single-branch https://github.com/felixapel/agentic-ai-group-project.git agent
cd agent
uv sync --frozen --all-extras --python 3.11
uv pip install -r requirements/test-images.txt
uv run --no-sync python -B -m unittest discover -s tests   # 407 tests
uv run --no-sync ruff check . && uv run --no-sync ruff format --check .
```

Without uv, use the venv/pip commands in the [README](../../README.md#a-run-the-tests-any-os).

## Known limits from the last review

- **OsmAnd error budget.** Each stale-screen refusal on the live map used one of three error
  slots; D09 ended on three of them. Addressed on `fix/refusals-and-evidence-rules`: answers and
  actions refused before reaching the device now have their own budget of 10 (`refusal_budget`),
  following the next steps in [osmand-exploration.md](../osmand-exploration.md); checked in
  [refusals-and-evidence-checks.md](../refusals-and-evidence-checks.md).
- **Truncated error bodies.** `_drop_cut_key` in `src/gui_agent/providers/http.py` can keep a
  few leading key characters in one contrived case: a capped HTTP error body where escaped
  combining marks are interleaved with the key. It never reaches the device; this is low priority.
- **OsmAnd evidence.** Your [OsmAnd account](../osmand-exploration.md) is still author-reported:
  its raw logs and videos are not in the repository. Adding them would let others verify it.

## What is still open

The formal Series 4 study has not started. The design is in the
[protocol](../series4-protocol.md): 24 matched historical cases plus 12 new-task cases. Still missing:

- the three canonical manifests;
- exact-head CI for the final commit;
- the runtime freeze tag;
- the 36 episodes;
- the generated comparison and evidence release;
- a fresh RC2 package;
- human video playback;
- the group's submission decision.

Live episodes cost money. Each needs its own approval and the disposable emulator, as
[AGENTS.md](../../AGENTS.md) says. Until those gates close, the group's submission remains `v1.4.7`.
