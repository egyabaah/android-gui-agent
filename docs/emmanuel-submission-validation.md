# Post-presentation candidate validation — 15 October 2026

**UNVALIDATED CANDIDATE — proposed local tag `v1.5.0-rc.1`.** Offline engineering checks pass.
Required recorded live validation and CI for the exact packaged commit remain open. This
candidate must not be described as submission-ready while either gate is open.

Runtime code commit: `b8b89c10091c19216b6dbf10a710088df1ca63c7`.
Source SHA-256 (all package Python paths/bytes and app-skill files):
`0e67be27d12ad9afde5986aa988689d74db9699f35f596abd37ca19110d8a99e`.
Later CI/docs/package commits preserve this runtime hash; the local tag and package verification
record identify the complete archive commit. No candidate release has been published.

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

Detailed commands, exit codes and logs are retained locally under
`.superpowers/sdd/emmanuel-submission/ledger.md` (Git ignored), including `C-offline.json` and
the two verbose suite logs. The extracted package receives separate archive/install/report,
bundle, PDF and media checks recorded beside its ZIP; those checks must actually pass before
being claimed. Mac-replication summaries have no corresponding raw collections here, so fresh
regeneration of those reports is unavailable; their committed bytes remain preserved.

## Open gates and limits

- No new paid request, emulator episode, app setup or data reset has been authorized or run.
  The live venv and named `AgenticTum_Disposable` AVD definition exist; emulator/adb were stopped.
  Installed app/onboarding/map readiness is unverified without starting the disposable AVD.
- The prepared development matrix is five tasks × seed 101 × both variants, ten separately
  approved episodes. Retain every started attempt, recording, trace, official verifier score,
  configuration, claim and independent review separately. These smokes will not establish a
  reliable success rate or become a formal study after outcomes are known.
- No CI has run for the candidate commit. Old Gitea greens concern `main`; audited GitHub
  failures occurred before tests because of budget exhaustion. Neither validates this tag.
- Emmanuel's [OsmAnd account](osmand-exploration.md) is author-reported; cited raw collections
  and recordings are unavailable. Its numerical observations remain outside verified tables.
- The completion gate checks shown values, not persistence; it can miss omitted requirements,
  unknown foreground state and some expense noise, and can refuse valid category/search flows.
  The coordinate recheck reduces a race window but cannot close it. See [architecture](architecture.md).
- The old package verifier's 100 MiB cap is retained; the actual Moodle upload limit is still
  unconfirmed. Felix indicated roughly 20 hours remained on 15 October; no exact cutoff was given.
- Integration remains a maintainer decision: PRs request ordered merge commits while GitHub
  was configured for squash only. Preserve Emmanuel's original history and credit, and carry
  the reviewed fixes before releasing any integrated state.

No push, CI trigger, PR action, setting change, release, teammate message or Moodle upload is
authorized by local package preparation. The original `v1.4.7` submission remains untouched.
