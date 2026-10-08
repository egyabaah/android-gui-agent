# Model usage and cost · mac-replication-series2

Per counted episode group: model requests and their wall time come from each step of `trace.jsonl`; tokens come from `gui-agent report`. Cost is tokens × list price per million input / output tokens (`claude-haiku-5-5` $0.10 / $0.50); thinking tokens are billed as output. Local models are not priced.

| Phase | Model | Task | Variant | Episodes | Model requests | Tokens in | Tokens out | Cost (USD) | Median request (s) | Slowest request (s) |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| final | claude-haiku-5-5 | `ContactsAddContact` | baseline | 3 | 24 | 279,982 | 2,695 | $0.0293 | 2.1 | 3.2 |
| final | claude-haiku-5-5 | `ContactsAddContact` | evidence_state | 3 | 25 | 323,770 | 13,245 | $0.0390 | 5.9 | 27.1 |
| final | claude-haiku-5-5 | `MarkorCreateNote` | baseline | 3 | 22 | 274,600 | 4,087 | $0.0295 | 2.4 | 7.3 |
| final | claude-haiku-5-5 | `MarkorCreateNote` | evidence_state | 3 | 23 | 289,961 | 13,971 | $0.0360 | 6.1 | 9.8 |
| final | claude-haiku-5-5 | `MarkorCreateNoteAndSms` | baseline | 3 | 47 | 676,610 | 11,092 | $0.0732 | 2.6 | 12.1 |
| final | claude-haiku-5-5 | `MarkorCreateNoteAndSms` | evidence_state | 3 | 45 | 704,835 | 37,829 | $0.0894 | 6.7 | 35.5 |
| confirmation | claude-haiku-5-5 | `MarkorCreateNoteAndSms` | baseline | 3 | 28 | 313,203 | 7,618 | $0.0351 | 2.4 | 7.1 |
| confirmation | claude-haiku-5-5 | `MarkorCreateNoteAndSms` | evidence_state | 3 | 40 | 572,499 | 30,729 | $0.0726 | 6.2 | 15.2 |
| **final total** | claude-haiku-5-5 |  | baseline | 9 | 93 | 1,231,192 | 17,874 | $0.1321 | 2.4 | 12.1 |
| **final total** | claude-haiku-5-5 |  | evidence_state | 9 | 93 | 1,318,566 | 65,045 | $0.1644 | 6.2 | 35.5 |
| **final total** | claude-haiku-5-5 |  |  | 18 | 186 | 2,549,758 | 82,919 | $0.2964 | 4.0 | 35.5 |
| **confirmation total** | claude-haiku-5-5 |  | baseline | 3 | 28 | 313,203 | 7,618 | $0.0351 | 2.4 | 7.1 |
| **confirmation total** | claude-haiku-5-5 |  | evidence_state | 3 | 40 | 572,499 | 30,729 | $0.0726 | 6.2 | 15.2 |
| **confirmation total** | claude-haiku-5-5 |  |  | 6 | 68 | 885,702 | 38,347 | $0.1077 | 4.9 | 15.2 |

Per request:

| Phase | Model | Median input tokens | Largest input tokens | Thinking share of output tokens |
| --- | --- | --- | --- | --- |
| final | claude-haiku-5-5 | 14,502 | 22,336 | 60% |
| confirmation | claude-haiku-5-5 | 14,343 | 21,046 | 64% |
