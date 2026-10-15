# Emmanuel's extension: teammate review guide

Updated on 15 October 2026. [GitHub branch: `test/emmanuel-improvements`](https://github.com/felixapel/agentic-ai-group-project/tree/test/emmanuel-improvements).

**UNVALIDATED CANDIDATE.** The local package snapshot `v1.5.0-rc.1` is pinned to
`45ceb672204eb35e476abb8b4f36302fe9b51c7b`; this branch also contains later documentation.
It includes Emmanuel Gyabaah's complete original PR stack plus separately attributed
corrections, tests and documentation.
Offline/package verification and Gitea CI pass for `45ceb672`; one of ten planned development
episodes is recorded. No newer exact-commit CI is claimed for later documentation HEADs. No new
formal experimental series has started. Existing `main`, `v1.4.7` and the original talk remain preserved.

## Provenance and credit

The evaluated submission is `v1.4.7`, commit
`7e495289d9df86270f85ce7a6bb766994070fa25`. This candidate starts at
`975563498e84c49e8aa18dc1a87532d247d29450`, containing all 17 of Emmanuel's original commits:

| PR | Contribution authored by Emmanuel Gyabaah |
| --- | --- |
| [#62](https://github.com/felixapel/agentic-ai-group-project/pull/62) | Expense and OsmAnd tasks, parameter handling, loop alerts and indexed scrolling |
| [#63](https://github.com/felixapel/agentic-ai-group-project/pull/63) | Visual progress, coordinate checks, screen settling and normalized typing feedback |
| [#64](https://github.com/felixapel/agentic-ai-group-project/pull/64) | Cross-app value checks, typing alerts and feedback on giving up |
| [#65](https://github.com/felixapel/agentic-ai-group-project/pull/65) | App-skill loading, the OsmAnd skill and packaging/hash support |
| [#66](https://github.com/felixapel/agentic-ai-group-project/pull/66) | The OsmAnd exploratory write-up |

No commits were squashed, cherry-picked or reauthored to create this branch. Codex prepared the
testing checkout, performed the checks below and wrote the documentation. The three reviewer
fixes are separate commits under Felix's configured Git identity, with Codex-assisted implementation
and independent read-only agent review disclosed in their messages. The review branch preserves
Emmanuel's original authorship; publishing it does not merge or close his PRs.

Candidate source SHA-256:
`0e67be27d12ad9afde5986aa988689d74db9699f35f596abd37ca19110d8a99e`.

## What the extension does

The core remains a GUI agent: observe the screen, ask the model for one action, validate it,
execute it and repeat. AndroidWorld's official verifier supplies the task score. The extension
adds app-specific instructions and support for longer workflows.

| Area | Evaluated project | This candidate |
| --- | --- | --- |
| Tasks | Contacts, Markor note, Markor note plus SMS | Those three, plus `ExpenseAddMultipleFromMarkor` and `OsmAndTrack` when explicitly selected |
| Expense workflow | Not supported as a selected task | Read expense entries in Markor and enter them in Pro Expense |
| OsmAnd workflow | Not supported as a selected task | Carry out a track-recording workflow, with app instructions selected when the goal names OsmAnd |
| Context and caching | Episode transcript, progress notes and prompt caching already exist | Retains them and adds an app-skill mechanism; memory and caching are not new in this stack |
| Interaction | Earlier screen checks and progress detection | Different coordinate checks, visual progress detection, extra settling reads and indexed scrolling |
| Feedback | Existing evidence-state completion gate | Additional value-provenance checks and typing alerts; the worker returns the first infeasible claim for reconsideration in both variants |
| Measured outcomes | 66 recorded episodes across Series 1–3 | One separately labelled Contacts baseline development smoke, official score 1.0; nine planned episodes pending. OsmAnd's author-reported exploration still lacks supporting logs |

The default task selection is still the original three tasks. However, shared prompts, screen
handling and some agent rules change for those tasks too. There is no flag that turns the entire
extension off. Selecting only the original tasks does not reproduce the original runtime.

## Review the GitHub branch

Use a GitHub account with access to this private repository:

```bash
git clone --branch test/emmanuel-improvements --single-branch https://github.com/felixapel/agentic-ai-group-project.git agent
cd agent
git log -n 12 --oneline
```

Install the frozen dependencies and test-only image pins with uv:

```bash
uv sync --frozen --all-extras --python 3.11
uv pip install -r requirements/test-images.txt
uv run --no-sync python -B -m unittest discover -s tests
uv run --no-sync ruff check .
uv run --no-sync ruff format --check .
```

Installation can require network access. Keep `--no-sync` so a later uv invocation does not
remove the image pins. The [README](../README.md#a-run-the-tests-any-os) provides venv/pip commands
for Linux, macOS and Windows. Tests use fake providers and devices, without paid models or an
emulator. A successful host check runs 363 tests with zero skips. Docker intentionally skips four
image-library tests and cannot replace this check.

The exact packaged source is available from its local bundle, which clones onto `45ceb672`.
The candidate tag/ZIP are not a GitHub release. Felix's working checkout is
`/home/felix/Projects/agentic-ai-group-project-emmanuel-testing`; its ignored raw smoke data,
CI logs and package artifacts are not included in a teammate's GitHub clone. See the
[validation note](emmanuel-submission-validation.md) for evidence identifiers and availability.

These commands show the available plans without executing episodes:

```bash
# Original three tasks: 3 tasks x 3 cases x 2 variants = 18 planned episodes.
uv run --no-sync gui-agent plan --phase final \
  --plan-output runs/emmanuel-candidate-plans/default-final.json

# New tasks only: 2 tasks x 3 development cases x 2 variants = 12 planned episodes.
uv run --no-sync gui-agent plan --phase development \
  --tasks ExpenseAddMultipleFromMarkor,OsmAndTrack \
  --plan-output runs/emmanuel-candidate-plans/exploration-development.json

# All five: 5 tasks x 3 development cases x 2 variants = 30 planned episodes.
uv run --no-sync gui-agent plan --phase development \
  --tasks ContactsAddContact,MarkorCreateNote,MarkorCreateNoteAndSms,ExpenseAddMultipleFromMarkor,OsmAndTrack \
  --plan-output runs/emmanuel-candidate-plans/all-five-development.json
```

The 18, 12 and 30 are plan sizes, not run results. The development cases are for debugging,
not an unseen evaluation. No manifest is frozen by these commands.

## Verification and remaining decisions

The three reproduced defects have been fixed with failing-before/passing-after regressions,
independently reviewed and committed separately: normalized credential handling (`8ab5461`),
confirmed-unsubmitted typing provenance (`6ad9204`) and small moved targets (`b8b89c1`).
The [validation note](emmanuel-submission-validation.md) records commands, checks, actual skips
and limits. Both Linux Python 3.11.15 and 3.13.13 ran **363 tests with zero skips**, with
Anthropic 1.12.0, NumPy 2.4.6 and Pillow 12.3.0. Ruff passes. Wheel/sdist, installed skill/hash,
offline Docker, 18/12/30-row plans, registry/parameter construction and six historical report
regenerations pass. Docker alone intentionally skips four image-dependent tests.

[Gitea CI 6452](http://192.168.0.122:3010/felix/agentic-ai-group-project/actions/runs/6452)
also passes 363 tests with zero skips on Linux 3.11/3.13 for the packaged commit above, using
SDK 1.14.0. That link needs homelab network access. The first authorized Contacts baseline/101
smoke scores 1.0 with seven steps/requests; recording and teardown are confirmed. Decode has 17
timestamp diagnostics, and full playback review remains pending. The live SDK remains 1.11.0.
This single development case does not establish success rates for either variant or the new tasks.

Original preview logs and probes remain under `runs/emmanuel-preview-checks/`; implementation
and combined-check evidence is under `.superpowers/sdd/emmanuel-submission/` (Git ignored).
A probe exiting zero or a unit suite passing does not establish submission readiness. The
packaged snapshot predates the subsequent CI/live evidence; later documentation is not inside it.

Before integration or submission:

1. Complete the nine remaining development cases only after reviewing each exact one-episode
   command, task/variant, seed/parameters, model, budgets,
   output directory and disposable AVD before each authorized live run, per [AGENTS.md](../AGENTS.md).
   App/map setup is separate authorized work. Keep every started attempt and official score.
2. Complete full recording playback review and keep human review distinct from agent checks.
   CI 6452 validates `45ceb672`; a later proposed branch HEAD needs its own exact-commit CI before
   it is called CI-green. No further Gitea push/dispatch is authorized by a GitHub docs update.
3. Obtain Emmanuel's supporting OsmAnd logs before using its numerical observations as verified
   evidence. They are presently author-reported, outside the 66 historical counted episodes.
4. Resolve PR integration while preserving the 17 original commits: PRs #62–#66 request merge
   commits in order, whereas GitHub was configured squash-only. Do not bulk-squash Emmanuel's
   work as Felix's, or integrate an intermediate state without the three reviewed fixes.
5. Select a delivery artifact after confirming the actual Moodle byte limit. The existing ZIP
   passes its local package verifier at 101,603,213 bytes, below 100 MiB but above decimal 100 MB.
   New raw smoke media is separate and does not fit its remaining local-cap space.
   [SUBMISSION.md](../SUBMISSION.md) indexes that preserved snapshot; the original 27-slide talk
   plus two historical errata pages stays intact, and
   [the dated supplement](post-presentation-extension-2026-10-15.md) is separate. The old
   `v1.4.7` package remains the evaluated fallback. No upload or replacement is authorized.

The candidate refuses published manifests with a source mismatch. Historical reproduction must
check out the original tags from the Git bundle. A new formal study requires a separate request
and frozen inputs; the ten planned development smokes cannot be counted retrospectively as it.
