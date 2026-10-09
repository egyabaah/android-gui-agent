# Submission: a GUI agent for AndroidWorld

TUM Agentic AI block course, group project, presented on 9 October 2026.

**Group:** Felix Apel, Fiorella Medina, Emmanuel Gyabaah, Yihan Xue, Gary Onofre.

**Submitted state:** tag `v1.4.4` of the project repository. The published results were
produced at tags `v1.0.0` (final study), `v1.1.0` (series 2) and `v1.4.0` (series 3; its videos
are in release `v1.4.1`), and have not changed since. An earlier version of this package
(`v1.3.1`) was prepared before series 3 ran; this one replaces it. `v1.4.4` differs from
`v1.4.3` in documentation only: a corrected cost line on slide 16, the requirement table and the
contributor credits. (Tag `v1.4.2` was created in error on the same commit as `v1.4.1` and is not
used.)

**Agent:** one `GuiAgent.step()` per screen; it reads the screen and the task, chooses one action,
and says when it is done. Model: Claude Haiku 5.5 (`claude-haiku-5-5`, effort `high`) through the
Anthropic API. Benchmark: AndroidWorld at commit `2dfc5ca`, scored only by its own task checks.

## The files in this upload

| File | What it holds |
| --- | --- |
| `00_START_HERE.pdf` | this page |
| `slides.pdf` | the presentation |
| `source-code-v1.4.4.zip` | the repository at `v1.4.4`: code (`src/`), tests, docs, frozen inputs (`data/`) and all results (`results/`: reports, run logs, raw traces, failure annotations, one page per episode) |
| `git-repository-v1.4.4.bundle` | the same repository with its full history and the tags `v1.0.0` to `v1.4.4`, to check out the exact code of a published run: `git clone git-repository-v1.4.4.bundle agent` |
| `videos-v1.0.0-final.zip` | screen recordings of the 18 episodes of the v1.0.0 final run |
| `videos-v1.1.0-series2.zip` | screen recordings of the 24 episodes of series 2 (18 repeated cases, 6 on unseen seeds) |
| `videos-v1.4.1-series3.zip` | screen recordings of the 24 episodes of series 3 (the same 24 cases with agent memory and a completion gate) |
| `videos-development.zip` | 10 development episodes (6 Claude Haiku 5.5, 4 Qwen); not counted in any result |
| `screenshots-v1.0.0-final.zip`, `screenshots-v1.1.0-series2.zip`, `screenshots-v1.4.1-series3.zip` | every screenshot the agent was shown, per episode and step |
| `SHA256SUMS.txt` | the SHA-256 of every file above |

**About the videos.** The original recordings (1080×2400 VP9 WebM, about 4.5 GB for the counted
episodes) are too large for Moodle. The zips hold 720p H.264 copies, on which every screen text
stays readable. Each zip has a `MANIFEST.csv` that ties every copy to its episode, its original
file and that file's SHA-256. The originals stay attached to the `v1.0.0`, `v1.1.0` and `v1.4.1`
releases of the repository.

## Where each course requirement is met

| Requirement | Where |
| --- | --- |
| A working implementation | `src/gui_agent/`; how it fits together: `docs/architecture.md` |
| Three tasks, one per difficulty row, three runs each | `ContactsAddContact`, `MarkorCreateNote`, `MarkorCreateNoteAndSms` (`docs/evaluation.md`, Tasks); 6 runs per task in each series |
| A screen recording of every evaluation run | the video zips: all 66 counted episodes |
| Evaluation results | `docs/results.md`, `results/summary.md`, `results/series2/README.md`, `results/series3/README.md` |
| The run log, one row per run | `results/run-log.md`; series 2 and 3: `results/series2/…/run-log.md`, `results/series3/…/run-log.md` (final and confirmation) |
| Trajectory logs | `trace.jsonl` per episode under `results/raw/`, `results/series2/raw/` and `results/series3/raw/`; readable per episode in `results/episodes/`, `results/series2/episodes/` and `results/series3/episodes/`, with each step's video time |
| At least one failure analysed | `docs/failure-analysis.md` |
| One improvement with before and after results | `docs/failure-analysis.md` (series 2: the fix, before and after) and `results/series2/README.md` |
| The presentation | `slides.pdf`; run of show and Q&A: `docs/presentation.md` |
| The full checklist, with what is still open | `docs/evaluation.md`, Requirements checklist |

## Results

| Series | Episodes | Outcome |
| --- | --- | --- |
| v1.0.0 final (seeds 201–203) | 18 | 12 PASS, 6 PARTIAL |
| Series 2: the same 18 cases, after the fix | 18 | 17 PASS, 1 FAIL |
| Series 2 confirmation (seeds 301–303, unseen then) | 6 | 6 PASS |
| Series 3: the same 24 cases with agent memory and a completion gate | 24 | 24 PASS |

The composite task went from 0 of 6 to 6 of 6 in series 2. Two changes were applied together, so
the gain cannot be credited to either one alone. Series 3 changed one outcome against series 2
(`MarkorCreateNote` 201 `evidence_state`, FAIL → PASS), and its completion gate refused no
claim, so it shows no proven gain. No advantage of the `evidence_state` variant is shown: three
cases per cell cannot show a difference either way. Cost: $0.44, $0.46 and $0.50 at list price
(series 3: $0.34 with cache prices).

## Check it yourself

No API key, emulator or network is needed (Python 3.11 or newer):

```bash
unzip source-code-v1.4.4.zip
cd agentic-ai-group-project-v1.4.4
python -m pip install -e .
python -B -m unittest discover -s tests   # 300 tests; 3 are skipped without the Anthropic SDK
gui-agent plan --phase final              # the 18 frozen cases; 0 model or emulator calls
```

`results/README.md` ("Check the numbers yourself") rebuilds every published report from the raw
traces and compares it with the committed one. Rerunning a published series needs its tag (from
the git bundle) and a live host: Linux x86-64 with KVM, the Android emulator and an Anthropic key
(`docs/setup.md`).

## Limits

- `v1.4.4` has the code of series 3 (`v1.4.0`; same source hash), so it runs the series-3
  manifests. A rerun of v1.0.0 or series 2 checks out `v1.0.0` or `v1.1.0`.
- Every failed episode has a recorded failure class. Watching every video in full, our own stricter
  rule, is not finished: the passing episodes, including all of series 3, are not reviewed.
- Neither seed set is unseen by series 3, so series 3 measures reruns of known cases.

## AI assistance

The code and docs were written with AI coding assistants (Claude Code, Codex), directed and
reviewed by the team. Every reported result comes from a recorded AndroidWorld episode scored by
the benchmark's own verifier.
