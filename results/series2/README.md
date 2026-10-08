# Series 2: the same cases after the fix

Series 2 re-ran the 18 frozen final cases of v1.0.0 after two changes. Then it ran the composite
task on three held-out seeds that no fix was tuned on. Only these three seeds (301–303) are
unseen; seeds 201–203 are the same cases as v1.0.0, repeated. v1.0.0 stays as published in
[results/](../README.md); this folder has the same layout. The interpretation is in
[docs/results.md](../../docs/results.md#series-2-after-the-fix) and
[docs/failure-analysis.md](../../docs/failure-analysis.md#series-2-the-fix-before-and-after).

These results were produced by the code at tag `v1.1.0`. The report check works with the
current code too; rerunning the episodes needs `git checkout v1.1.0`, because later code changes
the source hash and the runner refuses the frozen manifests.

**What changed** (tag `v1.1.0`, source hash `8b8d229c…`):

- **Settings reset.** Before every Markor episode, the worker removes the extension Markor's
  new-file dialog remembers (`pref_key__new_file_dialog_lastused_extension` in
  `shared_prefs/app.xml`). It records the removed value in the attempt's `result.json` as
  `app_settings_reset`. In v1.0.0 a dotless `txt` carried over from one episode to the next.
- **Exact-value rule.** One prompt sentence for both variants: type values exactly as the goal
  gives them, including punctuation, e.g. `.txt` with its leading dot.

Both changes were applied together, so the improvement cannot be attributed to either one alone.

Besides these two, the code since v1.0.0 adds the confirmation phase (seeds 301–303) and the
Windows file-retry fix (commit `b622aa0`: retries in the supervisor's file handling). Neither
changes what the agent does.

## Results

Verifier PASS out of 3 per task and variant, from [final/summary.md](final/summary.md) and
[confirmation/summary.md](confirmation/summary.md):

| Part | Task | `baseline` | `evidence_state` |
| --- | --- | --- | --- |
| Final cases (seeds 201–203) | `ContactsAddContact` | 3/3 | 3/3 |
| | `MarkorCreateNote` | 3/3 | 2/3, 1 FAIL |
| | `MarkorCreateNoteAndSms` | **3/3** | **3/3** |
| Confirmation (seeds 301–303) | `MarkorCreateNoteAndSms` | **3/3** | **3/3** |

On the same 18 cases, v1.0.0 scored 12 PASS and 6 PARTIAL: every composite episode got 0.5.
The one series-2 failure (`MarkorCreateNote` 201, `evidence_state`) declared the note done
before saving it.

No difference between the variants is shown: `baseline` passed 9 of 9 of the final cases and
`evidence_state` 8 of 9, and both passed 3 of 3 in the confirmation. Three cases per cell cannot
show a difference either way. A PASS is the official verifier's check, which compares note and
SMS texts approximately (see the [vocabulary](../../docs/evaluation.md#vocabulary)).

## Start here

| File | What it is |
| --- | --- |
| [final/](final/summary.md) | `gui-agent report` of the 18 final cases: [summary](final/summary.md), [run log](final/run-log.md), [annotations](final/annotations.csv), index |
| [confirmation/](confirmation/summary.md) | The same for the 6 confirmation episodes: [summary](confirmation/summary.md), [run log](confirmation/run-log.md), [annotations](confirmation/annotations.csv), index |
| [episodes/](episodes/README.md) | **One page per episode:** goal, outcome, video, every screen the model saw, every step |
| [usage.md](usage.md) | Model requests, tokens, cost and request latency |
| [raw/](raw/) | The original run files, unchanged (layout as in [results/README.md](../README.md)) |

Videos and full-size screenshots are assets of the
[v1.1.0 release](https://github.com/felixapel/agentic-ai-group-project/releases/tag/v1.1.0):
`series2-<phase>-<task>-<seed>-<variant>.webm` and `…-screens.zip`, with `SHA256SUMS`. The
prefix keeps them apart from the v1.0.0 files of the same cases.

## How runs were counted

| | |
| --- | --- |
| Frozen inputs | [`data/series2_final_inputs.json`](../../data/series2_final_inputs.json), SHA-256 `44429ae650f8f52ea0fd681cbd29fd10bcfbb005230970dff1c2f6dd438bf4de`: the v1.0.0 cases with identical parameter hashes, seeds, pair order and configuration. [`data/series2_confirmation_inputs.json`](../../data/series2_confirmation_inputs.json), SHA-256 `23eb82d4631fc6532c011b48f8ce23f1230e5a865e801e5bf75d4d451982b1bc`. Both committed before the first series-2 episode. |
| Source hash | `8b8d229cd75569713d30f0da2fabb804bd01da789bb8505b3d2f64eba1e5d818`, equal to both manifests' |
| Final cases | collection `e4eb44fe…`, 8 Oct 2026, 06:11–06:42 CEST: 18 started, 18 evaluated |
| Confirmation | collection `5b32b52e…`, 06:44–07:00 CEST: 6 started, 6 evaluated |
| Re-runs | none. A first confirmation launch at 06:42 was refused by the runner before any attempt started: the command did not name the task the manifest was frozen with. |
| Model identity | 273 of 273 requests returned `claude-haiku-5-5` (`identity_match: exact`) |
| Cost | $0.29 for the final cases, $0.17 for the confirmation, at list price ([usage.md](usage.md)) |

The first started attempt of each frozen case and variant counts, as in v1.0.0. The class of
the one failure, `false_done`, is recorded in [final/annotations.csv](final/annotations.csv)
(PR #40).

## Regenerate these files

With the run directories on the host that ran them (`runs/` is not in git):

```bash
gui-agent report runs/series2-final/e4eb44fe099642b7888ed59b44ebd81b --output-dir results/series2/final
gui-agent report runs/series2-confirmation/5b32b52e28934c19936704c790aaf9cf \
  --output-dir results/series2/confirmation
python scripts/episode_pages.py \
  --report results/series2/final/index.json results/series2/confirmation/index.json \
  --runs runs/series2-final runs/series2-confirmation --out results/series2 --series series2 \
  --intro results/series2/episodes-intro.md \
  --release-url https://github.com/felixapel/agentic-ai-group-project/releases/download/v1.1.0 \
  --price claude-haiku-5-5 0.10 0.50 --stage-release dist/
```
