# Episodes · series3

One page per counted episode: outcome, goal, video, every screen the model saw, and each step.

## How to read the table

- **Verifier** is AndroidWorld's official check of the task, run after the episode; the agent never sees it. PASS (1): the task is done. FAIL (0): it is not.
- **PARTIAL (0.5)** occurs only in `MarkorCreateNoteAndSms`. AndroidWorld scores that task as the mean of its note check and its SMS check, so exactly one of the two passed.
- **Agent claimed done** is what the agent reported at the end. `yes` next to PARTIAL or FAIL means it believed it had finished when it had not.
- The [failure analysis](../../../docs/failure-analysis.md) explains every episode that did not pass.

<!-- Added to episodes/README.md by scripts/episode_pages.py --intro; links are relative to that file. -->
## What changed since series 2

The same 24 cases as series 2 (identical task parameters), run with the code of tag `v1.4.0`:
the model now sees its own earlier answers (an append-only transcript), the harness keeps its
progress notes, and `complete` may rest on an earlier screen that nothing since contradicts.
`evidence_state` also gets open issues and a completion gate checked in code. All 24 episodes
passed. Against series 2 one outcome changed: `MarkorCreateNote` 201 `evidence_state`, which
declared done before saving in series 2, saved first and passed. The gate checked 12 claims and
refused none. Series-2 pages: [episodes](../../series2/episodes/README.md). Protocol and
limits: [series 3](../README.md).

## Final · claude-haiku-5-5 (18 episodes)

18 PASS · 0 PARTIAL · 0 FAIL

| Task | Seed | Variant | Verifier | Agent claimed done | Steps | Time | Page |
| --- | --- | --- | --- | --- | --- | --- | --- |
| `ContactsAddContact` | 201 | baseline | PASS (1) | yes | 7 | 35 s | [open](final/ContactsAddContact-201-baseline.md) |
| `ContactsAddContact` | 201 | evidence_state | PASS (1) | yes | 7 | 53 s | [open](final/ContactsAddContact-201-evidence_state.md) |
| `ContactsAddContact` | 202 | baseline | PASS (1) | yes | 8 | 43 s | [open](final/ContactsAddContact-202-baseline.md) |
| `ContactsAddContact` | 202 | evidence_state | PASS (1) | yes | 7 | 53 s | [open](final/ContactsAddContact-202-evidence_state.md) |
| `ContactsAddContact` | 203 | baseline | PASS (1) | yes | 8 | 44 s | [open](final/ContactsAddContact-203-baseline.md) |
| `ContactsAddContact` | 203 | evidence_state | PASS (1) | yes | 8 | 60 s | [open](final/ContactsAddContact-203-evidence_state.md) |
| `MarkorCreateNote` | 201 | baseline | PASS (1) | yes | 9 | 49 s | [open](final/MarkorCreateNote-201-baseline.md) |
| `MarkorCreateNote` | 201 | evidence_state | PASS (1) | yes | 8 | 64 s | [open](final/MarkorCreateNote-201-evidence_state.md) |
| `MarkorCreateNote` | 202 | baseline | PASS (1) | yes | 7 | 38 s | [open](final/MarkorCreateNote-202-baseline.md) |
| `MarkorCreateNote` | 202 | evidence_state | PASS (1) | yes | 8 | 67 s | [open](final/MarkorCreateNote-202-evidence_state.md) |
| `MarkorCreateNote` | 203 | baseline | PASS (1) | yes | 8 | 46 s | [open](final/MarkorCreateNote-203-baseline.md) |
| `MarkorCreateNote` | 203 | evidence_state | PASS (1) | yes | 8 | 72 s | [open](final/MarkorCreateNote-203-evidence_state.md) |
| `MarkorCreateNoteAndSms` | 201 | baseline | PASS (1) | yes | 14 | 98 s | [open](final/MarkorCreateNoteAndSms-201-baseline.md) |
| `MarkorCreateNoteAndSms` | 201 | evidence_state | PASS (1) | yes | 15 | 122 s | [open](final/MarkorCreateNoteAndSms-201-evidence_state.md) |
| `MarkorCreateNoteAndSms` | 202 | baseline | PASS (1) | yes | 14 | 83 s | [open](final/MarkorCreateNoteAndSms-202-baseline.md) |
| `MarkorCreateNoteAndSms` | 202 | evidence_state | PASS (1) | yes | 13 | 107 s | [open](final/MarkorCreateNoteAndSms-202-evidence_state.md) |
| `MarkorCreateNoteAndSms` | 203 | baseline | PASS (1) | yes | 14 | 85 s | [open](final/MarkorCreateNoteAndSms-203-baseline.md) |
| `MarkorCreateNoteAndSms` | 203 | evidence_state | PASS (1) | yes | 13 | 117 s | [open](final/MarkorCreateNoteAndSms-203-evidence_state.md) |

## Confirmation · claude-haiku-5-5 (6 episodes)

6 PASS · 0 PARTIAL · 0 FAIL

| Task | Seed | Variant | Verifier | Agent claimed done | Steps | Time | Page |
| --- | --- | --- | --- | --- | --- | --- | --- |
| `MarkorCreateNoteAndSms` | 301 | baseline | PASS (1) | yes | 14 | 87 s | [open](confirmation/MarkorCreateNoteAndSms-301-baseline.md) |
| `MarkorCreateNoteAndSms` | 301 | evidence_state | PASS (1) | yes | 13 | 139 s | [open](confirmation/MarkorCreateNoteAndSms-301-evidence_state.md) |
| `MarkorCreateNoteAndSms` | 302 | baseline | PASS (1) | yes | 16 | 92 s | [open](confirmation/MarkorCreateNoteAndSms-302-baseline.md) |
| `MarkorCreateNoteAndSms` | 302 | evidence_state | PASS (1) | yes | 14 | 120 s | [open](confirmation/MarkorCreateNoteAndSms-302-evidence_state.md) |
| `MarkorCreateNoteAndSms` | 303 | baseline | PASS (1) | yes | 14 | 90 s | [open](confirmation/MarkorCreateNoteAndSms-303-baseline.md) |
| `MarkorCreateNoteAndSms` | 303 | evidence_state | PASS (1) | yes | 16 | 149 s | [open](confirmation/MarkorCreateNoteAndSms-303-evidence_state.md) |
