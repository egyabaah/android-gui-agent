# Post-presentation candidate validation — 15 October 2026

**UNVALIDATED CANDIDATE — live validation is incomplete.** The reviewed code/package commit
`45ceb672204eb35e476abb8b4f36302fe9b51c7b` passes local engineering/package checks and Gitea CI.
One of ten planned development episodes is recorded. The
[GitHub review branch](https://github.com/felixapel/agentic-ai-group-project/tree/test/emmanuel-improvements)
also carries later documentation; no exact-commit CI result is claimed for a later branch HEAD.

Runtime code commit: `b8b89c10091c19216b6dbf10a710088df1ca63c7`.
Source SHA-256 (all package Python paths/bytes and app-skill files):
`0e67be27d12ad9afde5986aa988689d74db9699f35f596abd37ca19110d8a99e`.
The existing local tag `v1.5.0-rc.1` and verified ZIP are pinned to the commit identified above.
Later documentation preserves this runtime hash. The ZIP remains its pre-live/pre-CI snapshot;
newer evidence below is retained separately. No candidate tag, release or ZIP has been uploaded.

## Attribution and preserved evidence

Emmanuel Gyabaah authored all 17 original commits in PRs #62–#66, ending at
`975563498e84c49e8aa18dc1a87532d247d29450`. They remain unchanged ancestors, with their
original authorship. His earlier memory/context and prompt-caching work was already part of
the evaluated project; app skills are a later extension. The subsequent corrections below
were implemented with Codex under Felix Apel's local commit identity, with independent
read-only agent review. That review is engineering evidence, not a human sign-off.

`main` and `v1.4.7` remain at `7e495289d9df86270f85ce7a6bb766994070fa25`. All 455 recorded
data/results/original-slide file SHA-256 values match the initial inventory. The original
presentation and its two existing errata pages are retained; the dated extension is separate.
No historical result, annotation or manifest was rewritten. The old evaluated ZIP remains
available as the fallback submission.

## Reproduced defects and corrections

| Correction | Failing regression before the change | Passing verification after the change |
| --- | --- | --- |
| `8ab5461`: normalized credential refusal | Synthetic fullwidth/escaped key reached the real adapter path, including `typed_as`; 28 failing subcases, no errors | 110 focused tests, zero skips; whole unsafe replies refused before action parsing, nested metadata sanitized; ordinary accented typing still works |
| `6ad9204`: submission-aware provenance | Confirmed stale typing attempt blocked a later read/type/complete sequence; five expected failures | 112 focused tests, zero skips; confirmed pre-submission refusals excluded from both cutoffs; submitted, uncertain and legacy controls stay conservative |
| `b8b89c1`: small moved coordinate target | A moved 20×20 target with an accepted coarse fingerprint still submitted a tap; one expected failing subcase | 69 focused tests, zero skips; 16×16 center check plus existing 128×128 window refuses before submission; unchanged, distant-animation, edge, dimension and missing-key controls |

Each fix was independently reviewed before its separate commit. The earlier diagnostic probes
are preserved; their exit status alone was never treated as a passing regression. No assertions
were weakened and no architecture redesign or unrelated issue work was included.

## Completed local checks

| Check | Actual evidence |
| --- | --- |
| Linux Python 3.11.15 | 363 tests passed, zero skips |
| Linux Python 3.13.13, separate environment | 363 tests passed, zero skips |
| Critical dependencies | Anthropic 1.12.0, NumPy 2.4.6, Pillow 12.3.0 in both; wire and pixel regressions execute |
| Ruff 0.16.10 | Lint and formatting pass; diff whitespace check passes |
| Build and fresh wheel installation | Wheel and sdist build; installed OsmAnd skill selected for an OsmAnd goal and absent for Markor; installed source hash equals checkout |
| CI preparation | Both Gitea/GitHub test jobs install the same test-only image pins; no production dependency or lock upgrade |
| Distinct local Docker image | `agentic-emmanuel-candidate:b8b89c1` builds; tests and 18-row plan run with network disabled, no capabilities or mounted credentials |
| Docker test limits | 363 tests, four intentional image-library skips: two coordinate tests, visual-fingerprint test and credential-to-adapter integration; these ran in both host suites |
| Configuration/dependencies | Compose validates without resolving any `.env`; uv 0.11.15 frozen export matches locked dependencies, excluding only the generated command header |
| Pending CLI plans | Original default three tasks: 18 final rows; explicit new two: 12 development rows; all five: 30 development rows; zero model/emulator calls |
| Pinned AndroidWorld registry | `2dfc5ca3dc590efe9c72ce768f2b04182f2f75c7`; all five seed-101 tasks generate parameters, round-trip JSON and construct without an emulator |
| Historical report compatibility | All six reports with available raw inputs regenerate with exit zero; summaries, logs and index JSON match raw bytes; CSV comparison normalizes only CRLF |
| Fail-closed report guard | Deliberately changed scratch output is rejected; failed regeneration (exit 7) is rejected even when matching files already exist |
| Historical manifest guard | Candidate refuses Series-3 inputs with `Code differs from the frozen manifest.`; historical reruns require their original tags |

Detailed commands, exit codes and logs are retained locally on Felix's host under
`.superpowers/sdd/emmanuel-submission/ledger.md` (Git ignored), including `C-offline.json` and
the two verbose suite logs. These ignored logs are not included in a GitHub clone. Mac-replication
summaries have no corresponding raw collections here, so fresh regeneration of those reports
is unavailable; their committed bytes remain preserved.

## Completed CI — exact reviewed commit

[Gitea run 6452, number 15](http://192.168.0.122:3010/felix/agentic-ai-group-project/actions/runs/6452)
completed successfully for `45ceb672204eb35e476abb8b4f36302fe9b51c7b`. The link requires access
to Felix's homelab network; a teammate outside that network cannot inspect it directly.

| Job | Recorded outcome |
| --- | --- |
| Ruff lint/format | Pass; 186 files checked for formatting |
| Linux Python 3.11 | 363 tests, zero skips; SDK 1.14.0 |
| Linux Python 3.13 | 363 tests, zero skips; SDK 1.14.0 |
| Docker | 363 tests, four documented image-library skips; offline plan, zero model calls |

Critical SDK wire, credential and pixel tests execute in both Linux jobs. Local suites used
SDK 1.12.0; CI resolved 1.14.0 within the declared compatible range. The live environment still
uses 1.11.0 and was not upgraded. Root retrieved all four job logs; the parsed record is
`.superpowers/sdd/emmanuel-submission/G-ci-evidence.json`. GitHub branch publication did not
dispatch another workflow. This result does not establish CI for subsequent documentation commits.

## Recorded development smoke — one of ten

Codex executed this one episode under Felix's specific approval, including a manual $1 ceiling
that was explicitly accepted as not being a hard dollar cap. No later episode was authorized.

| Field | Recorded evidence |
| --- | --- |
| Case | `ContactsAddContact`, `baseline`, development seed 101 |
| Source and model | Runtime hash above; Anthropic `claude-haiku-5-5`, effort `high` |
| Declared limits | 80 steps, 80 model requests, 60 UI actions; 8192 output tokens/request; 900 s policy deadline, 1500 s attempt deadline |
| Device | Only `AgenticTum_Disposable`, with `--emulator-only --allow-task-data-reset` |
| Official score | 1.0/success from AndroidWorld; benchmark evaluation recorded |
| Agent claim | Complete, stop reason `agent_done`; distinct from the official score |
| Execution | Seven steps, seven model requests, six UI submissions; no retry, unknown submission or quarantine |
| Recording and teardown | Recording start/stop acknowledged and collected; cleanup closed and lock released |
| Review | Independent read-only agent review agrees with trace/screens/score/configuration; full playback and human review pending |

Collection `e4d62fb065f84a55a18f3a16ed9829cd`, attempt `b6a6fe19e17e4f7a81fc833101ec843b`,
is retained under `runs/emmanuel-development-smoke-2026-10-15/01-ContactsAddContact-101-baseline/`.
`gui-agent report` and `scripts/episode_pages.py` generated the report and episode page; they
were not hand-edited. All eight local links across the page and index resolve.

The raw recording is VP9+Vorbis, 1080×2400, 50.597s, 36,399,596 bytes; SHA-256
`4173bca75cfd0dd724250ec3ccf23a6cb34b9a3db9d0a8d6d7de973c978f637c`.
Full decode exits 0 with 17 nonmonotonic-DTS diagnostics from the null muxer. Screenshot/trace
review agrees with the saved contact; decoding is not full visual playback. Raw
`visual_review` remains pending and `full_episode_visually_verified` remains null.
The recording, generated pages and raw collection are local-only and outside the candidate ZIP;
they cannot be downloaded from this GitHub branch. One smoke is not a success-rate estimate.

## Verified local package snapshot

The ZIP at `runs/emmanuel-submission-candidate-2026-10-15/out-reviewed/` passes its separate
archive/install/report, bundle/authorship, PDF and media verifier. Extracted source passes 363
tests with zero skips; all 76 canonical historical recordings and original authorship are checked.
The final four PDFs pass structural checks and were visually inspected. The presentation remains
byte-identical, and its first 27 pages match the original talk render.

`AgenticAI_GroupProject_AndroidWorld_v1.5.0-rc.1.zip` is 101,603,213 bytes; SHA-256
`db017e5d45fe9af5ac557b7ec0fe4dd44da001ca377b235545c5b911089b7a74`.
The package verification record is `verification/verify-reviewed/result.json` beside the local
build. Its PDFs, bundle and source retain `45ceb672` and their pre-live/pre-CI status text. This
branch's updated documentation and subsequent CI/live evidence do not silently replace them.

## Open gates and limits

- Nine development episodes remain unexecuted and individually unapproved. The next prepared
  case is Contacts `evidence_state`, seed 101. Expense/OsmAnd installed-app/onboarding/map
  readiness still needs checking and may require separately authorized setup.
- The prepared matrix is five tasks × seed 101 × both variants, ten episodes requiring separate
  approval. Retain every started attempt, recording, trace, official verifier score,
  configuration, claim and independent review separately. These smokes will not establish a
  reliable success rate or become a formal study after outcomes are known.
- New exact-commit CI is needed before describing a later branch HEAD as CI-green. Run6452
  remains evidence for `45ceb672` only; no new Gitea push or workflow dispatch is implied by
  publishing documentation on GitHub.
- Emmanuel's [OsmAnd account](osmand-exploration.md) is author-reported; cited raw collections
  and recordings are unavailable. Its numerical observations remain outside verified tables.
- The completion gate checks shown values, not persistence; it can miss omitted requirements,
  unknown foreground state and some expense noise, and can refuse valid category/search flows.
  The coordinate recheck reduces a race window but cannot close it. See [architecture](architecture.md).
- Full playback review remains pending, including historical passing episodes. Agent review
  and a successful decode are not human sign-off.
- The old package verifier's 100 MiB cap is retained; the actual Moodle upload limit is still
  unconfirmed. The verified ZIP is below 100 MiB but above decimal 100 MB. Its remaining space
  cannot hold the new 36.4 MB raw recording. Preserve historical evidence while deciding a
  supported delivery method. No exact submission cutoff was supplied.
- Integration remains a maintainer decision: PRs request ordered merge commits while GitHub
  was configured for squash only. Preserve Emmanuel's original history and credit, and carry
  the reviewed fixes before releasing any integrated state.

Felix separately authorized the exact reviewed-commit Gitea push/CI, GitHub branch creation and
this documentation update. Further live runs, Gitea pushes/dispatches, PRs, settings, merges,
releases, messages and uploads remain separate decisions. The original `v1.4.7` submission
remains untouched.
