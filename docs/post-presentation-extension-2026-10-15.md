# Post-presentation extension — 15 October 2026

**UNVALIDATED CANDIDATE — live validation remains incomplete.** This supplement describes
work after the 9 October talk. Local engineering/package verification and Gitea CI pass for
`45ceb672204eb35e476abb8b4f36302fe9b51c7b`, the existing local `v1.5.0-rc.1` snapshot.
All ten planned development smokes are recorded and engineering-reviewed: seven official
scores of 1.0, Expense evidence-state at 0.0 on its UI-action budget and both OsmAnd variants at
0.0 on their error budgets. Human playback
remains pending. The review branch `fix/emmanuel-extension-review` adds the follow-up tools;
its commit `8049059` passes Gitea CI 6461 (407 tests). Neither cited CI run validates a later
branch HEAD. No new success-rate or
grading claim is made.

## Relationship to the presented study

The original 27-slide presentation plus its two existing errata pages is retained unchanged
as `01_presentation_2026-10-09.pdf`. This is a separate supplement,
`07_post_presentation_extension.pdf`; it does not rewrite what was presented. The PDF inside
the preserved ZIP predates the CI/live evidence added to this Markdown. Updating the branch
does not replace that PDF, bundle or archive.

The 66 counted episodes still belong to their frozen Series 1–3 runtimes: 12/18, 23/24 and
24/24 official passes. Neither a completion-gate benefit nor an evidence-state advantage was
established. The extension changes code and shared prompts, so those scores do not measure
this candidate. Historical data, manifests, annotations, recordings and release refs remain
preserved. Historical reruns must use their original tags; the candidate refuses their
manifests with a source mismatch.

## Contributions and credit

Emmanuel Gyabaah authored all 17 original commits in PRs #62–#66. They remain unchanged in
the candidate's ancestry, ending at `975563498e84c49e8aa18dc1a87532d247d29450`.

| PR | Emmanuel's post-presentation contribution |
| --- | --- |
| #62 | Opt-in Expense/OsmAnd tasks, structured parameters, progress/scrolling support |
| #63 | Visual progress and coordinate checks, screen settling and normalized typing feedback |
| #64 | Cross-app value provenance, typing alerts and first-infeasible feedback |
| #65 | Goal-selected app skills, OsmAnd skill and installed skill/source-hash support |
| #66 | Author-reported OsmAnd exploration account |

His earlier transcript memory, progress tracking and caching were already part of the
evaluated project. The subsequent three corrections, regressions, CI test dependencies,
documentation and candidate packaging were Codex-assisted work under Felix Apel's local
Git identity. They have separate commits and independent read-only agent reviews. Codex also
executed ten development episodes under Felix's individual approvals; neither episode
execution nor agent review is human sign-off. The project retains its AI-assistance
disclosure: code and documentation were developed with Claude Code/Codex under team direction.

## What changes in this candidate

Default selection remains Contacts, Markor note, and Markor note plus SMS. Explicit selection
adds `ExpenseAddMultipleFromMarkor` and `OsmAndTrack`; five apps are allowed. Global instructions
and interaction behavior change for the original tasks too. Adding only the OsmAnd skill
leaves course goals' skill text unchanged; it does not restore the historical runtime.

The harness notices visual progress and loops, supports indexed scrolling, takes bounded
settling reads, returns the first infeasible answer once in both live variants, and reports
ASCII typing normalization. Evidence-state adds cross-app value checks and unsourced-typing
alerts. The OsmAnd skill supplies app-use instructions when its name occurs in the goal.
It contains no task parameters, app databases or verifier state. Skill bytes contribute to
the source hash and are included in installed wheels.

Three reproduced defects were corrected separately, with failing regression tests first:

| Commit | Correction and observed regression evidence |
| --- | --- |
| `8ab5461` | Refuse replies whose encoded credential becomes plaintext under device NFKD/ASCII normalization; sanitize stored nested metadata. Red: 28 failing subcases. Green: 110 focused tests, zero skips. Ordinary accented typing remains allowed. |
| `6ad9204` | Exclude confirmed unsubmitted typing from both provenance cutoffs. Red: five expected failures, including a real four-step agent sequence. Green: 112 tests, zero skips; uncertain/submitted/legacy controls retained. |
| `b8b89c1` | Check a 16×16 tap center alongside the broad 128×128 patch so a small moved target is refused before submission. Red: one expected failing subcase. Green: 69 tests, zero skips; unchanged/distant-animation/edge/fallback controls. |

## Completed verification and evidence boundary

Runtime code commit: `b8b89c10091c19216b6dbf10a710088df1ca63c7`.
Runtime source SHA-256:
`0e67be27d12ad9afde5986aa988689d74db9699f35f596abd37ca19110d8a99e`.
The local candidate tag identifies `45ceb672`, the complete packaged commit. The GitHub
review branch `fix/emmanuel-extension-review` adds later tools and documentation with the same
runtime hash.

- Linux Python 3.11.15 and 3.13.13: 363 tests each, zero skips, with Anthropic 1.12.0,
  NumPy 2.4.6 and Pillow 12.3.0. Ruff lint/format passes. Both CI configurations now install
  the test-only image dependencies.
- [Gitea CI 6452](http://192.168.0.122:3010/felix/agentic-ai-group-project/actions/runs/6452)
  passes for the packaged commit above: 363 tests/zero skips on Linux 3.11 and 3.13 using
  SDK 1.14.0, plus lint and Docker (four documented skips). Access needs Felix's homelab network;
  the retained raw job logs are local-only. Run 6452 does not validate later commits; see run
  6461 below for `8049059`.
- Wheel/sdist build and fresh wheel installation pass. Installed skill selection and source
  hash match the checkout. A distinct local Docker image passes offline tests and an 18-row
  plan, with four intentional image-library skips that were exercised in both host suites.
- CLI plans contain 18 default final rows, 12 explicit new-task development rows and 30
  all-five development rows. All are pending inputs, not results. Pinned AndroidWorld task
  classes generate/round-trip/construct seed-101 inputs without initializing an emulator.
- Six historical reports with available raw inputs regenerate successfully and match their
  committed summaries/logs/indexes. The guard rejects both changed scratch output and failed
  generation. All 455 inventoried historical data/results/slide file hashes remain unchanged.
- The fresh ZIP passes archive/source-install/report, bundle/authorship, PDF and media checks,
  including 363 extracted-source tests with zero skips and 76 canonical historical recordings.
  The unchanged ZIP hash and size are recorded in [SUBMISSION.md](course/SUBMISSION.md).

Series 4 preparation adds the independently reviewed raw-evidence comparison (`653157d`)
and packaging guards (`04969d3`) without runtime changes. Both full host suites now pass
407 tests, zero skips; the restricted Docker image passes 407 with four documented image-library
skips. [Gitea CI 6461](http://192.168.0.122:3010/felix/agentic-ai-group-project/actions/runs/6461)
confirms this for `8049059`. Historical report bytes remain unchanged. These tooling checks are
separate from the preserved 363-test RC1 archive/CI evidence above; full RC2 packaging and
merged-extension CI have not run.

Six approved development episodes have official score 1.0: Contacts both variants, Markor note
both variants, and Markor note plus SMS both variants, all seed 101. Agent completion claims are
recorded separately. Their requests/UI counts are 7/6, 7/6, 7/6, 8/7, 13/12 and 13/12 respectively.
D07 Expense `evidence_state` scored 0.0 after 60 requests and 60 UI actions exhausted its
budget; the agent did not claim completion. Repeated app switching left the second entry unfinished.
The failed attempt is retained; no runner, recorder or verifier defect was found. D08 Expense
baseline passed with 24 requests and 23 UI actions. This known-seed pair cannot isolate a cause.
D09 OsmAnd baseline scored 0.0 after three indexed targets changed and taps were refused before
submission, exhausting its error budget. No uncertain submission or verifier defect was found;
the trace does not establish why the UI changed. The unfinished workflow and guard limitation
are retained. D10 OsmAnd evidence-state also scored 0.0 after one stale-index refusal and two
invalid policy responses, all before submission. Its issue-resolution rejection matches the
trace's empty open-issue state; independent review found no demonstrated validator regression.
All ten recordings decode, cleanup completes and independent provenance reviews pass. All full human
playback remains pending; Felix deferred it to teammate review after the work. Raw evidence and
generated pages are local-only, outside the preserved ZIP and the GitHub clone. The
[validation record](course/emmanuel-submission-validation.md) gives IDs/hashes, decoder diagnostics and
availability. These development cases do not estimate reliable success rates or count as formal
Series 4 evidence.

The OsmAnd account reports development outcomes on a few known seeds. Its cited raw run
collections and recordings are unavailable here. All numerical observations are therefore
author-reported, excluded from verified historical tables and candidate live-validation gates.
They cannot establish a reliable workflow or an independently checked causal skill effect.

## Remaining gates and limitations

Ten development/regression episodes ran: five tasks, seed 101, both variants. All ten have
engineering review, with seven official passes and three retained failures. No retry is planned.
Each uses only `AgenticTum_Disposable`, declared request/time/spending limits, a recording and
the official verifier. The first approved setup stopped on onboarding warnings; separately
approved narrower recovery then installed/onboarded Expense and OsmAnd with verified downloads
and map bytes. Non-probe readiness checks and independent review pass. These setup checks
do not establish task success. See the [validation note](course/emmanuel-submission-validation.md#app-setup-and-recovery).
Every started attempt remains evidence, including failures/aborts. Development smokes never
become a formal study retrospectively.

The approved [Series 4 protocol](series4-protocol.md) plans 36 candidate-only episodes against
the historical 24 Series 3 cases, plus 12 new-task cases. Main stays unchanged. Emmanuel's actual
PRs #62–#66 merge into `test/emmanuel-submission`, followed by a separate follow-up PR; runtime
and three manifests freeze before any formal attempt. These remote actions, exact-head CI,
individual live approvals, evidence publication, download/access checks and final tag/package
remain gates. The [package tools](../scripts/submission/README.md) refuse premature builds.

The completion gate checks shown values, not saved state, and may omit requirements or
misclassify some expense provenance. The coordinate recheck cannot eliminate the final race
before AndroidWorld acts and can refuse local animation. Passing offline tests does not close
these live limits. Full playback review of historical passing episodes is also still open.

Package verification passed for the preserved `45ceb672` snapshot and remains separate from
live readiness or CI for a later proposed commit. The 100 MiB local cap remains; Moodle's actual
limit is unconfirmed. The ZIP is 101,603,213 bytes, above decimal 100 MB, and cannot fit the new
raw recording within the remaining local-cap space. Historical evidence must remain preserved.
The evaluated `v1.4.7` ZIP remains untouched as the fallback. Moodle upload and group messaging
remain unauthorized; prepare the comparison for a group decision after the work. Original PR
order and the squash-only repository setting must be reconciled while preserving Emmanuel's commits and credit.

See [candidate validation](course/emmanuel-submission-validation.md) for the evidence summary and
[SUBMISSION.md](course/SUBMISSION.md) for the package index. Inside the ZIP those documents live
under `05_source-code/` and retain their earlier snapshot status.
