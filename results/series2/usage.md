# Model usage and cost · series2

Per counted episode group: model requests and their wall time come from each step of `trace.jsonl`; tokens come from `gui-agent report`. Cost is tokens × list price per million input / output tokens (`claude-haiku-5-5` $0.10 / $0.50); thinking tokens are billed as output. Local models are not priced.

| Phase | Model | Task | Variant | Episodes | Model requests | Tokens in | Tokens out | Cost (USD) | Median request (s) | Slowest request (s) |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| final | claude-haiku-5-5 | `ContactsAddContact` | baseline | 3 | 22 | 250,484 | 2,530 | $0.0263 | 2.2 | 3.6 |
| final | claude-haiku-5-5 | `ContactsAddContact` | evidence_state | 3 | 22 | 259,629 | 10,873 | $0.0314 | 4.6 | 7.4 |
| final | claude-haiku-5-5 | `MarkorCreateNote` | baseline | 3 | 24 | 293,598 | 5,549 | $0.0321 | 2.7 | 6.1 |
| final | claude-haiku-5-5 | `MarkorCreateNote` | evidence_state | 3 | 22 | 282,005 | 15,484 | $0.0359 | 6.1 | 9.8 |
| final | claude-haiku-5-5 | `MarkorCreateNoteAndSms` | baseline | 3 | 46 | 694,166 | 11,566 | $0.0752 | 2.9 | 5.1 |
| final | claude-haiku-5-5 | `MarkorCreateNoteAndSms` | evidence_state | 3 | 45 | 733,509 | 35,441 | $0.0911 | 6.5 | 9.8 |
| confirmation | claude-haiku-5-5 | `MarkorCreateNoteAndSms` | baseline | 3 | 46 | 684,596 | 10,822 | $0.0739 | 2.6 | 5.1 |
| confirmation | claude-haiku-5-5 | `MarkorCreateNoteAndSms` | evidence_state | 3 | 46 | 726,066 | 38,185 | $0.0917 | 6.6 | 35.7 |
| **final total** | claude-haiku-5-5 |  | baseline | 9 | 92 | 1,238,248 | 19,645 | $0.1336 | 2.7 | 6.1 |
| **final total** | claude-haiku-5-5 |  | evidence_state | 9 | 89 | 1,275,143 | 61,798 | $0.1584 | 5.9 | 9.8 |
| **final total** | claude-haiku-5-5 |  |  | 18 | 181 | 2,513,391 | 81,443 | $0.2921 | 3.8 | 9.8 |
| **confirmation total** | claude-haiku-5-5 |  | baseline | 3 | 46 | 684,596 | 10,822 | $0.0739 | 2.6 | 5.1 |
| **confirmation total** | claude-haiku-5-5 |  | evidence_state | 3 | 46 | 726,066 | 38,185 | $0.0917 | 6.6 | 35.7 |
| **confirmation total** | claude-haiku-5-5 |  |  | 6 | 92 | 1,410,662 | 49,007 | $0.1656 | 3.8 | 35.7 |

Per request:

| Phase | Model | Median input tokens | Largest input tokens | Thinking share of output tokens |
| --- | --- | --- | --- | --- |
| final | claude-haiku-5-5 | 14,442 | 22,746 | 60% |
| confirmation | claude-haiku-5-5 | 15,609 | 22,778 | 65% |
