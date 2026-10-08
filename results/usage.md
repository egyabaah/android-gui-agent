# Model usage and cost

Per counted episode group: model requests and their wall time come from each step of `trace.jsonl`; tokens come from `gui-agent report`. Cost is tokens × list price per million input / output tokens (`claude-haiku-5-5` $0.10 / $0.50); thinking tokens are billed as output. Local models are not priced.

| Phase | Model | Task | Variant | Episodes | Model requests | Tokens in | Tokens out | Cost (USD) | Median request (s) | Slowest request (s) |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| final | claude-haiku-5-5 | `ContactsAddContact` | baseline | 3 | 21 | 231,716 | 2,321 | $0.0243 | 2.3 | 3.3 |
| final | claude-haiku-5-5 | `ContactsAddContact` | evidence_state | 3 | 24 | 288,506 | 12,955 | $0.0353 | 5.1 | 7.6 |
| final | claude-haiku-5-5 | `MarkorCreateNote` | baseline | 3 | 23 | 284,511 | 5,078 | $0.0310 | 2.5 | 4.5 |
| final | claude-haiku-5-5 | `MarkorCreateNote` | evidence_state | 3 | 25 | 329,601 | 18,025 | $0.0420 | 6.3 | 8.2 |
| final | claude-haiku-5-5 | `MarkorCreateNoteAndSms` | baseline | 3 | 51 | 794,546 | 25,150 | $0.0920 | 3.3 | 10.7 |
| final | claude-haiku-5-5 | `MarkorCreateNoteAndSms` | evidence_state | 3 | 89 | 1,531,689 | 115,135 | $0.2107 | 8.3 | 27.7 |
| development | claude-haiku-5-5 | `ContactsAddContact` | baseline | 1 | 9 | 98,602 | 1,417 | $0.0106 | 2.4 | 5.0 |
| development | claude-haiku-5-5 | `ContactsAddContact` | evidence_state | 1 | 7 | 83,231 | 3,699 | $0.0102 | 5.3 | 6.4 |
| development | claude-haiku-5-5 | `MarkorCreateNote` | baseline | 1 | 8 | 92,884 | 1,724 | $0.0102 | 2.9 | 4.4 |
| development | claude-haiku-5-5 | `MarkorCreateNote` | evidence_state | 1 | 6 | 75,041 | 3,124 | $0.0091 | 6.3 | 7.7 |
| development | claude-haiku-5-5 | `MarkorCreateNoteAndSms` | baseline | 1 | 13 | 191,461 | 2,881 | $0.0206 | 2.8 | 4.4 |
| development | claude-haiku-5-5 | `MarkorCreateNoteAndSms` | evidence_state | 1 | 14 | 225,139 | 11,686 | $0.0284 | 7.1 | 9.5 |
| development | qwen3.8-27b | `MarkorCreateNote` | baseline | 2 | 21 | 233,720 | 846 | not priced | 12.2 | 18.4 |
| development | qwen3.8-27b | `MarkorCreateNoteAndSms` | baseline | 2 | 23 | 253,953 | 1,034 | not priced | 12.1 | 20.2 |
| **final total** | claude-haiku-5-5 |  | baseline | 9 | 95 | 1,310,773 | 32,549 | $0.1474 | 2.6 | 10.7 |
| **final total** | claude-haiku-5-5 |  | evidence_state | 9 | 138 | 2,149,796 | 146,115 | $0.2880 | 6.7 | 27.7 |
| **final total** | claude-haiku-5-5 |  |  | 18 | 233 | 3,460,569 | 178,664 | $0.4354 | 5.3 | 27.7 |
| **development total** | claude-haiku-5-5 |  | baseline | 3 | 30 | 382,947 | 6,022 | $0.0413 | 2.7 | 5.0 |
| **development total** | claude-haiku-5-5 |  | evidence_state | 3 | 27 | 383,411 | 18,509 | $0.0476 | 6.3 | 9.5 |
| **development total** | claude-haiku-5-5 |  |  | 6 | 57 | 766,358 | 24,531 | $0.0889 | 4.2 | 9.5 |
| **development total** | qwen3.8-27b |  | baseline | 4 | 44 | 487,673 | 1,880 | not priced | 12.2 | 20.2 |
| **development total** | qwen3.8-27b |  |  | 4 | 44 | 487,673 | 1,880 | not priced | 12.2 | 20.2 |

Per request:

| Phase | Model | Median input tokens | Largest input tokens | Thinking share of output tokens |
| --- | --- | --- | --- | --- |
| final | claude-haiku-5-5 | 15,649 | 23,242 | 72% |
| development | claude-haiku-5-5 | 14,216 | 22,809 | 60% |
| development | qwen3.8-27b | 11,520 | 19,601 | 0% |
