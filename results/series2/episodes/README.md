# Episodes · series2

One page per counted episode: outcome, goal, video, every screen the model saw, and each step.

## How to read the table

- **Verifier** is AndroidWorld's official check of the task, run after the episode; the agent never sees it. PASS (1): the task is done. FAIL (0): it is not.
- **PARTIAL (0.5)** occurs only in `MarkorCreateNoteAndSms`. AndroidWorld scores that task as the mean of its note check and its SMS check, so exactly one of the two passed.
- **Agent claimed done** is what the agent reported at the end. `yes` next to PARTIAL or FAIL means it believed it had finished when it had not.
- The [failure analysis](../../../docs/failure-analysis.md) explains every episode that did not pass.

<!-- Added to episodes/README.md by scripts/episode_pages.py --intro; links are relative to that file. -->
## What changed since v1.0.0

The same 18 final cases as v1.0.0, with identical task parameters, after two changes: Markor's
remembered extension is removed before every Markor episode, and the prompt asks for values typed
exactly. Six more composite episodes ran on new seeds 301–303. Every composite episode passes. The
one FAIL, `MarkorCreateNote` seed 201 `evidence_state`, reported done before the note was saved.
v1.0.0 pages: [episodes](../../episodes/README.md). Details:
[failure analysis](../../../docs/failure-analysis.md#series-2-the-fix-before-and-after).

## Final · claude-haiku-5-5 (18 episodes)

17 PASS · 0 PARTIAL · 1 FAIL

| Task | Seed | Variant | Verifier | Agent claimed done | Steps | Time | Page |
| --- | --- | --- | --- | --- | --- | --- | --- |
| `ContactsAddContact` | 201 | baseline | PASS (1) | yes | 7 | 41 s | [open](final/ContactsAddContact-201-baseline.md) |
| `ContactsAddContact` | 201 | evidence_state | PASS (1) | yes | 8 | 64 s | [open](final/ContactsAddContact-201-evidence_state.md) |
| `ContactsAddContact` | 202 | baseline | PASS (1) | yes | 8 | 45 s | [open](final/ContactsAddContact-202-baseline.md) |
| `ContactsAddContact` | 202 | evidence_state | PASS (1) | yes | 7 | 53 s | [open](final/ContactsAddContact-202-evidence_state.md) |
| `ContactsAddContact` | 203 | baseline | PASS (1) | yes | 7 | 41 s | [open](final/ContactsAddContact-203-baseline.md) |
| `ContactsAddContact` | 203 | evidence_state | PASS (1) | yes | 7 | 56 s | [open](final/ContactsAddContact-203-evidence_state.md) |
| `MarkorCreateNote` | 201 | baseline | PASS (1) | yes | 9 | 52 s | [open](final/MarkorCreateNote-201-baseline.md) |
| `MarkorCreateNote` | 201 | evidence_state | FAIL (0) | yes | 7 | 65 s | [open](final/MarkorCreateNote-201-evidence_state.md) |
| `MarkorCreateNote` | 202 | baseline | PASS (1) | yes | 7 | 44 s | [open](final/MarkorCreateNote-202-baseline.md) |
| `MarkorCreateNote` | 202 | evidence_state | PASS (1) | yes | 8 | 76 s | [open](final/MarkorCreateNote-202-evidence_state.md) |
| `MarkorCreateNote` | 203 | baseline | PASS (1) | yes | 8 | 50 s | [open](final/MarkorCreateNote-203-baseline.md) |
| `MarkorCreateNote` | 203 | evidence_state | PASS (1) | yes | 7 | 66 s | [open](final/MarkorCreateNote-203-evidence_state.md) |
| `MarkorCreateNoteAndSms` | 201 | baseline | PASS (1) | yes | 15 | 104 s | [open](final/MarkorCreateNoteAndSms-201-baseline.md) |
| `MarkorCreateNoteAndSms` | 201 | evidence_state | PASS (1) | yes | 15 | 155 s | [open](final/MarkorCreateNoteAndSms-201-evidence_state.md) |
| `MarkorCreateNoteAndSms` | 202 | baseline | PASS (1) | yes | 15 | 100 s | [open](final/MarkorCreateNoteAndSms-202-baseline.md) |
| `MarkorCreateNoteAndSms` | 202 | evidence_state | PASS (1) | yes | 15 | 146 s | [open](final/MarkorCreateNoteAndSms-202-evidence_state.md) |
| `MarkorCreateNoteAndSms` | 203 | baseline | PASS (1) | yes | 16 | 102 s | [open](final/MarkorCreateNoteAndSms-203-baseline.md) |
| `MarkorCreateNoteAndSms` | 203 | evidence_state | PASS (1) | yes | 15 | 151 s | [open](final/MarkorCreateNoteAndSms-203-evidence_state.md) |

## Confirmation · claude-haiku-5-5 (6 episodes)

6 PASS · 0 PARTIAL · 0 FAIL

| Task | Seed | Variant | Verifier | Agent claimed done | Steps | Time | Page |
| --- | --- | --- | --- | --- | --- | --- | --- |
| `MarkorCreateNoteAndSms` | 301 | baseline | PASS (1) | yes | 15 | 95 s | [open](confirmation/MarkorCreateNoteAndSms-301-baseline.md) |
| `MarkorCreateNoteAndSms` | 301 | evidence_state | PASS (1) | yes | 13 | 128 s | [open](confirmation/MarkorCreateNoteAndSms-301-evidence_state.md) |
| `MarkorCreateNoteAndSms` | 302 | baseline | PASS (1) | yes | 15 | 92 s | [open](confirmation/MarkorCreateNoteAndSms-302-baseline.md) |
| `MarkorCreateNoteAndSms` | 302 | evidence_state | PASS (1) | yes | 16 | 188 s | [open](confirmation/MarkorCreateNoteAndSms-302-evidence_state.md) |
| `MarkorCreateNoteAndSms` | 303 | baseline | PASS (1) | yes | 16 | 99 s | [open](confirmation/MarkorCreateNoteAndSms-303-baseline.md) |
| `MarkorCreateNoteAndSms` | 303 | evidence_state | PASS (1) | yes | 17 | 168 s | [open](confirmation/MarkorCreateNoteAndSms-303-evidence_state.md) |
