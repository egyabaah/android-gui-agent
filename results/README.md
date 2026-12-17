# Results: the evidence

Everything the final study (v1.0.0) produced, and how to check any number yourself. Series 2,
run after the fixes, and series 3, run with the merged agent memory and completion gate, have
their own folders: [series2/](series2/README.md), [series3/](series3/README.md). The interpretation
is in [docs/results.md](../docs/results.md) and [docs/failure-analysis.md](../docs/failure-analysis.md).

These results were produced by the code at tag `v1.0.0`. The report check below works with the
current code too. Rerunning the episodes needs `git checkout v1.0.0`: later code changes the
source hash, and the runner refuses the frozen manifest.

## Start here

| File | What it is |
| --- | --- |
| [summary.md](summary.md) | Task × variant table: verifier PASS out of 3, partial, fail, unverified, steps, time, tokens |
| [run-log.md](run-log.md) | One course run-log row per counted episode (course brief D1 format) |
| [episodes/](episodes/README.md) | **One page per episode:** goal, outcome, video, every screen the model saw, every step |
| [usage.md](usage.md) | Model requests, tokens, cost and request latency |
| [annotations.csv](annotations.csv) | Human review: failure class, first divergence step, video time, reviewer, note (filled for the six PARTIAL episodes, PR #40; empty for passing episodes) |
| [index.csv](index.csv), [index.json](index.json) | All counted rows, machine-readable |
| [raw/](raw/) | The original run files, unchanged: per collection `inputs.json`, `attempts.jsonl`, `results.json`, `results.csv`; per attempt `result.json` and `trace.jsonl` |
| [series2/](series2/README.md) | **Series 2:** the 18 final cases again after the v1.0.0 fixes, plus the composite task on held-out seeds 301–303. Same layout as this folder; videos in the [v1.1.0 release](https://github.com/egyabaah/android-gui-agent/releases/tag/v1.1.0) |
| [series3/](series3/README.md) | **Series 3:** the same 24 cases with the code of `v1.4.0` (transcript, progress list, completion gate), protocol committed before the run. Same layout, plus [usage-cache.md](series3/usage-cache.md); videos in the [v1.4.1 release](https://github.com/egyabaah/android-gui-agent/releases/tag/v1.4.1) |
| [development/](development/) | The same report for the Claude Haiku 5.5 development round (seed 101) |
| [development-qwen/](development-qwen/) | The four Qwen3.8-27B development runs of the before/after improvement |

Videos and full-size screenshots are too large for git. They are assets of the
[v1.0.0 release](https://github.com/egyabaah/android-gui-agent/releases/tag/v1.0.0):

- `<phase>-<task>-<seed>-<variant>.webm`: the full screen recording of one episode;
- `<phase>-<task>-<seed>-<variant>-screens.zip`: every screenshot the model saw, full size;
- `SHA256SUMS`: check your downloads with `sha256sum -c --ignore-missing SHA256SUMS` (macOS:
  `shasum -a 256 -c SHA256SUMS`, which also lists the files you did not download).

The repository is private. Ask Felix for access if a link does not open.

## Check one episode in five minutes

1. Open its page from [episodes/](episodes/README.md). The header gives the verifier score,
   whether the agent claimed it was done, why it stopped, steps, time and cost.
2. Look at the screenshot sheet: every screen the model saw, numbered by step. The last tile is
   the screen after the episode ended.
3. Play the video. The step table gives each step's video time, so you can jump to any action.
4. For the details of one step, open the attempt's `trace.jsonl` (linked from the page). Each
   line is one step:

   | Field | Content |
   | --- | --- |
   | `observation.elements` | the accessibility elements the model saw, with their `index` |
   | `screenshot` | the screenshot file of that step (in the release zip) |
   | `model.raw_output` | the model's JSON action, unedited |
   | `model.actual_model`, `model.identity_match` | the model ID the API returned, and whether it matched |
   | `model.usage` | input, output and thinking tokens of that request |
   | `model.wall_seconds` | how long the request took |
   | `action`, `status`, `result` | the validated action, and whether it was executed or rejected (with the reason) |

5. The score comes from AndroidWorld's official task verifier, run after the episode ended. It
   is `verifier_score` in the attempt's `result.json`. The agent never sees it. A PASS does not
   need literal text equality: the verifier compares note and SMS texts approximately (see the
   [vocabulary](../docs/evaluation.md#vocabulary)).

## How runs are counted

The first started attempt of each frozen case and variant counts. Nothing was re-run or
replaced: `raw/<collection>/attempts.jsonl` lists every start and finish in order. Outcomes stay
apart: `PASS` (1.0), `PARTIAL` (0.5, the composite task's note or SMS half), `FAIL` (0),
`UNVERIFIED` (no score) and `NOT_RUN`. The protocol is in
[docs/evaluation.md](../docs/evaluation.md#protocol).

## Check the numbers yourself

Anyone can rebuild the reports from the raw run files in this folder, on any OS, without an
emulator, a key or a network. After the [offline quickstart](../README.md#a-run-the-tests-any-os):

```bash
mkdir -p runs/check && cp results/annotations.csv runs/check/   # the recorded failure classes
gui-agent report results/raw/d1e76b71df9d42839743a68054acd00a --output-dir runs/check
git diff --no-index results/summary.md runs/check/summary.md   # no output: identical
git diff --no-index results/run-log.md runs/check/run-log.md
```

`summary.md`, `run-log.md` and `index.json` come out byte for byte the same. The report reads
the human failure classes from `annotations.csv` in its output folder, so that copy comes first;
without it, `summary.md` still matches but `run-log.md` and `index.json` lack the recorded
classes. `index.csv` differs only in its line endings: the report writes CRLF, and git checks the
file out with LF. The same check works for series 2 (`results/series2/raw/<collection>` against
[series2/final/](series2/final/summary.md) or
[series2/confirmation/](series2/confirmation/summary.md)) and for the development round (its
three collections together against [development/](development/)), each with that folder's
`annotations.csv` copied first.

## Regenerate these files

Everything, including the episode pages and the release files, needs the run directories on
the host that ran them (`runs/` is not in git):

```bash
gui-agent report runs/final/d1e76b71df9d42839743a68054acd00a --output-dir results
gui-agent report runs/dev-haiku/81c388b1f52e4f9fb063af3557d3e8b8 \
  runs/dev-haiku/c9f2cad6f0544c5c9fe9a834d3753428 runs/dev-haiku/f903cf60b3964696a7f378e10ade33e9 \
  --output-dir results/development
python scripts/episode_pages.py \
  --report results/index.json results/development/index.json results/development-qwen/index.json \
  --runs runs/final runs/dev-haiku runs/dev-pilots --out results --intro results/episodes-intro.md \
  --release-url https://github.com/egyabaah/android-gui-agent/releases/download/v1.0.0 \
  --price claude-haiku-5-5 0.10 0.50 --stage-release dist/
```

`--stage-release` copies the videos and zipped screenshots under their release names and
writes `SHA256SUMS`; those files are what the release holds.

`gui-agent report` is the only source of outcome numbers in the docs and slides.
`scripts/episode_pages.py` only reformats its rows and the traces into pages.

### Release links: the one edit not made by these tools

The videos and screenshot archives were first release assets of the course repository, which is
private. This repository hosts the same files under the same tags (`v1.0.0`, `v1.1.0`, `v1.4.1`; the
releases `v1.2.0` and `v1.4.0` hold release notes only), and the release links in these pages and the docs were pointed at it with
[scripts/rehost_release_links.py](../scripts/rehost_release_links.py). The script changes only the
owner and name in `https://github.com/<owner>/<name>/releases/...` and refuses any file in which
anything else would change; regenerating the pages needs the run directories, which are not here.
