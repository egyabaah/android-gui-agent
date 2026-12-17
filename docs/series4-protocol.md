# Series 4 preparation and decision gates

**PLANNED, NOT FROZEN OR EXECUTED.** All ten development episodes are recorded and
engineering-reviewed. The approved app-setup recovery passed independent engineering review;
no further development run or retry is planned. Full
human playback is deferred to teammate review after the work, at Felix's request. No Series 4
outcome is available. This protocol records the selected design; it does not authorize paid requests.

## Branches and attribution

`main` / `v1.4.7` remains the preserved submission at `7e495289`. The current review branch is
`fix/emmanuel-extension-review` (`8049059` passed Gitea run 6461). The older review branch
`test/emmanuel-improvements` points to `e5ab156` on GitHub and `45ceb672` on Gitea.
**Route change, 15 October 2026:** Felix chose `fix/emmanuel-extension-review` as the branch
for Emmanuel's PRs and handed the work to him ([handoff](course/emmanuel-handoff.md)). The rest of this
section records the earlier plan. The earlier intended integration branch was `test/emmanuel-submission`, starting from the preserved main
baseline. Emmanuel Gyabaah's
actual PRs #62, #63, #64, #65 and #66 merge there in that order, with all 17 original commits
and author objects intact. Retarget all five actual PRs to the extension before merging any,
then recheck each head and base before its merge; branch auto-deletion can otherwise retarget
a dependent PR. Temporary merge-commit setting changes require authorization and restoration;
no default-branch or protection change is part of this work.
Before each merge, pin the extension tip; afterward verify both parents, the expected tree
and unchanged main. The PR head guard does not atomically guard the base. Stop on concurrent
base changes and preserve them for review. Recheck applicable reviews/checks after retargeting;
Gitea evidence does not override GitHub's merge requirements.
Following [CONTRIBUTING.md](../CONTRIBUTING.md), verify green Gitea CI for each original PR's
exact head before its merge. The five separately approved pushes now have successful runs
6455, 6457, 6458, 6459 and 6460, with original optional test skips disclosed in the
[validation note](course/emmanuel-submission-validation.md#completed-ci--emmanuels-five-original-pr-heads).
Recheck those exact heads before integration; these runs do not validate our corrected follow-up.

Our preparation uses `fix/emmanuel-extension-review` and a separate PR into the extension
branch after the five originals, also using a merge commit to retain the atomic fix commits.
Keep merge commits disabled during review/CI waits: use one short authorized setting window
for the originals and a second for the follow-up, restoring the original setting after each,
including on failure. The follow-up includes the separately attributed regression fixes,
test dependency setup, documentation and reporting/package preparation. A later
`docs/emmanuel-series4-evidence` PR adds generated results and final documentation to the
same extension branch. Neither PR targets main. Original PR identity and authorship are
preserved; a non-default branch does not guarantee GitHub contribution-calendar credit.

## Prerequisites

- Development engineering checks are complete for ten seed-101 episodes, preserving all started attempts. Seven recorded
  episodes have official score 1.0; D07 Expense has score 0.0 at its UI-action budget.
  D09 OsmAnd has score 0.0 after three stale-index refusals exhausted its error budget.
  D10 OsmAnd has score 0.0 after one stale-index refusal and two invalid policy responses.
  Their full human playback is pending. Current
  identities and evidence are in the [validation note](course/emmanuel-submission-validation.md).
- Complete trace/recording and independent engineering review of the development episodes
  before the study. Felix has deferred full human playback to his teammate after the work;
  retain it as an open submission-readiness gate, including for all formal episodes. A named
  human must watch each video in full beside its trace. Agent review and successful decoding
  are separate evidence.
- Resolve implementation defects with failing regression tests first. Legitimate model
  failures are retained and explained; success in every smoke is not required.
- Independently review edits and obtain exact-head Gitea CI for the corrected fix-branch
  runtime before generating the formal manifests. The manifest-bearing follow-up PR and the
  actual merged extension commit also need exact-head CI before the runtime tag or any formal
  episode. Green run 6452 validates `45ceb672` and run 6461 validates `8049059`; neither validates
  a later preparation or merge commit.
- Confirm the deadline and spending envelope. The actual Moodle size limit remains unknown;
  the local package limit stays 100 MiB. Do not silently reduce this study to fit a deadline.

Until these prerequisites hold, prepare commands/tools and documentation. Do not generate
canonical manifests before the corrected runtime's CI/review, and do not start formal episodes
before the merged manifest-bearing extension's CI and runtime tag. Never move existing tags.

## Frozen design

| Manifest | Tasks | Seeds | Variants | Episodes |
| --- | --- | --- | --- | ---: |
| `data/series4_final_inputs.json` | Contacts, Markor note, composite, Expense | 201–203 | both | 24 |
| `data/series4_confirmation_inputs.json` | composite | 301–303 | both | 6 |
| `data/series4_osmand_inputs.json` | OsmAnd | 201–203 | both | 6 |

Exact task IDs are `ContactsAddContact`, `MarkorCreateNote`, `MarkorCreateNoteAndSms`,
`ExpenseAddMultipleFromMarkor` and `OsmAndTrack`. Variants are `baseline` and `evidence_state`.
Trial numbers 1, 2 and 3 select each phase's three seeds. Pair order is canonical: Contacts,
composite and OsmAnd start B/E/B across the three trials; Markor note and Expense start E/B/E.
The second variant immediately follows its partner. Run standard final, confirmation, then
OsmAnd final; select each episode through its frozen manifest, including single-variant runs.

| Cohort | Steps / model requests / UI actions | Policy / attempt seconds |
| --- | --- | --- |
| Standard final and confirmation | 80 / 80 / 60 | 900 / 1500 |
| OsmAnd final | 160 / 160 / 120 | 2400 / 3000 |

Common configuration: Anthropic `claude-haiku-5-5`, `https://api.anthropic.com`, key variable
`ANTHROPIC_API_KEY`, JSON schema, high reasoning effort, screenshots, 8192 output tokens per
request, no temperature override, 60-second request timeout, 15-second watchdog margin,
10-second observation and 15-second execution timeout. AndroidWorld revision is
`2dfc5ca3dc590efe9c72ce768f2b04182f2f75c7`. Keep the live Python/SDK environment unchanged;
record installed versions alongside the new environment inventory. No model probe is implicit.

After corrected fix-branch runtime CI/review, use `gui-agent freeze` to generate each JSON and
sidecar once against that committed final runtime. Compare the original 24 identities,
configuration, parameter hashes and pair order with the two Series 3 manifests before any
formal request. Do not print hidden task parameters to the policy. Commit the manifests through
the follow-up preparation PR, obtain its exact-head CI/review, merge it into the extension and
obtain CI for that actual extension commit. Only then pin the manifest-bearing extension as
`series4-runtime-v1.5.0-rc.2` before the first counted attempt.

Prepare a complete command sheet from those manifests with full commit/source/manifest
hashes, exact output directories and one task/trial/variant per command. Only
`AgenticTum_Disposable`, console 5554, is allowed, with `--emulator-only
--allow-task-data-reset`. App/map setup needs its own concrete approval if required. Never
delete a quarantined lock, switch to a physical device, download a model or start parallel jobs.

Every paid episode needs its own approval under [AGENTS.md](../AGENTS.md). Proposed manual
limits are $1 per standard episode and $2 per OsmAnd episode, not hard dollar caps or estimates.
The development envelope after D01 is $11, including the separately approved D02; formal series
$42. Maximum attempt time after D01 is 4h35 development plus 17h30 formal, excluding setup/
review/CI/build. Approval of the protocol does not authorize those requests. Do not read or
copy private credentials.

The first started attempt counts, including failures/aborts/unverified attempts. Retain every
collection and later attempt. No seed replacement or retry-until-success is permitted. Missing
verifier scores stay UNVERIFIED, never zero or PASS. Stop on broken recording/verifier,
uncertain device state or a demonstrated regression. A post-freeze runtime/prompt/skill/model/
budget change requires a separately declared study; do not silently repair and resume Series 4.

## Generation and comparison

Raw output belongs in ignored `runs/emmanuel-series4-2026-10-15/collections/`. Keep generated
reports outside that raw root. Generate three separate reports under `results/series4/final/`,
`results/series4/confirmation/` and `results/series4/osmand/` with `gui-agent report`; do not
pool different-budget collections or suppress mixed-provenance warnings. Generate episode
pages and staged media with `scripts/episode_pages.py --series series4`. Never edit generated
numbers or original data by hand. Preserve incomplete attempts even if they cannot yet report.

`scripts/compare_series.py` audits frozen manifest bytes/sidecars, actual collection inputs,
start events, attempt results, parameter/source/configuration hashes and regenerated reports.
Give it **all** raw collection roots, including failures, aborts and later attempts. Index rows
alone lack parameter hashes and are insufficient provenance. The command refuses incomplete
inventories and a published row that replaces the first started attempt with a later result.

After all three candidate reports exist, run from the candidate repository with the package
installed (no emulator or key needed):

```bash
python -B scripts/compare_series.py \
  --reference-manifest data/series3_final_inputs.json \
  --reference-manifest data/series3_confirmation_inputs.json \
  --reference-root results/series3/raw \
  --reference-report results/series3/final/index.json \
  --reference-report results/series3/confirmation/index.json \
  --candidate-manifest data/series4_final_inputs.json \
  --candidate-manifest data/series4_confirmation_inputs.json \
  --candidate-manifest data/series4_osmand_inputs.json \
  --candidate-root runs/emmanuel-series4-2026-10-15/collections \
  --candidate-report results/series4/final/index.json \
  --candidate-report results/series4/confirmation/index.json \
  --candidate-report results/series4/osmand/index.json \
  --out docs/generated/series4-comparison
```

The output directory must be fresh. Tables distinguish 24 historical matched episodes from
12 new-task episodes. Current main has the same runtime files as the Series 3 freeze, but
this comparison uses preserved historical recordings, not a new main run. Known seeds,
multiple simultaneous runtime changes and possible environment differences prevent causal,
unseen-case or skill-only claims. Record full human playback separately; a reviewer field or
passing automated audit does not establish it.

## Evidence, package and group decision

Publish only after authorization and staged verification: private evidence prerelease
`series4-evidence-v1.5.0-rc.2`, targeting the runtime freeze. Label its automatic source archive
as the pre-study runtime/manifests. Link authenticated media downloads, verify downloaded
bytes/checksums and map each asset to its collection/attempt. Keep decoder warnings and raw
originals. Never change historical releases or mark this evidence prerelease as latest.

After the results/documentation PR and final-head CI, use a different immutable final tag,
`v1.5.0-rc.2`, for the package. Its runtime hash and manifests must match the freeze; its full
tree also contains the new evidence/docs. Never move either tag. Build in a fresh candidate
directory; preserve the original presentation, historical media, bundles and RC1 ZIP. Final
verification includes the newly measured exact suite count, zero unexpected skips, archive/
install/skill/hash/report checks, original authorship, PDF rendering, media and checksums.

Update README, submission index, teammate/validation guides and dated supplement with actual
evidence after it exists. Give the group branch/PR links, commit/source hash, comparison,
ZIP path/size/checksum and open gates. Prepare a message for Felix; do not send it or upload
to Moodle. The group selects the preserved submission or extension. Do not claim submission
readiness while required human playback, CI, package or access evidence remains open.
