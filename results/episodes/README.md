# Episodes

One page per counted episode: outcome, goal, video, every screen the model saw, and each step.

## Final · claude-haiku-5-5 (18 episodes)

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

| Task | Seed | Variant | Verifier | Agent claimed done | Steps | Time | Page |
| --- | --- | --- | --- | --- | --- | --- | --- |
| `ContactsAddContact` | 101 | baseline | PASS (1) | yes | 9 | 51 s | [open](development/ContactsAddContact-101-baseline.md) |
| `ContactsAddContact` | 101 | evidence_state | PASS (1) | yes | 7 | 63 s | [open](development/ContactsAddContact-101-evidence_state.md) |
| `MarkorCreateNote` | 101 | baseline | PASS (1) | yes | 8 | 46 s | [open](development/MarkorCreateNote-101-baseline.md) |
| `MarkorCreateNote` | 101 | evidence_state | FAIL (0) | yes | 6 | 58 s | [open](development/MarkorCreateNote-101-evidence_state.md) |
| `MarkorCreateNoteAndSms` | 101 | baseline | PASS (1) | yes | 13 | 84 s | [open](development/MarkorCreateNoteAndSms-101-baseline.md) |
| `MarkorCreateNoteAndSms` | 101 | evidence_state | PASS (1) | yes | 14 | 147 s | [open](development/MarkorCreateNoteAndSms-101-evidence_state.md) |

## Development · qwen3.8-27b (4 episodes)

| Run | Task | Seed | Variant | Verifier | Agent claimed done | Steps | Time | Page |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| qwen-run4 | `MarkorCreateNote` | 101 | baseline | FAIL (0) | no | 14 | 188 s | [open](development/qwen-run4-MarkorCreateNote-101-baseline.md) |
| qwen-run5 | `MarkorCreateNoteAndSms` | 102 | baseline | FAIL (0) | no | 9 | 103 s | [open](development/qwen-run5-MarkorCreateNoteAndSms-102-baseline.md) |
| qwen-run6 | `MarkorCreateNote` | 101 | baseline | PASS (1) | yes | 7 | 95 s | [open](development/qwen-run6-MarkorCreateNote-101-baseline.md) |
| qwen-run7 | `MarkorCreateNoteAndSms` | 102 | baseline | PASS (1) | yes | 14 | 235 s | [open](development/qwen-run7-MarkorCreateNoteAndSms-102-baseline.md) |
