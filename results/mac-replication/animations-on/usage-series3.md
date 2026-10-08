# Model usage and cost · mac-replication-series3

Per counted episode group: model requests and their wall time come from each step of `trace.jsonl`; tokens come from `gui-agent report`. Cost is tokens × list price per million input / output tokens (`claude-haiku-5-5` $0.10 / $0.50); thinking tokens are billed as output. Local models are not priced.

| Phase | Model | Task | Variant | Episodes | Model requests | Tokens in | Tokens out | Cost (USD) | Median request (s) | Slowest request (s) |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| final | claude-haiku-5-5 | `ContactsAddContact` | baseline | 3 | 24 | 281,765 | 4,661 | $0.0305 | 2.1 | 3.6 |
| final | claude-haiku-5-5 | `ContactsAddContact` | evidence_state | 3 | 27 | 380,910 | 20,944 | $0.0486 | 4.0 | 9.2 |
| final | claude-haiku-5-5 | `MarkorCreateNote` | baseline | 3 | 27 | 313,355 | 7,668 | $0.0352 | 2.2 | 4.9 |
| final | claude-haiku-5-5 | `MarkorCreateNote` | evidence_state | 3 | 29 | 435,544 | 28,027 | $0.0576 | 4.6 | 10.8 |
| final | claude-haiku-5-5 | `MarkorCreateNoteAndSms` | baseline | 3 | 46 | 734,314 | 13,613 | $0.0802 | 2.3 | 3.7 |
| final | claude-haiku-5-5 | `MarkorCreateNoteAndSms` | evidence_state | 3 | 38 | 676,179 | 32,401 | $0.0838 | 4.6 | 10.6 |
| **final total** | claude-haiku-5-5 |  | baseline | 9 | 97 | 1,329,434 | 25,942 | $0.1459 | 2.2 | 4.9 |
| **final total** | claude-haiku-5-5 |  | evidence_state | 9 | 94 | 1,492,633 | 81,372 | $0.1899 | 4.3 | 10.8 |
| **final total** | claude-haiku-5-5 |  |  | 18 | 191 | 2,822,067 | 107,314 | $0.3359 | 3.0 | 10.8 |

Per request:

| Phase | Model | Median input tokens | Largest input tokens | Thinking share of output tokens |
| --- | --- | --- | --- | --- |
| final | claude-haiku-5-5 | 14,849 | 31,617 | 62% |
