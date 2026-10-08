# Submission: a GUI agent for AndroidWorld

TUM Agentic AI block course, group project, presented on 9 October 2026.

**Group:** Felix Apel, Fiorella Medina, Emmanuel Gyabaah, Yihan Xue, Gary Onofre.

**Submitted state:** tag `v1.3.1` of the project repository. The published results were
produced at tags `v1.0.0` and `v1.1.0` and have not changed since.

> **Later than this upload.** Series 3 (the merged agent memory and completion gate, tag
> `v1.4.0`, results in `results/series3/`) ran on the night of 8–9 October 2026, after this
> package was prepared. It is not in the `v1.3.1` files listed below; only a newer upload
> would contain it.

**Agent:** one `GuiAgent.step()` per screen; it reads the screen and the task, chooses one action,
and says when it is done. Model: Claude Haiku 5.5 (`claude-haiku-5-5`, effort `high`) through the
Anthropic API. Benchmark: AndroidWorld at commit `2dfc5ca`, scored only by its own task checks.

## The files in this upload

| File | What it holds |
| --- | --- |
| `00_START_HERE.pdf` | this page |
| `slides.pdf` | the presentation |
| `source-code-v1.3.1.zip` | the repository at `v1.3.1`: code (`src/`), tests, docs, frozen inputs (`data/`) and all results (`results/`: reports, run logs, raw traces, failure annotations, one page per episode) |
| `git-repository-v1.3.1.bundle` | the same repository with its full history and the tags `v1.0.0` to `v1.3.1`, to check out the exact code of a published run: `git clone git-repository-v1.3.1.bundle agent` |
| `videos-v1.0.0-final.zip` | screen recordings of the 18 episodes of the v1.0.0 final run |
| `videos-v1.1.0-series2.zip` | screen recordings of the 24 episodes of series 2 (18 repeated cases, 6 on unseen seeds) |
| `videos-development.zip` | 10 development episodes (6 Claude Haiku 5.5, 4 Qwen); not counted in any result |
| `screenshots-v1.0.0-final.zip`, `screenshots-v1.1.0-series2.zip` | every screenshot the agent was shown, per episode and step |
| `SHA256SUMS.txt` | the SHA-256 of every file above |

**About the videos.** The original recordings (1080×2400 VP9 WebM, 3.1 GB for the counted
episodes) are too large for Moodle. The zips hold 720p H.264 copies, on which every screen text
stays readable. Each zip has a `MANIFEST.csv` that ties every copy to its episode, its original
file and that file's SHA-256. The originals stay attached to the `v1.0.0` and `v1.1.0` releases
of the repository.

## Where each course requirement is met

| Requirement | Where |
| --- | --- |
| A working implementation | `src/gui_agent/`; how it fits together: `docs/architecture.md` |
| Three tasks, one per difficulty row, three runs each | `ContactsAddContact`, `MarkorCreateNote`, `MarkorCreateNoteAndSms` (`docs/evaluation.md`, Tasks); 6 runs per task in each series |
| A screen recording of every evaluation run | the video zips: all 42 counted episodes |
| Evaluation results | `docs/results.md`, `results/summary.md`, `results/series2/README.md` |
| The run log, one row per run | `results/run-log.md`; series 2: `results/series2/final/run-log.md` and `results/series2/confirmation/run-log.md` |
| Trajectory logs | `results/raw/**/trace.jsonl` and `results/series2/raw/**/trace.jsonl`; readable per episode in `results/episodes/` and `results/series2/episodes/`, with each step's video time |
| At least one failure analysed | `docs/failure-analysis.md` |
| One improvement with before and after results | `docs/failure-analysis.md` (series 2: the fix, before and after) and `results/series2/README.md` |
| The presentation | `slides.pdf`; run of show and Q&A: `docs/presentation.md` |
| The full checklist, with what is still open | `docs/evaluation.md`, Requirements checklist |

## Results

| Series | Episodes | Outcome |
| --- | --- | --- |
| v1.0.0 final (seeds 201–203) | 18 | 12 PASS, 6 PARTIAL |
| Series 2: the same 18 cases, after the fix | 18 | 17 PASS, 1 FAIL |
| Series 2 confirmation (seeds 301–303, unseen) | 6 | 6 PASS |

The composite task went from 0 of 6 to 6 of 6. Two changes were applied together, so the gain
cannot be credited to either one alone. No advantage of the `evidence_state` variant is shown:
three cases per cell cannot show a difference either way. Cost: $0.44 and $0.46 at list price.

## Check it yourself

No API key, emulator or network is needed (Python 3.11 or newer):

```bash
unzip source-code-v1.3.1.zip
cd agentic-ai-group-project-v1.3.1
python -m pip install -e .
python -B -m unittest discover -s tests   # 218 tests; 3 are skipped without the Anthropic SDK
gui-agent plan --phase final              # the 18 frozen cases; 0 model or emulator calls
```

`results/README.md` ("Check the numbers yourself") rebuilds every published report from the raw
traces and compares it with the committed one. Rerunning a published series needs its tag (from
the git bundle) and a live host: Linux x86-64 with KVM, the Android emulator and an Anthropic key
(`docs/setup.md`).

## Limits

- No live episode was run on `v1.3.1`. The code changed after `v1.1.0` (audit fixes, credential
  protection), so on `v1.3.1` the runner refuses the published manifests; a rerun checks out
  `v1.0.0` or `v1.1.0`.
- Every failed episode has a recorded failure class. Watching every video in full, our own stricter
  rule, is not finished: the passing and confirmation episodes are not reviewed.

## AI assistance

The code and docs were written with AI coding assistants (Claude Code, Codex), directed and
reviewed by the team. Every reported result comes from a recorded AndroidWorld episode scored by
the benchmark's own verifier.
