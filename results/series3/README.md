# Series 3 on the reference Linux host

Status: **protocol frozen, not yet run.** This file was committed with the manifests before the
first counted attempt; the results are added after the run, without changing the protocol below.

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
