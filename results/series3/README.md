# Series 3 on the reference Linux host

Status: **run on 8–9 Oct 2026; 24 started, 24 evaluated, 24 PASS.** The sections "What is
measured", "Frozen protocol", "Host" and "Smoke check" were committed with the manifests before
the first counted attempt (commit `c7a8359`, tag `v1.4.0`) and are unchanged; the results follow
below them.

## What is measured

Series 3 runs the series-2 cases again with the code merged in #51 (Emmanuel Gyabaah's agent
memory and completion gate, #49, with the final-review fixes). It measures rerun behaviour on
known cases, not generalisation to new ones: **neither seed set is unseen.** Seeds 201–203 are
the v1.0.0 and series-2 cases, and 301–303, held out for series 2, have since been examined and
rerun during development. The CLI phase name `confirmation` does not restore that status.

Both variants changed against `v1.1.0`, so this `baseline` is not the old baseline:

| Change | `baseline` | `evidence_state` |
| --- | --- | --- |
| Append-only transcript with the model's own answers (replaces the 12-step history) | yes | yes |
| Progress list kept by the harness | yes | yes |
| `complete` may rest on an earlier screen nothing since contradicts (was: the current observation) | yes | yes |
| Prompt-cache marks (Anthropic), stable schema | yes | yes |
| Open issues from `not_met` verdicts; completion gate (checklist of the goal's values on current, cited elements; final app in front when known); override after 2 refusals | no | yes |

A difference between series 2 and series 3 is a version difference with several changes at
once; it cannot be credited to one of them.

## Frozen protocol

| | |
| --- | --- |
| Code | tag `v1.4.0` (the commit that adds this file and the manifests; the code is that of #51, `c5ebd97`), source hash `2162a4921d77881bfdf9028c54542b774c953d5a129b112cc7ea5293b9ce9335` |
| Manifests | [`data/series3_final_inputs.json`](../../data/series3_final_inputs.json), SHA-256 `a49654d2ed84a83685a6aaa6df7b6571cc67aa5fc57f5b5e9187832f4ba346a0`; [`data/series3_confirmation_inputs.json`](../../data/series3_confirmation_inputs.json), SHA-256 `6c29f2b79035fc37930ba3c78d843342a382f2a32fa4dd6e0a324bf50535cc54`. Written with `gui-agent freeze` |
| Same cases as series 2 | checked programmatically against `data/series2_*_inputs.json`: identical case IDs, task parameters, parameter hashes, seeds, variants, pair order and configuration; only the source hash differs |
| Episodes | 18 final (3 tasks × seeds 201–203 × 2 variants) in the manifest's row order, then 6 confirmation (`MarkorCreateNoteAndSms`, seeds 301–303 × 2 variants): 24 |
| Model | Anthropic `claude-haiku-5-5`, effort `high`, `json_schema`, screenshots on, no temperature, no fallback model |
| Budgets | 80 steps, 80 model requests, 60 UI actions, 8,192 output tokens |
| Timeouts | request 60 s, observation 10 s, execution 15 s, request margin 15 s, policy watchdog 900 s, attempt watchdog 1,500 s |
| AndroidWorld | `2dfc5ca3dc590efe9c72ce768f2b04182f2f75c7` |
| Counting | one attempt at a time; the first started attempt of each case and variant counts; every started attempt is kept; no retries, no tuning, no change to prompts, validators, settings, app reset or budgets during the batch. An infrastructure doubt stops the batch until it is reconciled |

## Host

| | |
| --- | --- |
| Machine | Linux x86-64 with KVM (CachyOS), the host of the published series |
| Emulator | 37.2.12.0; AVD `AgenticTum_Disposable` (`pixel_6`), `android-33;google_apis;x86_64`, build `TE1A.240213.009` |
| Apps | Contacts 4.1.17.505591926, Markor 2.10.9, Simple SMS Messenger 5.19.3 |
| Animations | not changed (window and transition scale 1.0, animator default), as in the published Linux series; the Mac replication turned them off |
| gRPC logging | default (`GRPC_VERBOSITY` unset), as in the published Linux series |
| Checks before the run | `gui-agent doctor --live`: AndroidWorld revision, adb, emulator `emulator-5554` running the named AVD, root, task apps, console recording, KVM, the key variable set (its value never shown); no emulator lock held, none quarantined |

## Smoke check (development, never counted)

One development episode per task and variant (seed 101), on the merged code (`c5ebd97`, the same
source hash), 8 Oct 2026 23:34–23:44 CEST, collection `89f370ec…` under `runs/series3-smoke`
(not published). Its purpose was to show that the new code runs end to end on this host: 6 of 6
PASS, every request returned `claude-haiku-5-5`, the foreground package was recorded on every
step, the gate passed all 3 `evidence_state` claims and refused none, Anthropic reported cache
reads, and all recordings were collected. Two ordinary agent errors (a stale coordinate tap, an
answer without evidence indices) cost one error slot each. Nothing was changed after it. These
episodes are development data and never enter the series-3 tables.

## Results

Verifier PASS out of 3 per task and variant, from [final/summary.md](final/summary.md) and
[confirmation/summary.md](confirmation/summary.md):

| Part | Task | `baseline` | `evidence_state` |
| --- | --- | --- | --- |
| Final cases (seeds 201–203) | `ContactsAddContact` | 3/3 | 3/3 |
| | `MarkorCreateNote` | 3/3 | 3/3 |
| | `MarkorCreateNoteAndSms` | 3/3 | 3/3 |
| Confirmation (seeds 301–303) | `MarkorCreateNoteAndSms` | 3/3 | 3/3 |

**Against series 2, row by row** (same case, seed and variant; 24 rows): 23 outcomes are the same,
and one changed. `MarkorCreateNote` 201 `evidence_state` declared done before saving in series 2
(FAIL). In series 3 it tapped Save at step 7 and claimed done at step 8 (PASS). Series 2 had 23
of 24, series 3 has 24 of 24.

| | Series 2 (`v1.1.0`) | Series 3 (`v1.4.0`) |
| --- | --- | --- |
| PASS, all 24 | 23 | 24 |
| `baseline` / `evidence_state` | 12 / 11 of 12 | 12 / 12 of 12 |
| Composite task, median steps (`baseline` / `evidence_state`) | 15 / 15 | 14 / 13.5 |
| Composite episodes that sent the SMS more than once | 0 | 0 |
| Model requests | 273 | 263, all returned `claude-haiku-5-5` |
| Cost, every input token at list price | $0.46 | $0.50 |
| Cost with Anthropic's cache prices | $0.46 (no cache) | $0.34 |

**The completion gate** checked all 12 `evidence_state` claims and passed them: none refused, none
overridden. The gate refused no completion claim, so this run does not show what it adds. The
improved episode above passed the gate, but so would its series-2 failure have (the gate checks
shown values, not saved ones; [architecture](../../docs/architecture.md#policy-variants-policypy)).
Its checklist cited the file name in two halves, the stem from the editor title and `.txt` from
the new-file dialog, which is how the final review's stricter rule expects it.

**Run facts.** Final batch 23:47–00:15 CEST (collection `0306b684…`), confirmation 00:17–00:31
CEST (`e07c7619…`). 263 steps, 263 model requests. The foreground package was read on every
step; the lookup never failed. 11 recorded agent errors, none of which ended an episode:

- `baseline`: 4 `input_text` actions without an element index, and 2 coordinate taps refused as
  stale.
- `evidence_state`: 4 answers without evidence indices, and 1 action refused because the screen
  changed.

No lock was quarantined and no attempt was aborted.

**Cost and caching** ([usage-cache.md](usage-cache.md), from the traces): 4.26M input tokens, of
which 1.82M (43%) were cache reads and 0.27M cache writes, plus 0.15M output tokens. Series 3
sends more input than series 2 (4.26M against 3.92M), because every request replays the
transcript. With cache prices it costs about a quarter less than series 2 at list price ($0.34
against $0.46). These are estimates from the recorded usage, not an invoice.

### What this does and does not establish

- **It does establish** that the merged code ran the 24 frozen cases on the reference host
  without an infrastructure stop, with every outcome a verifier PASS and every request from the
  pinned model.
- **It does not establish** that the new code is better. Series 2 already passed 23 of 24, and one
  changed outcome at one episode per cell is within run-to-run variation. Several changes reach
  both variants at once (transcript, progress list, `complete` wording, caching), so no outcome
  can be credited to one of them.
- **It does not establish** that `evidence_state` beats `baseline`: 12 of 12 each.
- **It does not establish** what the gate adds: it refused nothing.
- **It does not establish** generalisation: both seed sets are known cases.
- **It does not establish** anything about the Mac. Its replication used older code (`c694641`),
  and its numbers stay separate ([mac-replication](../../docs/mac-replication.md)).
- **Human review is pending.** The failure classes are empty because nothing failed. No video
  has been watched in full yet; that remains a team task
  ([CONTRIBUTING](../../CONTRIBUTING.md#reviewing-a-run-video)).

## Start here

| File | What it is |
| --- | --- |
| [final/](final/summary.md) | `gui-agent report` of the 18 final cases: [summary](final/summary.md), [run log](final/run-log.md), [annotations](final/annotations.csv), index |
| [confirmation/](confirmation/summary.md) | The same for the 6 composite episodes on seeds 301–303 |
| [episodes/](episodes/README.md) | One page per episode: goal, outcome, video, every screen the model saw, every step |
| [usage.md](usage.md) | Model requests, tokens, list-price cost and request latency per task and variant |
| [usage-cache.md](usage-cache.md) | Fresh input, cache writes and reads, both cost estimates, gate decisions |
| [raw/](raw) | The collections' inputs, ledgers and results, and every counted attempt's `result.json` and `trace.jsonl` |

Videos and full-size screenshots are assets of the
[v1.4.1 release](https://github.com/felixapel/agentic-ai-group-project/releases/tag/v1.4.1):
`series3-<phase>-<task>-<seed>-<variant>.webm` and `…-screens.zip`, with `SHA256SUMS`.

## Regenerate these files

With the run directories on the host that ran them (`runs/` is not in git):

```bash
gui-agent report runs/series3-final/0306b684c84144ccbd9214be4c15e260 --output-dir results/series3/final
gui-agent report runs/series3-confirmation/e07c7619f8c04da19d46dbd2dc84085b \
  --output-dir results/series3/confirmation
python scripts/episode_pages.py \
  --report results/series3/final/index.json results/series3/confirmation/index.json \
  --runs runs/series3-final runs/series3-confirmation --out results/series3 --series series3 \
  --intro results/series3/episodes-intro.md \
  --release-url https://github.com/felixapel/agentic-ai-group-project/releases/download/v1.4.1 \
  --price claude-haiku-5-5 0.10 0.50 --stage-release dist/
```

The reports can be checked offline from `raw/` (copy the set's `annotations.csv` into the output
directory first, as in [results/README.md](../README.md)).

## Commands

```bash
gui-agent run --phase final --manifest data/series3_final_inputs.json \
  --provider anthropic --model claude-haiku-5-5 --reasoning-effort high \
  --emulator-only --allow-task-data-reset --output-dir runs/series3-final
gui-agent run --phase confirmation --tasks MarkorCreateNoteAndSms \
  --manifest data/series3_confirmation_inputs.json \
  --provider anthropic --model claude-haiku-5-5 --reasoning-effort high \
  --emulator-only --allow-task-data-reset --output-dir runs/series3-confirmation
```
