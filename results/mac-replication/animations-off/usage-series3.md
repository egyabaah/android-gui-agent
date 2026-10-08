# Model usage and cost · mac-replication-2-series3

Per counted episode group: model requests and their wall time come from each step of `trace.jsonl`; tokens come from `gui-agent report`. Cost is tokens × list price per million input / output tokens (`claude-haiku-5-5` $0.10 / $0.50); thinking tokens are billed as output. Local models are not priced.

| Phase | Model | Task | Variant | Episodes | Model requests | Tokens in | Tokens out | Cost (USD) | Median request (s) | Slowest request (s) |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| final | claude-haiku-5-5 | `ContactsAddContact` | baseline | 3 | 27 | 324,302 | 4,327 | $0.0346 | 1.9 | 3.5 |
| final | claude-haiku-5-5 | `ContactsAddContact` | evidence_state | 3 | 24 | 315,510 | 18,711 | $0.0409 | 4.1 | 11.5 |
| final | claude-haiku-5-5 | `MarkorCreateNote` | baseline | 3 | 23 | 305,847 | 6,525 | $0.0338 | 2.4 | 4.7 |
| final | claude-haiku-5-5 | `MarkorCreateNote` | evidence_state | 3 | 26 | 421,242 | 24,208 | $0.0542 | 4.5 | 10.2 |
| final | claude-haiku-5-5 | `MarkorCreateNoteAndSms` | baseline | 3 | 41 | 667,389 | 11,688 | $0.0726 | 2.5 | 5.0 |
| final | claude-haiku-5-5 | `MarkorCreateNoteAndSms` | evidence_state | 3 | 42 | 821,741 | 37,342 | $0.1008 | 4.6 | 12.2 |
| confirmation | claude-haiku-5-5 | `MarkorCreateNoteAndSms` | baseline | 3 | 42 | 667,902 | 11,958 | $0.0728 | 2.4 | 4.2 |
| confirmation | claude-haiku-5-5 | `MarkorCreateNoteAndSms` | evidence_state | 3 | 41 | 781,025 | 35,847 | $0.0960 | 4.4 | 13.1 |
| **final total** | claude-haiku-5-5 |  | baseline | 9 | 91 | 1,297,538 | 22,540 | $0.1410 | 2.3 | 5.0 |
| **final total** | claude-haiku-5-5 |  | evidence_state | 9 | 92 | 1,558,493 | 80,261 | $0.1960 | 4.5 | 12.2 |
| **final total** | claude-haiku-5-5 |  |  | 18 | 183 | 2,856,031 | 102,801 | $0.3370 | 3.1 | 12.2 |
| **confirmation total** | claude-haiku-5-5 |  | baseline | 3 | 42 | 667,902 | 11,958 | $0.0728 | 2.4 | 4.2 |
| **confirmation total** | claude-haiku-5-5 |  | evidence_state | 3 | 41 | 781,025 | 35,847 | $0.0960 | 4.4 | 13.1 |
| **confirmation total** | claude-haiku-5-5 |  |  | 6 | 83 | 1,448,927 | 47,805 | $0.1688 | 3.1 | 13.1 |

Per request:

| Phase | Model | Median input tokens | Largest input tokens | Thinking share of output tokens |
| --- | --- | --- | --- | --- |
| final | claude-haiku-5-5 | 16,134 | 31,929 | 61% |
| confirmation | claude-haiku-5-5 | 17,496 | 29,542 | 62% |
