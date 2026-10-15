# Post-presentation extension — 15 October 2026

**UNVALIDATED CANDIDATE — local `v1.5.0-rc.1`.** This supplement describes work after the
9 October talk. Offline engineering verification passes; recorded live validation and CI
for the exact candidate commit remain open. It makes no new success-rate or grading claim.

## Relationship to the presented study

The original 27-slide presentation plus its two existing errata pages is retained unchanged
as `01_presentation_2026-10-09.pdf`. This is a separate supplement,
`07_post_presentation_extension.pdf`; it does not rewrite what was presented.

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
Git identity. They have separate commits and independent read-only agent reviews; no new
human sign-off or live-run authorship is implied. The project retains its AI-assistance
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
The local candidate tag identifies the later complete documentation/package commit, with
the same runtime hash.

- Linux Python 3.11.15 and 3.13.13: 363 tests each, zero skips, with Anthropic 1.12.0,
  NumPy 2.4.6 and Pillow 12.3.0. Ruff lint/format passes. Both CI configurations now install
  the test-only image dependencies; remote CI has not run for this candidate.
- Wheel/sdist build and fresh wheel installation pass. Installed skill selection and source
  hash match the checkout. A distinct local Docker image passes offline tests and an 18-row
  plan, with four intentional image-library skips that were exercised in both host suites.
- CLI plans contain 18 default final rows, 12 explicit new-task development rows and 30
  all-five development rows. All are pending inputs, not results. Pinned AndroidWorld task
  classes generate/round-trip/construct seed-101 inputs without initializing an emulator.
- Six historical reports with available raw inputs regenerate successfully and match their
  committed summaries/logs/indexes. The guard rejects both changed scratch output and failed
  generation. All 455 inventoried historical data/results/slide file hashes remain unchanged.

The OsmAnd account reports development outcomes on a few known seeds. Its cited raw run
collections and recordings are unavailable here. All numerical observations are therefore
author-reported, excluded from verified historical tables and candidate live-validation gates.
They cannot establish a reliable workflow or an independently checked causal skill effect.

## Remaining gates and limitations

Ten development/regression episodes are prepared: five tasks, seed 101, both variants. Each
needs specific approval, the named `AgenticTum_Disposable` AVD, declared request/time/spending
limits, a recording and the official verifier. The emulator is stopped; installed app/map
readiness remains unverified. No paid request or device reset has been made for this candidate.
Every started attempt must be retained, including failures/aborts. These smokes will not become
a formal study retrospectively. A separate full comparison would require 36 episodes, including
the original six confirmation episodes, and separate authorization.

The completion gate checks shown values, not saved state, and may omit requirements or
misclassify some expense provenance. The coordinate recheck cannot eliminate the final race
before AndroidWorld acts and can refuse local animation. Passing offline tests does not close
these live limits. Full playback review of historical passing episodes is also still open.

The candidate package must pass its separate archive, checksum, source-install, historical
report, bundle/authorship, PDF and media verification. Its index records this status separately
from live/CI readiness. The 100 MiB local cap remains; Moodle's actual limit is unconfirmed.
The evaluated `v1.4.7` ZIP remains untouched as the fallback. Upload, release and integration
are separate maintainer decisions. Original PR order and the squash-only repository setting
must be reconciled while preserving Emmanuel's commits and credit.

See `05_source-code/docs/emmanuel-submission-validation.md` for the evidence ledger summary
and `05_source-code/SUBMISSION.md` for the candidate package index.
