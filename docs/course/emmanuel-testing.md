# Emmanuel's extension: teammate review guide

Updated on 15 October 2026. [GitHub branch: `fix/emmanuel-extension-review`](https://github.com/felixapel/agentic-ai-group-project/tree/fix/emmanuel-extension-review).

**UNVALIDATED CANDIDATE.** The local package snapshot `v1.5.0-rc.1` is pinned to
`45ceb672204eb35e476abb8b4f36302fe9b51c7b`; this branch also contains later tools and documentation.
It includes Emmanuel Gyabaah's complete original PR stack plus separately attributed
corrections, tests and documentation.
Offline/package verification and Gitea CI 6452 pass for `45ceb672`, and Gitea CI 6461 passes
for the branch commit `8049059` (407 tests). The ten development episodes are recorded in the
[validation note](emmanuel-submission-validation.md). A later commit needs its own exact-commit
CI. No new formal experimental series has started. Existing `main`,
`v1.4.7` and the original talk remain preserved.

## Approved next branch and comparison

**Route change, 15 October 2026:** Emmanuel's PRs now attach to `fix/emmanuel-extension-review`
instead, and the work is handed to him; see the [handoff](emmanuel-handoff.md). Earlier plan:
after development engineering checks, create `test/emmanuel-submission` from preserved main
and merge Emmanuel's actual PRs #62–#66 there, in order, retaining their 17 author objects.
Merge the separately attributed `fix/emmanuel-extension-review` PR into that branch before
freezing runtime/manifests. A later `docs/emmanuel-series4-evidence` PR contains generated
outcomes and documentation. Neither PR targets main. These new branches/PRs are preparation;
the existing GitHub review link above remains the available snapshot until publication.

The [Series 4 protocol](../series4-protocol.md) records 36 candidate-only episodes, compared with
the 24 historical Series 3 cases, plus 12 new-task cases. All five development workflows must
first receive engineering review. Felix has deferred full human playback to teammate review
after the work; it remains open before a submission-readiness claim. Every paid episode still
needs separate approval under [AGENTS.md](../../AGENTS.md).

The local preparation includes an offline raw-evidence comparison and sanitized
[package tools](../../scripts/submission/README.md). They do not create results or replace the
preserved RC1 package. There is no RC2 package or exact-head CI result yet.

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
| Measured outcomes | 66 recorded episodes across Series 1–3 | Development smokes are separately labelled in the validation note; no formal candidate outcomes. OsmAnd's author-reported exploration still lacks supporting logs |

The default task selection is still the original three tasks. However, shared prompts, screen
handling and some agent rules change for those tasks too. There is no flag that turns the entire
extension off. Selecting only the original tasks does not reproduce the original runtime.

## Review the GitHub branch

Use a GitHub account with access to this private repository:

```bash
git clone --branch fix/emmanuel-extension-review --single-branch https://github.com/felixapel/agentic-ai-group-project.git agent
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
remove the image pins. The [README](../../README.md#a-run-the-tests-any-os) provides venv/pip commands
for Linux, macOS and Windows. Tests use fake providers and devices, without paid models or an
emulator. The branch runs 407 tests with zero skips on Linux (the older `e5ab156` snapshot ran
363). Windows skips four (POSIX-only and symlink tests). Docker intentionally skips four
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
and limits. At the preserved RC1 snapshot, Linux Python 3.11.15 and 3.13.13 ran **363 tests
with zero skips**, with Anthropic 1.12.0, NumPy 2.4.6 and Pillow 12.3.0. Ruff passes. Wheel/sdist, installed skill/hash,
offline Docker, 18/12/30-row plans, registry/parameter construction and six historical report
regenerations pass. Docker alone intentionally skips four image-dependent tests.

[Gitea CI 6452](http://192.168.0.122:3010/felix/agentic-ai-group-project/actions/runs/6452)
also passes 363 tests with zero skips on Linux 3.11/3.13 for the packaged commit above, using
SDK 1.14.0. That link needs homelab network access. Recorded development
checks now cover all ten development episodes: official score 1.0 for Contacts, Markor note and
composite in both variants and Expense baseline, and score 0.0 for Expense `evidence_state`
after its 60-action budget. OsmAnd baseline scored 0.0 after three indexed taps were refused
before submission, exhausting its error budget; no uncertain action or verifier error occurred.
D10 OsmAnd evidence-state also scored 0.0 at its error budget: one stale-index refusal and two
invalid policy responses, all before submission. Both failed attempts are retained and pass
engineering review with those limitations. Request/UI counts, recording hashes and
DTS diagnostics are in the [validation note](emmanuel-submission-validation.md). Full human
playback remains pending. Follow-up tooling adds 44 tests (407 total, zero skips on both
Linux interpreters), independent review and a restricted Docker check; Gitea CI 6461 passes for
`8049059`. These development cases do not establish reliable success rates for either variant
or establish reliable OsmAnd performance. Expense's evidence-state smoke exposes an unfinished
workflow despite its baseline partner's pass; OsmAnd baseline exposes a stale-target guard
limitation; its evidence-state partner also exposes invalid policy responses. No further smoke or retry is planned.

Original preview logs and probes remain under `runs/emmanuel-preview-checks/`; implementation
and combined-check evidence is under `.superpowers/sdd/emmanuel-submission/` (Git ignored).
A probe exiting zero or a unit suite passing does not establish submission readiness. The
packaged snapshot predates the subsequent CI/live evidence; later documentation is not inside it.

Before integration or submission:

1. Preserve the completed ten development cases and their engineering reviews. Any additional
   live episode requires its own reviewed command, task/variant, seed/parameters, model,
   budgets, output directory and disposable AVD approval, per [AGENTS.md](../../AGENTS.md).
   Keep every started attempt and official score; no retry is planned.
2. Complete full recording playback by final submission review, as Felix requested; keep human
   review distinct from the engineering review required before the formal study.
   CI 6452 validates `45ceb672` and CI 6461 `8049059`; a later branch HEAD needs its own exact-commit CI before
   it is called CI-green. No further Gitea push/dispatch is authorized by a GitHub docs update.
3. Obtain Emmanuel's supporting OsmAnd logs before using its numerical observations as verified
   evidence. They are presently author-reported, outside the 66 historical counted episodes.
4. Follow the approved separate-branch route above. PRs #62–#66 require ordered merge commits;
   reconcile the squash-only repository setting with a specifically authorized temporary change
   and restoration. Preserve every original commit and integrate the three reviewed fixes before
   the frozen study. Main remains the historical submission.
5. Select a delivery artifact after confirming the actual Moodle byte limit. The existing ZIP
   passes its local package verifier at 101,603,213 bytes, below 100 MiB but above decimal 100 MB.
   New raw smoke media is separate and does not fit its remaining local-cap space.
   [SUBMISSION.md](SUBMISSION.md) indexes that preserved snapshot; the original 27-slide talk
   plus two historical errata pages stays intact, and
   [the dated supplement](../post-presentation-extension-2026-10-15.md) is separate. The old
   `v1.4.7` package remains the evaluated fallback. No upload or replacement is authorized.

The candidate refuses published manifests with a source mismatch. Historical reproduction must
check out the original tags from the Git bundle. Series 4 has a selected protocol but still needs
final frozen inputs and individual live approvals; development smokes cannot be counted
retrospectively as formal episodes.
