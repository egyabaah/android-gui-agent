# Submission candidate: a GUI agent for AndroidWorld

TUM Agentic AI block course, group project, presented on 9 October 2026.

**UNVALIDATED CANDIDATE — `v1.5.0-rc.1` package snapshot, 15 October 2026.** The implementation
includes Emmanuel Gyabaah's 17 original commits from PRs #62–#66 and three separately
credited reviewer fixes. The exact packaged commit `45ceb672` passes local engineering/package
checks and [Gitea CI 6452](http://192.168.0.122:3010/felix/agentic-ai-group-project/actions/runs/6452).
Development engineering checks are complete; formal live validation remains incomplete. The
[GitHub review branch `fix/emmanuel-extension-review`](https://github.com/felixapel/agentic-ai-group-project/tree/fix/emmanuel-extension-review)
adds the comparison and package tools and later documentation; its commit `8049059` passed
[Gitea CI 6461](http://192.168.0.122:3010/felix/agentic-ai-group-project/actions/runs/6461)
(407 tests). Later commits need their own exact-commit CI. The ZIP has not been uploaded.
The evaluated `v1.4.7` submission and the talk as given are preserved.

## Next candidate and preserved ZIP

The approved [Series 4 protocol](docs/series4-protocol.md) uses a separate
`test/emmanuel-submission` branch. Emmanuel's actual PRs merge there, followed by a separate
follow-up PR, then a frozen 36-episode study. Main stays unchanged. The new RC2 tag/ZIP and
private evidence release do not exist yet; they require development checks, individual live
approvals, exact-head CI, evidence verification and a fresh package build. Full human playback
is deferred to teammate review and remains an open readiness gate. The
[reusable package tools](scripts/submission/README.md) are preparation, not proof of a new ZIP.
Ten development episodes are recorded: seven official scores of 1.0, one Expense score of
0.0 at its UI-action budget and both OsmAnd variants scoring 0.0 at their error budgets. Engineering review
passes with those limitations retained; human playback remains pending.

The remainder of this index describes the preserved RC1 snapshot. Do not interpret its archive
verification or historical results as current-candidate submission readiness.

For teammate setup and offline commands, start with the [review guide](docs/emmanuel-testing.md).
The [validation note](docs/emmanuel-submission-validation.md) records current CI, development
outcomes, evidence availability and open gates. These Markdown updates are newer than the
preserved ZIP; its PDFs/source/bundle still describe their pre-live/pre-CI snapshot.

| Artifact | Identity and availability |
| --- | --- |
| Review branch | `fix/emmanuel-extension-review` on GitHub; adds later tools and documentation |
| Packaged commit/local tag | `45ceb672204eb35e476abb8b4f36302fe9b51c7b`, `v1.5.0-rc.1`; tag not published |
| Verified ZIP | `AgenticAI_GroupProject_AndroidWorld_v1.5.0-rc.1.zip`; local-only, not attached to this branch |
| Size | 101,603,213 bytes; below 100 MiB but above decimal 100 MB; Moodle cap unconfirmed |
| Verification | Archive/install/tests, reports, bundle/authorship, PDFs and historical media: PASS; independent agent review approved |

ZIP SHA-256: `db017e5d45fe9af5ac557b7ec0fe4dd44da001ca377b235545c5b911089b7a74`.
On Felix's host it is under
`runs/emmanuel-submission-candidate-2026-10-15/out-reviewed/`; package verification is under
the adjacent `verification/` directory. New CI/live artifacts remain separate local files,
not downloads available through this GitHub branch.

**Group:** Felix Apel, Emmanuel Gyabaah, Fiorella Medina, Yihan Xue, Gary Onofre.
Their student numbers are on the Moodle copy of this page (`00_START_HERE.pdf`) and on the title
slide of the presentation; they are not stored in the repository.

**Agent:** one `GuiAgent.step()` per screen; it reads the screen and the task, chooses one action,
and says when it is done. Model: Claude Haiku 5.5 (`claude-haiku-5-5`, effort `high`) through the
Anthropic API. Benchmark: AndroidWorld at commit `2dfc5ca`, scored only by its own task checks.

## Review it in ten minutes

The following describes the extracted ZIP. Nothing in that folder needs to be unzipped again,
and the PDFs and videos open with a double click.

1. `01_presentation_2026-10-09.pdf`: the talk as given, then two pages of corrections.
2. `03_demo/`: the demo episode (46 s), and one composite case before and after the fix (21 s each).
3. `07_post_presentation_extension.pdf`: the dated extension, contributor credit, completed
   local verification and open gates. `02_report.pdf`: current design and candidate limits,
   followed by historical evaluation, results and failure analysis in one
   document. Appendix A has one row per run, in the course's run-log format, with the file name
   of the run's video; Appendix B shows the demo episode and every counted failure step by step.
4. Pick any row of Appendix A and play its video from `04_videos/`. Each video is named after the
   episode's page, which shows every step and every screen the model saw:
   `04_videos/v1.4.1-series3/series3-final-MarkorCreateNote-201-baseline.mp4` belongs to
   `05_source-code/results/series3/episodes/final/MarkorCreateNote-201-baseline.md`.
5. Optional, with Python 3.11 or newer: the offline check under "Check it yourself" (about two
   minutes; no API key or emulator).

A live episode cannot be tried quickly: it needs Linux with KVM, the Android emulator,
AndroidWorld and an Anthropic key (`docs/setup.md`). The recordings of all 66 counted episodes
stand in for it.

## The files in this local candidate

The candidate is one ZIP, `AgenticAI_GroupProject_AndroidWorld_v1.5.0-rc.1.zip`, with one folder:

| File or folder | What it holds |
| --- | --- |
| `00_START_HERE.pdf` | this page, with the group members' names and student numbers |
| `01_presentation_2026-10-09.pdf` | the presentation as given on 9 October 2026 (27 slides, unchanged), followed by two pages of corrections found after the talk |
| `02_report.pdf` | current candidate design/verification followed by historical evaluation/results/failures in one PDF: 1 overview and use case, 2 agent design and implementation, 3 evaluation setup and the requirements checklist, 4 results, 5 failures and findings; Appendix A, the run logs of every series; Appendix B, the demo episode and every counted failure, step by step |
| `03_demo/` | the three clips embedded in slides 12 and 19 of the presentation, with `MANIFEST.csv` naming the video each comes from |
| `04_videos/` | screen recordings of all 66 counted episodes (`v1.0.0-final/` 18, `v1.1.0-series2/` 24, `v1.4.1-series3/` 24) and of 10 development episodes (`development/`: 6 Claude Haiku 5.5, 4 Qwen; not counted) |
| `05_source-code/` | the repository at local candidate `v1.5.0-rc.1`: code (`src/`), tests, docs, frozen inputs (`data/`) and all results (`results/`: reports, run logs, raw traces, failure annotations, one page per episode) |
| `06_git-repository-v1.5.0-rc.1.bundle` | full candidate history, original Emmanuel authorship, historical release tags and local candidate ref; `git clone 06_git-repository-v1.5.0-rc.1.bundle agent && cd agent` lands on the candidate |
| `06_git-repository-v1.4.7.bundle` | unchanged historical bundle named by the presentation's existing errata; its clone lands on historical `v1.4.7` |
| `07_post_presentation_extension.pdf` | separate dated extension; fixes/checks, contributor credit and the open live/CI gates as recorded before this ZIP was built; newer status is in this branch's Markdown |
| `SHA256SUMS.txt` | the SHA-256 of every file above |

**About the videos.** The original recordings (1080×2400 VP9 WebM, about 4.5 GB for the counted
episodes) are too large for Moodle. `04_videos/` holds 720p H.264 copies, on which every screen
text stays readable. Each folder's `MANIFEST.csv` ties every copy to its episode, its original
file and that file's SHA-256. The originals, and a screenshot zip per episode (about 160 MB
together), stay attached to the `v1.0.0`, `v1.1.0` and `v1.4.1` releases of the repository; the
episode pages show the same screenshots as contact sheets.

**Packaged state:** local tag `v1.5.0-rc.1`, commit
`45ceb672204eb35e476abb8b4f36302fe9b51c7b`. Runtime source SHA-256:
`0e67be27d12ad9afde5986aa988689d74db9699f35f596abd37ca19110d8a99e`.
The historical `v1.4.7` remains at `7e495289d9df86270f85ce7a6bb766994070fa25`.
Published results were produced at `v1.0.0` (final), `v1.1.0` (series 2) and `v1.4.0`
(series 3, videos released at `v1.4.1`). They are unchanged and do not measure this candidate.
The original 29-page presentation file, including its errata naming `v1.4.7`, is retained exactly;
the extension is a separate PDF. Tag `v1.4.2` remains the historical duplicate of `v1.4.1`.

## Where each course requirement is met

Paths without a folder number are inside `05_source-code/`.

| Requirement | Where |
| --- | --- |
| A working implementation | `src/gui_agent/`; how it fits together: report section 2 (`docs/architecture.md`) |
| Three tasks, one per difficulty row, three runs each | `ContactsAddContact`, `MarkorCreateNote`, `MarkorCreateNoteAndSms` (report section 3, Tasks); 6 runs per task in each series (3 cases × 2 variants), plus 6 composite confirmation runs in series 2 and in series 3 |
| A screen recording of every evaluation run | `04_videos/`: all 66 counted episodes |
| Demos | `03_demo/`, and slides 10, 12 and 19 of the presentation |
| Evaluation results | report section 4 (`docs/results.md`); per series: `results/summary.md`, `results/series2/README.md`, `results/series3/README.md` |
| The run log, one row per run | report Appendix A; in the repository `results/run-log.md`, and `results/series2/…/run-log.md` and `results/series3/…/run-log.md` (final and confirmation) |
| Trajectory logs | report Appendix B (the demo and every counted failure); `trace.jsonl` per episode under `results/raw/`, `results/series2/raw/` and `results/series3/raw/`; readable per episode in `results/episodes/`, `results/series2/episodes/` and `results/series3/episodes/`, with each step's video time |
| At least one failure analysed | report section 5 (`docs/failure-analysis.md`) |
| One improvement with before and after results | report section 5 (series 2: the fix, before and after) and `results/series2/README.md` |
| The presentation | `01_presentation_2026-10-09.pdf`; run of show and Q&A: `docs/presentation.md` |
| Group members' names and student numbers | this page (Moodle copy), slide 1 of the presentation and the report's title page |
| The full checklist, with what is still open | report section 3, Requirements checklist (`docs/evaluation.md`) |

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

No API key or emulator is needed (Python 3.11 or newer; installing the dependencies needs network
access once). From the extracted ZIP first enter `05_source-code`; from GitHub start at the
cloned repository root:

```bash
python -m pip install -e ".[anthropic]" -r requirements/test-images.txt
python -B -m unittest discover -s tests   # 407 tests (ZIP: 363); zero Linux skips with SDK/image deps
gui-agent plan --phase final              # lists the 18 final cases; 0 model or emulator calls
```

`results/README.md` ("Check the numbers yourself") rebuilds every published report from the raw
traces and compares it with the committed one. Rerunning a published series needs its tag (from
the git bundle) and a live host: Linux x86-64 with KVM, the Android emulator and an Anthropic key
(`docs/setup.md`).

## Limits

- The candidate changes runtime/prompt/skill behavior and refuses historical manifests. A
  Series-3 rerun checks out `v1.4.0` or `v1.4.7`; v1.0.0 and series 2 use their own tags.
- This preserved index's first-live checkpoint was Contacts baseline/101: score 1.0,
  seven steps/requests, confirmed teardown and 17 recording timestamp diagnostics. The current
  development status (ten episodes, D01–D10) is in the [validation note](docs/emmanuel-submission-validation.md).
  Full human playback remains pending. New collections/videos are outside this preserved ZIP.
- Gitea CI 6452 validates `45ceb672`; run 6461 validates `8049059`. Any later commit requires
  new exact-commit CI before being called CI-green. Offline plans/tests are not verifier results.
- OsmAnd exploration is author-reported with unavailable supporting logs, outside verified
  tables. Gate/coordinate limitations remain; see `docs/emmanuel-submission-validation.md`.
- The local ZIP cap is 100 MiB; the actual Moodle limit is unconfirmed. The new raw recording
  exceeds the ZIP's remaining space. Preserve historical evidence when choosing a supported
  media-delivery method. Nothing is uploaded.
- Every failed episode has a recorded failure class. Watching every video in full, our own stricter
  rule, is not finished: the passing episodes, including all of series 3, are not reviewed.
- Neither seed set is unseen by series 3, so series 3 measures reruns of known cases.

## AI assistance

The code and docs were written with AI coding assistants (Claude Code, Codex), directed and
reviewed by the team. Every verified historical result comes from a recorded AndroidWorld episode scored by
the benchmark's own verifier. The extension's exploratory observations are explicitly
author-reported. Codex-assisted reviewer fixes and packaging are separate from Emmanuel's
17 preserved original commits; independent agent review does not imply human sign-off.
