# Model usage and cost · series3

Per counted episode group: model requests and their wall time come from each step of `trace.jsonl`; tokens come from `gui-agent report`. Cost is tokens × list price per million input / output tokens (`claude-haiku-5-5` $0.10 / $0.50); thinking tokens are billed as output. Local models are not priced.

| Phase | Model | Task | Variant | Episodes | Model requests | Tokens in | Tokens out | Cost (USD) | Median request (s) | Slowest request (s) |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| final | claude-haiku-5-5 | `ContactsAddContact` | baseline | 3 | 23 | 262,757 | 3,411 | $0.0280 | 1.7 | 3.8 |
| final | claude-haiku-5-5 | `ContactsAddContact` | evidence_state | 3 | 22 | 304,917 | 15,876 | $0.0384 | 3.7 | 8.1 |
| final | claude-haiku-5-5 | `MarkorCreateNote` | baseline | 3 | 24 | 301,162 | 6,678 | $0.0335 | 2.3 | 4.5 |
| final | claude-haiku-5-5 | `MarkorCreateNote` | evidence_state | 3 | 24 | 372,068 | 22,404 | $0.0484 | 4.6 | 9.8 |
| final | claude-haiku-5-5 | `MarkorCreateNoteAndSms` | baseline | 3 | 42 | 684,829 | 12,582 | $0.0748 | 2.4 | 4.4 |
| final | claude-haiku-5-5 | `MarkorCreateNoteAndSms` | evidence_state | 3 | 41 | 796,095 | 34,910 | $0.0971 | 4.2 | 9.8 |
| confirmation | claude-haiku-5-5 | `MarkorCreateNoteAndSms` | baseline | 3 | 44 | 709,511 | 11,713 | $0.0768 | 2.3 | 5.2 |
| confirmation | claude-haiku-5-5 | `MarkorCreateNoteAndSms` | evidence_state | 3 | 43 | 828,532 | 40,013 | $0.1029 | 4.8 | 23.0 |
| **final total** | claude-haiku-5-5 |  | baseline | 9 | 89 | 1,248,748 | 22,671 | $0.1362 | 2.3 | 4.5 |
| **final total** | claude-haiku-5-5 |  | evidence_state | 9 | 87 | 1,473,080 | 73,190 | $0.1839 | 4.3 | 9.8 |
| **final total** | claude-haiku-5-5 |  |  | 18 | 176 | 2,721,828 | 95,861 | $0.3201 | 3.1 | 9.8 |
| **confirmation total** | claude-haiku-5-5 |  | baseline | 3 | 44 | 709,511 | 11,713 | $0.0768 | 2.3 | 5.2 |
| **confirmation total** | claude-haiku-5-5 |  | evidence_state | 3 | 43 | 828,532 | 40,013 | $0.1029 | 4.8 | 23.0 |
| **confirmation total** | claude-haiku-5-5 |  |  | 6 | 87 | 1,538,043 | 51,726 | $0.1797 | 3.6 | 23.0 |

Per request:

| Phase | Model | Median input tokens | Largest input tokens | Thinking share of output tokens |
| --- | --- | --- | --- | --- |
| final | claude-haiku-5-5 | 16,125 | 30,419 | 61% |
| confirmation | claude-haiku-5-5 | 18,078 | 31,372 | 63% |
