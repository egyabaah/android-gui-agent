# Episodes

One page per counted episode: outcome, goal, video, every screen the model saw, and each step.

## How to read the table

- **Verifier** is AndroidWorld's official check of the task, run after the episode; the agent never sees it. PASS (1): the task is done. FAIL (0): it is not.
- **PARTIAL (0.5)** occurs only in `MarkorCreateNoteAndSms`. AndroidWorld scores that task as the mean of its note check and its SMS check, so exactly one of the two passed.
- **Agent claimed done** is what the agent reported at the end. `yes` next to PARTIAL or FAIL means it believed it had finished when it had not.
- The [failure analysis](../../docs/failure-analysis.md) explains every episode that did not pass.

<!-- Added to episodes/README.md by scripts/episode_pages.py --intro; links are relative to that file. -->
## Why all six composite episodes are PARTIAL

In every `MarkorCreateNoteAndSms` episode below, the SMS reached the right number with the right
text, and the note got the wrong file name. The first one (seed 201, `baseline`) typed `txt`
without its dot into Markor's extension field. Markor remembers that field, and AndroidWorld
resets app data but not app settings, so each later episode found a dotless extension already
there and kept it or typed another one. Details: [failure analysis](../../docs/failure-analysis.md).

**Series 2** re-ran the same 18 cases after two changes made together (the extension reset and
an exact-value prompt rule). All six composite episodes pass there, and so do six more on the
unseen seeds 301–303: [series 2 episodes](../series2/episodes/README.md).

## Final · claude-haiku-5-5 (18 episodes)

12 PASS · 6 PARTIAL · 0 FAIL

| Task | Seed | Variant | Verifier | Agent claimed done | Steps | Time | Page |
| --- | --- | --- | --- | --- | --- | --- | --- |
| `ContactsAddContact` | 201 | baseline | PASS (1) | yes | 7 | 42 s | [open](final/ContactsAddContact-201-baseline.md) |
| `ContactsAddContact` | 201 | evidence_state | PASS (1) | yes | 8 | 65 s | [open](final/ContactsAddContact-201-evidence_state.md) |
| `ContactsAddContact` | 202 | baseline | PASS (1) | yes | 7 | 40 s | [open](final/ContactsAddContact-202-baseline.md) |
| `ContactsAddContact` | 202 | evidence_state | PASS (1) | yes | 8 | 64 s | [open](final/ContactsAddContact-202-evidence_state.md) |
| `ContactsAddContact` | 203 | baseline | PASS (1) | yes | 7 | 41 s | [open](final/ContactsAddContact-203-baseline.md) |
| `ContactsAddContact` | 203 | evidence_state | PASS (1) | yes | 8 | 69 s | [open](final/ContactsAddContact-203-evidence_state.md) |
| `MarkorCreateNote` | 201 | baseline | PASS (1) | yes | 7 | 44 s | [open](final/MarkorCreateNote-201-baseline.md) |
| `MarkorCreateNote` | 201 | evidence_state | PASS (1) | yes | 9 | 82 s | [open](final/MarkorCreateNote-201-evidence_state.md) |
| `MarkorCreateNote` | 202 | baseline | PASS (1) | yes | 8 | 46 s | [open](final/MarkorCreateNote-202-baseline.md) |
| `MarkorCreateNote` | 202 | evidence_state | PASS (1) | yes | 8 | 69 s | [open](final/MarkorCreateNote-202-evidence_state.md) |
| `MarkorCreateNote` | 203 | baseline | PASS (1) | yes | 8 | 46 s | [open](final/MarkorCreateNote-203-baseline.md) |
| `MarkorCreateNote` | 203 | evidence_state | PASS (1) | yes | 8 | 69 s | [open](final/MarkorCreateNote-203-evidence_state.md) |
| `MarkorCreateNoteAndSms` | 201 | baseline | PARTIAL (0.5) | yes | 23 | 184 s | [open](final/MarkorCreateNoteAndSms-201-baseline.md) |
| `MarkorCreateNoteAndSms` | 201 | evidence_state | PARTIAL (0.5) | yes | 31 | 355 s | [open](final/MarkorCreateNoteAndSms-201-evidence_state.md) |
| `MarkorCreateNoteAndSms` | 202 | baseline | PARTIAL (0.5) | yes | 13 | 94 s | [open](final/MarkorCreateNoteAndSms-202-baseline.md) |
| `MarkorCreateNoteAndSms` | 202 | evidence_state | PARTIAL (0.5) | yes | 24 | 286 s | [open](final/MarkorCreateNoteAndSms-202-evidence_state.md) |
| `MarkorCreateNoteAndSms` | 203 | baseline | PARTIAL (0.5) | yes | 15 | 99 s | [open](final/MarkorCreateNoteAndSms-203-baseline.md) |
| `MarkorCreateNoteAndSms` | 203 | evidence_state | PARTIAL (0.5) | yes | 34 | 405 s | [open](final/MarkorCreateNoteAndSms-203-evidence_state.md) |

## Development · claude-haiku-5-5 (6 episodes)

5 PASS · 0 PARTIAL · 1 FAIL

| Task | Seed | Variant | Verifier | Agent claimed done | Steps | Time | Page |
| --- | --- | --- | --- | --- | --- | --- | --- |
| `ContactsAddContact` | 101 | baseline | PASS (1) | yes | 9 | 51 s | [open](development/ContactsAddContact-101-baseline.md) |
| `ContactsAddContact` | 101 | evidence_state | PASS (1) | yes | 7 | 63 s | [open](development/ContactsAddContact-101-evidence_state.md) |
| `MarkorCreateNote` | 101 | baseline | PASS (1) | yes | 8 | 46 s | [open](development/MarkorCreateNote-101-baseline.md) |
| `MarkorCreateNote` | 101 | evidence_state | FAIL (0) | yes | 6 | 58 s | [open](development/MarkorCreateNote-101-evidence_state.md) |
| `MarkorCreateNoteAndSms` | 101 | baseline | PASS (1) | yes | 13 | 84 s | [open](development/MarkorCreateNoteAndSms-101-baseline.md) |
| `MarkorCreateNoteAndSms` | 101 | evidence_state | PASS (1) | yes | 14 | 147 s | [open](development/MarkorCreateNoteAndSms-101-evidence_state.md) |

## Development · qwen3.8-27b (4 episodes)

2 PASS · 0 PARTIAL · 2 FAIL

| Run | Task | Seed | Variant | Verifier | Agent claimed done | Steps | Time | Page |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| qwen-run4 | `MarkorCreateNote` | 101 | baseline | FAIL (0) | no | 14 | 188 s | [open](development/qwen-run4-MarkorCreateNote-101-baseline.md) |
| qwen-run5 | `MarkorCreateNoteAndSms` | 102 | baseline | FAIL (0) | no | 9 | 103 s | [open](development/qwen-run5-MarkorCreateNoteAndSms-102-baseline.md) |
| qwen-run6 | `MarkorCreateNote` | 101 | baseline | PASS (1) | yes | 7 | 95 s | [open](development/qwen-run6-MarkorCreateNote-101-baseline.md) |
| qwen-run7 | `MarkorCreateNoteAndSms` | 102 | baseline | PASS (1) | yes | 14 | 235 s | [open](development/qwen-run7-MarkorCreateNoteAndSms-102-baseline.md) |
