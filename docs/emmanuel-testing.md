# Emmanuel's extension: local candidate guide

Prepared on 15 October 2026. Branch: `test/emmanuel-improvements`.

**UNVALIDATED CANDIDATE**, proposed local tag `v1.5.0-rc.1`. This includes Emmanuel Gyabaah's
complete original PR stack plus separately attributed corrections, tests and documentation.
Offline verification passes; recorded live validation and exact-commit CI remain open. No new
experimental series has started. Existing `main`, `v1.4.7` and the original talk remain preserved.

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
testing checkout, performed the checks below and wrote the preview documentation. The three reviewer fixes are separate commits under Felix's configured Git identity, with
Codex-assisted implementation and independent read-only agent review disclosed in their messages. This local branch
does not merge or close Emmanuel's PRs.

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
| Measured outcomes | 66 recorded episodes across Series 1–3 | No new candidate live episodes; separate author-reported exploration has unavailable supporting logs |

The default task selection is still the original three tasks. However, shared prompts, screen
handling and some agent rules change for those tasks too. There is no flag that turns the entire
extension off. Selecting only the original tasks does not reproduce the original runtime.

## Use the local checkout

Folder on Felix's machine:

```text
/home/felix/Projects/agentic-ai-group-project-emmanuel-testing
```

A Python 3.11 environment is already installed in `.venv`. From that folder:

```bash
.venv/bin/python -B -m unittest discover -s tests
.venv/bin/ruff check .
.venv/bin/ruff format --check .
```

For a fresh checkout, install the locked dependencies and the optional image-test dependencies:

```bash
uv sync --frozen --all-extras --python 3.11
uv pip install --python .venv/bin/python -r requirements/test-images.txt
```

Installation can require network access. The test suite uses fake providers and devices; it
does not run a paid model or a real emulator.

These commands show the available plans without executing episodes:

```bash
# Original three tasks: 3 tasks x 3 cases x 2 variants = 18 planned episodes.
.venv/bin/python -m gui_agent plan --phase final \
  --plan-output runs/emmanuel-candidate-plans/default-final.json

# New tasks only: 2 tasks x 3 development cases x 2 variants = 12 planned episodes.
.venv/bin/python -m gui_agent plan --phase development \
  --tasks ExpenseAddMultipleFromMarkor,OsmAndTrack \
  --plan-output runs/emmanuel-candidate-plans/exploration-development.json

# All five: 5 tasks x 3 development cases x 2 variants = 30 planned episodes.
.venv/bin/python -m gui_agent plan --phase development \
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

Original preview logs and probes remain under `runs/emmanuel-preview-checks/`; implementation
and combined-check evidence is under `.superpowers/sdd/emmanuel-submission/` (Git ignored).
A probe exiting zero or a unit suite passing does not close the live or CI gates.

Before integration or submission:

1. Review the exact prepared one-episode command, task/variant, seed/parameters, model, budgets,
   output directory and disposable AVD before each authorized live run, per [AGENTS.md](../AGENTS.md).
   App/map setup is separate authorized work. Keep every started attempt and official score.
2. Obtain CI for the exact candidate commit through an authorized branch push/trigger. Old
   Gitea runs validate historical main; audited GitHub failures did not start tests because of
   budget exhaustion. No remote action has been taken here.
3. Obtain Emmanuel's supporting OsmAnd logs before using its numerical observations as verified
   evidence. They are presently author-reported, outside the 66 historical counted episodes.
4. Resolve PR integration while preserving the 17 original commits: PRs #62–#66 request merge
   commits in order, whereas GitHub was configured squash-only. Do not bulk-squash Emmanuel's
   work as Felix's, or integrate an intermediate state without the three reviewed fixes.
5. Review the fresh candidate ZIP and its package-verification record. `SUBMISSION.md` indexes
   the candidate; the original 27-slide talk plus two historical errata pages stays intact, and
   [the dated supplement](post-presentation-extension-2026-10-15.md) is separate. The old
   `v1.4.7` package remains the evaluated fallback. No upload or replacement is authorized.

The candidate refuses published manifests with a source mismatch. Historical reproduction must
check out the original tags from the Git bundle. A new formal study requires a separate request
and frozen inputs; the ten planned development smokes cannot be counted retrospectively as it.
