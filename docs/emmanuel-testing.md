# Emmanuel's extension: testing guide and project preview

Prepared on 15 October 2026. Branch: `test/emmanuel-improvements`.

This is a local testing candidate, not a merged release or a new experimental series. It is
based on Emmanuel Gyabaah's complete PR stack. The runtime source is unchanged from his final
PR head; this preview adds a README notice and this guide. The existing `main`, the submission
package and the presentation as given stay separate.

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
testing checkout, performed the checks below and wrote the preview documentation. Reviewer fixes,
if made later, should be separate commits credited to their actual authors. This local branch
does not merge or close Emmanuel's PRs.

Candidate source SHA-256:
`652b16b067783fbb3bef5ba2fca8259fbcadb979fe7ff30653573829d543632b`.

## What the extended project would do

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
| Measured outcomes | 66 recorded episodes across Series 1–3 | No new recorded episodes produced by this branch setup; see the separate exploratory write-up |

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
uv pip install --python .venv/bin/python numpy==2.4.6 Pillow==12.3.0
```

Installation can require network access. The test suite uses fake providers and devices; it
does not run a paid model or a real emulator.

These commands show the available plans without executing episodes:

```bash
# Original three tasks: 3 tasks x 3 cases x 2 variants = 18 planned episodes.
.venv/bin/python -m gui_agent plan --phase final \
  --plan-output runs/emmanuel-preview-checks/default-final.json

# New tasks only: 2 tasks x 3 development cases x 2 variants = 12 planned episodes.
.venv/bin/python -m gui_agent plan --phase development \
  --tasks ExpenseAddMultipleFromMarkor,OsmAndTrack \
  --plan-output runs/emmanuel-preview-checks/exploration-development.json

# All five: 5 tasks x 3 development cases x 2 variants = 30 planned episodes.
.venv/bin/python -m gui_agent plan --phase development \
  --tasks ContactsAddContact,MarkorCreateNote,MarkorCreateNoteAndSms,ExpenseAddMultipleFromMarkor,OsmAndTrack \
  --plan-output runs/emmanuel-preview-checks/all-five-development.json
```

The 18, 12 and 30 are plan sizes, not run results. The development cases are for debugging,
not an unseen evaluation. No manifest is frozen by these commands.

## Verification and open issues

Fresh checks on this checkout: **354 tests passed on Python 3.11.15, with no skips**. Anthropic
1.12.0, NumPy 2.4.6 and Pillow 12.3.0 were installed, so SDK and image tests ran. Ruff 0.16.10
lint and formatting checks passed. The three plans above were generated with zero model/emulator
calls. Skill selection was checked: an OsmAnd goal loads the skill; a Markor goal does not.

The separate review probes still reproduce these issues in the unmodified candidate:

1. A typing action rejected before submission can make later, correctly copied data fail the
   provenance check.
2. A small canvas target can move away from a click while the stale-screen checks accept it.
3. With a specially encoded synthetic credential, normalization introduces plaintext into
   `typed_as` after the original response filter. No real credential or historical leak was
   involved in the reproduction.

Passing unit tests therefore does not establish that this candidate is ready to merge. These
three cases need targeted fixes and regression tests. Local logs, plans, the probe and a machine-readable
verification record are in `runs/emmanuel-preview-checks/` (ignored by Git).

## How to evaluate and submit it later

1. Fix the reproduced issues on isolated branches, keeping Emmanuel's original commits intact.
2. Recheck the suite and obtain CI for the actual commits proposed for integration. GitHub's
   Actions budget blocked the audited PR runs before they started; the existing Gitea workflow
   is an alternative. This local test does not constitute a remote CI run.
3. Before each live run, agree the task, variant, budget and disposable AVD as required by
   [AGENTS.md](../AGENTS.md). The new apps also need the setup described in
   [setup.md](setup.md). Start with regression smoke runs on the original tasks and development
   runs on the new tasks, preserving every attempt and its official score.
4. If measuring success rates for this candidate, freeze a new, separately labelled study.
   The candidate has a different source hash and refuses the published Series-3 manifest.
   Reproduce historical results at their original tags; do not relabel them as results of this
   extension. A skill-effect comparison needs otherwise matched configurations and retained logs.
5. For submission, keep the 9 October talk as presented and add a dated extension. Update the
   architecture, action/app descriptions, CLI/setup instructions, report, limitations and
   contribution statement. The current architecture still describes some earlier behavior,
   including the three-app list and pixel-identical coordinate guard. Regenerate a consistently
   versioned source package, Git bundle and checksums only after deciding what to include.

The [OsmAnd write-up](osmand-exploration.md) contains Emmanuel's reported exploratory observations.
Its referenced raw run directories were absent from the inspected checkouts. Obtain those logs
before treating the numerical claims as independently verified submission evidence. Keep them
separate from the 66 published episodes. There is no new performance or grading claim in this preview.

`SUBMISSION.md` and the presentation files still describe the historical submission; this branch
has not rebuilt or replaced that package. The extension can be credited in an appendix even if
it remains outside the evaluated runtime.
