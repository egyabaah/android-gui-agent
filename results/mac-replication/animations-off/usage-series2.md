# Model usage and cost · mac-replication-2-series2

Per counted episode group: model requests and their wall time come from each step of `trace.jsonl`; tokens come from `gui-agent report`. Cost is tokens × list price per million input / output tokens (`claude-haiku-5-5` $0.10 / $0.50); thinking tokens are billed as output. Local models are not priced.

| Phase | Model | Task | Variant | Episodes | Model requests | Tokens in | Tokens out | Cost (USD) | Median request (s) | Slowest request (s) |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| final | claude-haiku-5-5 | `ContactsAddContact` | baseline | 3 | 21 | 230,209 | 1,951 | $0.0240 | 1.9 | 2.5 |
| final | claude-haiku-5-5 | `ContactsAddContact` | evidence_state | 3 | 22 | 265,601 | 10,879 | $0.0320 | 4.9 | 7.2 |
| final | claude-haiku-5-5 | `MarkorCreateNote` | baseline | 3 | 22 | 274,175 | 4,236 | $0.0295 | 2.1 | 3.5 |
| final | claude-haiku-5-5 | `MarkorCreateNote` | evidence_state | 3 | 23 | 295,963 | 13,320 | $0.0363 | 5.7 | 60.1 |
| final | claude-haiku-5-5 | `MarkorCreateNoteAndSms` | baseline | 3 | 38 | 494,705 | 8,806 | $0.0539 | 2.5 | 3.5 |
| final | claude-haiku-5-5 | `MarkorCreateNoteAndSms` | evidence_state | 3 | 36 | 522,774 | 27,588 | $0.0661 | 6.4 | 17.1 |
| confirmation | claude-haiku-5-5 | `MarkorCreateNoteAndSms` | baseline | 3 | 40 | 579,215 | 9,175 | $0.0625 | 2.4 | 4.1 |
| confirmation | claude-haiku-5-5 | `MarkorCreateNoteAndSms` | evidence_state | 3 | 41 | 639,370 | 31,343 | $0.0796 | 6.1 | 9.8 |
| **final total** | claude-haiku-5-5 |  | baseline | 9 | 81 | 999,089 | 14,993 | $0.1074 | 2.2 | 3.5 |
| **final total** | claude-haiku-5-5 |  | evidence_state | 9 | 81 | 1,084,338 | 51,787 | $0.1343 | 5.5 | 60.1 |
| **final total** | claude-haiku-5-5 |  |  | 18 | 162 | 2,083,427 | 66,780 | $0.2417 | 3.3 | 60.1 |
| **confirmation total** | claude-haiku-5-5 |  | baseline | 3 | 40 | 579,215 | 9,175 | $0.0625 | 2.4 | 4.1 |
| **confirmation total** | claude-haiku-5-5 |  | evidence_state | 3 | 41 | 639,370 | 31,343 | $0.0796 | 6.1 | 9.8 |
| **confirmation total** | claude-haiku-5-5 |  |  | 6 | 81 | 1,218,585 | 40,518 | $0.1421 | 3.9 | 9.8 |

Per request:

| Phase | Model | Median input tokens | Largest input tokens | Thinking share of output tokens |
| --- | --- | --- | --- | --- |
| final | claude-haiku-5-5 | 13,665 | 22,368 | 57% |
| confirmation | claude-haiku-5-5 | 14,838 | 22,777 | 63% |
