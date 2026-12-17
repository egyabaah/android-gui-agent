# Post-presentation candidate validation — 15 October 2026

**UNVALIDATED CANDIDATE — formal study and submission gates remain open.** All ten
seed-101 development episodes are recorded and independently reviewed for provenance: seven
official scores of 1.0 and scores of 0.0 for Expense evidence-state and both OsmAnd variants. Full human playback is deferred to
teammate review and remains pending.
No formal Series 4 episode has started and no RC2 ZIP or final freeze exists.

Preparation uses the [GitHub review branch `fix/emmanuel-extension-review`](https://github.com/felixapel/agentic-ai-group-project/tree/fix/emmanuel-extension-review):
comparison commit `653157d`, package checks commit `04969d3`. Both preserve the runtime below.
Its commit `8049059` passed Gitea CI run 6461 (below). The older branch `test/emmanuel-improvements`
is the earlier snapshot (`e5ab156` on GitHub, `45ceb672` on Gitea) without these tools. The approved
[next route](../series4-protocol.md) merges Emmanuel's actual PRs into a separate extension,
then our separate follow-up PR, leaving main unchanged.

The preserved RC1 package commit `45ceb672204eb35e476abb8b4f36302fe9b51c7b` passes its
local engineering/package checks and Gitea CI. That result does not validate a later HEAD.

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

## Completed RC1 local checks — preserved snapshot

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

## Completed local Series 4 tooling checks

These checks apply to preparation through `04969d3`, with no changes under `src/gui_agent`.

| Check | Completed evidence |
| --- | --- |
| Linux Python 3.11.15 | 407 tests, zero skips, 13.186 s |
| Linux Python 3.13.13 | 407 tests, zero skips, 13.169 s |
| Restricted Docker | Image builds; 407 tests, four documented image-library skips, 11.742 s; network disabled, read-only root, no capabilities or mounted credentials |
| Static checks | Ruff 0.16.10 lint/format, shell syntax and diff whitespace pass |
| Comparison integrity | 19 regression tests; real preserved Series 3 audit: 24 counted rows, 24 PASS, no later attempts |
| Package guards | 25 negative-control/contract tests; seven independent review findings corrected after failing controls; original raw links, asset-byte binding, complete reports, missing pages, source mismatch and tag target checked |
| Read-only regeneration | Reviewer rebuilt both preserved Series 3 reports without changing published bytes; missing annotations fail before generation; existing annotations are copied into temporary storage |
| Pending plans | Standard final 24, composite confirmation 6, OsmAnd final 6; zero model/emulator calls, no frozen formal manifests |

The first 3.11 preparation invocation used a wheel-only environment and skipped seven tests;
that evidence is retained, followed by the complete rerun above. The four Docker skips are
image-dependent tests exercised by both host suites. No unexpected test failure was repaired by
weakening assertions. Offline checks do not supply formal outcomes, package verification,
human playback, authenticated evidence downloads or exact-head CI.

The tracked [package tools](../../scripts/submission/README.md) require a new final tag, runtime
freeze, all 36 raw attempts/reports, checked private-release downloads, historical inventory
and explicit candidate pins before creating output. Their positive full RC2 build and verifier
have **not** run; current gates correctly prevent a premature package.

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

## Completed CI — review-branch commit `8049059`

[Gitea run 6461, number 21](http://192.168.0.122:3010/felix/agentic-ai-group-project/actions/runs/6461)
completed successfully for `8049059a51a073bbb87c19b69ff7c42d238c294d` on
`fix/emmanuel-extension-review`, with the runtime source hash below. It needs the same homelab access.

| Job | Recorded outcome |
| --- | --- |
| Ruff lint/format | Pass; 197 files checked for formatting |
| Linux Python 3.11 | 407 tests, zero skips; SDK 1.14.0 |
| Linux Python 3.13 | 407 tests, zero skips; SDK 1.14.0 |
| Docker | 407 tests, the same four documented image-library skips |

No GitHub Actions run exists for this commit: the GitHub workflow runs on pushes to `main` only.
Run 6461 does not validate any later commit, a manifest-bearing commit or a merged extension.

A Windows review on 15 October 2026 (Windows 11, Python 3.11.15, SDK 1.12.0, image pins
installed) recomputed the same runtime hash and ran the 407 tests: the pixel, credential and
provenance regressions executed and passed. Two POSIX-only process-group tests skip there, and
two symlink tests errored (WinError 1314) because Windows without Developer Mode or admin rights
cannot create symlinks; a later commit makes those two skip on that error only. Windows is a
review host, not a live host.

## Completed CI — Emmanuel's five original PR heads

Felix separately authorized five non-force Gitea feature/docs branch pushes and their CI.
They ran serially, with no competing repository run before each push or overlapping new run
in the retained post-run metadata. Each run completed successfully with all four expected
jobs successful: Ruff, Linux Python 3.11.15, Linux Python 3.13.13 and Docker offline.

| Original PR | Exact head | Gitea run | Tests / skips in each of the three test jobs |
| --- | --- | --- | --- |
| #62 | `7c961ced4f6812c27c35fb635cd89cbfd98cb391` | [6455](http://192.168.0.122:3010/felix/agentic-ai-group-project/actions/runs/6455) | 320 / 0 |
| #63 | `c7e1d5065f8be8085a342b5201356c56f92696d9` | [6457](http://192.168.0.122:3010/felix/agentic-ai-group-project/actions/runs/6457) | 330 / 2 |
| #64 | `45cac826f0acc6e5d50f5af34d4a80564bd7914d` | [6458](http://192.168.0.122:3010/felix/agentic-ai-group-project/actions/runs/6458) | 346 / 2 |
| #65 | `13aa2f308a150e80b58f0bba16629908547aa4bb` | [6459](http://192.168.0.122:3010/felix/agentic-ai-group-project/actions/runs/6459) | 354 / 2 |
| #66 | `975563498e84c49e8aa18dc1a87532d247d29450` | [6460](http://192.168.0.122:3010/felix/agentic-ai-group-project/actions/runs/6460) | 354 / 2 |

The two skips on #63–#66 are the optional Pillow/NumPy animation test and Pillow visual-progress
test. Their original commits were preserved; the corrected candidate installs the image test
dependencies and executes those cases locally. The Python-job doctors report SDK 1.14.0 and
an unavailable prepared AndroidWorld environment; successful CI does not certify that live host.
Raw job logs and their hashes are local under `series4-preparation/PRNN-ci-evidence.json` in the
ignored ledger directory. These homelab links require network access. This is exact-head CI for
the five originals, not the corrected 407-test candidate, a merged extension or a final package.
No GitHub PR retarget, merge or repository-setting change was made by these five pushes.

## Recorded development checks — ten of ten

A plain-language summary of these runs, feature by feature, is in
[emmanuel-extension-results.md](../emmanuel-extension-results.md).

Each episode had its own approval accepting a manual dollar ceiling, not a hard cap.
D01 used the clean `45ceb672` package checkpoint; D02–D10 used clean
`e5ab156a11bff8e67bc9881ed98b3f6ce2fb4a28`. All used the runtime hash above,
Anthropic `claude-haiku-5-5` / high effort, live Python 3.11.15 / SDK 1.11.0 and only
`AgenticTum_Disposable` (`emulator-5554`) with `--emulator-only --allow-task-data-reset`.
Standard limits: 80 steps / 80 requests / 60 UI actions, 900 s policy / 1500 s attempt.
OsmAnd uses 160 / 160 / 120, 2400 s policy / 3000 s attempt, with an individually accepted
manual $2 ceiling rather than $1. Both use 8192 output tokens/request; neither dollar ceiling
is a hard cap. The existing disposable AVD was reused; no lock was removed.

| Episode | Task / variant (seed 101) | Official score | Agent completion claim | Steps / requests / UI | Engineering review | Human playback |
| --- | --- | ---: | --- | --- | --- | --- |
| D01 | Contacts / baseline | 1.0 | true | 7 / 7 / 6 | Pass | Pending |
| D02 | Contacts / evidence_state | 1.0 | true | 7 / 7 / 6 | Pass | Pending |
| D03 | Markor note / evidence_state | 1.0 | true | 7 / 7 / 6 | Pass | Pending |
| D04 | Markor note / baseline | 1.0 | true | 8 / 8 / 7 | Pass | Pending |
| D05 | Markor note + SMS / baseline | 1.0 | true | 13 / 13 / 12 | Pass | Pending |
| D06 | Markor note + SMS / evidence_state | 1.0 | true | 13 / 13 / 12 | Pass | Pending |
| D07 | Expense / evidence_state | 0.0 | false | 60 / 60 / 60 | Pass | Pending |
| D08 | Expense / baseline | 1.0 | true | 24 / 24 / 23 | Pass | Pending |
| D09 | OsmAnd / baseline | 0.0 | false | 29 / 29 / 26 | Pass; guard limitation | Pending |
| D10 | OsmAnd / evidence_state | 0.0 | false | 21 / 21 / 18 | Pass; guard and policy-response limits | Pending |

| Episode | Collection | Attempt |
| --- | --- | --- |
| D01 | `e4d62fb065f84a55a18f3a16ed9829cd` | `b6a6fe19e17e4f7a81fc833101ec843b` |
| D02 | `cf76d59a590b4ea981d0b9305b1c8fd2` | `276fd4dc16404ad1a04bb1c3ef492f28` |
| D03 | `c1ba87fe4a6449dca653f27e5f35e07e` | `cfd74807fe6a4331afb26317b9eff17a` |
| D04 | `32ee8db517f940e28fdb3ed8d9905b3b` | `91745f6724144bc5aa89f34b7ac1e897` |
| D05 | `22480984cdea47929ce4fe649c826c1b` | `cc50b21ba74f4d5682cd52034750730c` |
| D06 | `506fb3932c304d89abb09606fa995a0c` | `fed844222f184b5b8ec42120fe8658e0` |
| D07 | `b3e50479953d4a149624f918d7ba69b9` | `eaaa278e36ea4e98910fa20f99b6d7ef` |
| D08 | `acc9dbc41208401b85b5c2be0c56db41` | `64c0b05cfd0b4c8e9eae1efcb10c712b` |
| D09 | `01910246f8c54ade8c293bf8bdf4981a` | `2c88ab2f5519483ba9fe0780e3069ba2` |
| D10 | `4d9114ed6f1640b2b97e08cc5c429f60` | `9e4b3474389c453dbc1e292b0b18ae71` |

All raw collections are local under `runs/emmanuel-development-smoke-2026-10-15/`, in their
numbered episode folders. No retry, uncertain submission, verifier error or quarantine was
recorded. Recorders acknowledged start/stop, files were collected, watchdogs completed and
cleanup released the device. D05's recipient is generated by AndroidWorld for the emulator.
`gui-agent report` and `scripts/episode_pages.py` generated separate reports/pages/staged assets;
the generated local links resolve. They are outside the preserved ZIP and GitHub clone.

D07 exhausted its 60-action UI budget after repeated switching between Markor and Pro Expense.
All 60 actions were submitted and executed. Screenshot/trace review shows one saved entry and
the second unfinished at the terminal screen. The official failure is retained; no retry was
started. Independent engineering review found no runner, recorder or verifier defect. This
workflow limitation does not demonstrate a new deterministic code defect or a causal effect
of the completion gate. Passing engineering review does not change its official score.
D08's baseline partner completed both entries with official score 1.0 and an agent completion
claim. A single known-seed pair cannot establish a variant advantage or isolate a cause.

D09 stopped after stale indexed targets were refused before submission at steps 2, 26 and 29,
exhausting its three-error budget. The remaining 26 actions were submitted. Source/trace review
confirms no uncertain action, submission or verifier defect; the trace does not establish why
the UI changed. The route workflow remained unfinished. This guard limitation and the official
failure are retained, with no retry or change to the guard or error budget.

D10 stopped at the same three-error budget: a stale indexed target at step 2, a targeted action
without visible evidence indices at step 4 and an attempt to resolve an issue that was no longer
open at step 21. All three errors preceded submission; 18 other actions were submitted. Trace
review confirms the open-issue count was already zero before the final response, consistent with
its rejection. No uncertain submission, verifier defect or deterministic validator regression was
demonstrated. The route remained unfinished. Its parameter hash matches D09's; the different
route strategies are model behavior. Both failed OsmAnd attempts remain evidence, with no retry.

| Episode | Raw recording seconds / bytes | SHA-256 | Full decode |
| --- | --- | --- | --- |
| D01 | 50.597 / 36,399,596 | `4173bca75cfd0dd724250ec3ccf23a6cb34b9a3db9d0a8d6d7de973c978f637c` | Exit 0, 17 DTS diagnostics |
| D02 | 62.047 / 43,371,192 | `c74f625ca49cc7b08b807352e4333d0094807c83b0b14b9c8c99c008863efe3c` | Exit 0, 24 DTS diagnostics |
| D03 | 62.487 / 44,959,360 | `b0c8b41ddd3e78170871fcfa2a5797796cd1c942712adca4476a9d38d13b5d37` | Exit 0, 26 DTS diagnostics |
| D04 | 53.912 / 37,210,951 | `6862d759b9f73b26de02fa148c78de1ff2ff52fba1a97031782bb2cfe75b1850` | Exit 0, 25 DTS diagnostics |
| D05 | 92.356 / 64,774,060 | `343bbf66b639b29a91a75f359ec22f1bf5d7bdfa71e10671223ab22f5f30af84` | Exit 0, 36 DTS diagnostics |
| D06 | 139.618 / 92,567,868 | `a30593a38e4bdcde8a62f0894c3f63c5f8091455b811c2c4eaf0d15dbb945f02` | Exit 0, 52 DTS diagnostics |
| D07 | 632.702 / 707,989,901 | `29324cc428b7baecc90cf56be9a9ce7a9d3d17bb1c56c356b64d721fa4018b4b` | Exit 0, 254 DTS diagnostics |
| D08 | 177.066 / 173,585,337 | `eade4631876fb51b88fa5cea33058d0295c2eeb0bbe92016653a1f968f06a9c0` | Exit 0, 71 DTS diagnostics |
| D09 | 227.857 / 360,145,250 | `52f80405e1bfc6b5034463bb8a3b5ef318e4e070f8c9e10098511e99c7847f54` | Exit 0, 97 DTS diagnostics |
| D10 | 175.555 / 175,252,582 | `09609d288798f7407e395036726b0f8642ed03dcd9dce284511969add665926d` | Exit 0, 74 DTS diagnostics |

Decode diagnostics are nonmonotonic timestamps reported by the null muxer. Agent screenshot/
trace inspection and independent provenance review are separate from full human playback.
Raw `visual_review` remains pending, `full_episode_visually_verified` null and
`deliverables_complete` false. Felix deferred playback to teammate review after the work;
record the named human and any discrepancy before submission readiness. Ten known development
cases cannot estimate a reliable success rate and will never count toward formal Series 4.

## App setup and recovery

The separately approved 900 s / zero-model app setup was stopped with SIGINT, exit 130, on its
warning condition. AndroidWorld's existing Contacts selector could not find `Don't allow`;
Markor's all-files permission screen was absent, and SMS onboarding was interrupted. No
Expense/OsmAnd/map bytes were downloaded or installed. Logs and a post-stop screenshot are
retained locally; this setup is not an episode or a result. No runtime/source change is proposed.

Felix then separately approved a narrower recovery using the same pinned AndroidWorld setup
for only the two missing apps and the existing Contacts permission fix. It ran once, exit zero,
without warnings or model/API calls. Downloaded assets total 361,941,788 bytes; pinned Google
object generations, exact sizes and published MD5s were checked before installation, and the
downloaded SHA-256s were recorded. Independent review rehashed all three assets.

Read-only checks confirm Expense 1.0.0-beta05 (code 11), OsmAnd 4.6.13 (code 4613), nonempty app
snapshots, Markor UID all-files access, default Simple SMS and denied/fixed Contacts notifications.
The copied Liechtenstein map is 7,241,271 bytes, SHA-256
`57a1955c6f517a114999fa50480ecc1402ed9b524db602540ac1c08f57ff140e`, matching the download.
The non-probe doctor and explicit app launches pass. Screenshots show Expense home and OsmAnd's
map without onboarding; the world overview does not prove a successful Liechtenstein search.
Independent engineering review found no remaining setup issue. No AVD restart, lock removal,
runtime/source edit or remote change occurred. Setup evidence is separate from task outcomes;
each remaining live episode still needs its individual approval and review.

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

- All ten individually approved development episodes and engineering reviews are complete;
  full human playback remains open. No further smoke or retry is planned. App setup
  and independent onboarding checks passed after the separately approved recovery above.
- The completed matrix is five tasks × seed 101 × both variants. Retain every started attempt,
  recording, trace, official verifier score,
  configuration, claim and independent review separately. These smokes will not establish a
  reliable success rate or become a formal study after outcomes are known.
- New exact-commit CI is needed before describing a later branch HEAD as CI-green. Run 6452
  remains evidence for `45ceb672` only and run 6461 for `8049059` only; no new Gitea push or
  workflow dispatch is implied by publishing documentation on GitHub.
- OsmAnd's live map can change between observation and action. Each such pre-submission
  refusal consumes one of the three error slots; D09 ended on three of them. The Series 4
  OsmAnd budgets raise steps and actions but not this error budget, so OsmAnd outcomes partly
  reflect screen settling. Decide before the runtime freeze whether to accept and report this.
- Emmanuel's [OsmAnd account](../osmand-exploration.md) is author-reported; cited raw collections
  and recordings are unavailable. Its numerical observations remain outside verified tables.
- The completion gate checks shown values, not persistence; it can miss omitted requirements,
  unknown foreground state and some expense noise, and can refuse valid category/search flows.
  The coordinate recheck reduces a race window but cannot close it. See [architecture](../architecture.md).
- Full playback review remains pending, including historical passing episodes. Agent review
  and a successful decode are not human sign-off.
- The old package verifier's 100 MiB cap is retained; the actual Moodle upload limit is still
  unconfirmed. The verified ZIP is below 100 MiB but above decimal 100 MB. Its remaining space
  cannot hold even D01's 36.4 MB raw recording; all ten new raw videos remain separate. Preserve historical evidence while deciding a
  supported delivery method. No exact submission cutoff was supplied.
- The approved route uses a separate extension, actual PRs #62–#66 and our separate follow-up
  PR, followed by the planned 36-episode formal study. Concrete remote actions/settings changes,
  exact-head CI, immutable freeze/evidence/final tags and release access checks remain pending.
  GitHub's squash-only setting must be reconciled with preservation of the original 17 commits.
  Each original PR now has its own exact-head green Gitea CI above, with original optional
  skips disclosed. Corrected candidate, manifest-bearing PR, actual extension and final-head
  CI remain separate gates.
  Read-only ruleset/protection lookups returned HTTP 403 because those features are unavailable
  on the private repository's current plan. Applicable inherited rules and required checks or
  reviews could not be established from that API evidence; this does not prove their absence.
  No integration targets main.

The exact old reviewed-commit Gitea push/CI and GitHub review branch were authorized earlier.
Each next live episode still needs approval. Execute the approved extension route only through
its concrete reviewed remote-action approvals; no message, Moodle upload or main merge is
part of this work. The original `v1.4.7` submission remains untouched.
