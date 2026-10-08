# ContactsAddContact · seed 203 · baseline

[← all episodes](../README.md) · phase `final` · series `series3` · collection `0306b684c84144ccbd9214be4c15e260` · attempt `ab8aa04153684cc28b58ae638063b8b7`

| Verifier | Agent claimed done | Stop | Steps | Wall time | Tokens in / out | Cost |
| --- | --- | --- | --- | --- | --- | --- |
| PASS (1) | yes | `agent_done` | 8 | 44 s | 91,145 / 1,328 | $0.0098 |

**Goal:** Create a new contact for Alice Alves. Their number is +17930949303.

**Evidence:** [video](https://github.com/felixapel/agentic-ai-group-project/releases/download/v1.4.1/series3-final-ContactsAddContact-203-baseline.webm) · [screenshots (zip)](https://github.com/felixapel/agentic-ai-group-project/releases/download/v1.4.1/series3-final-ContactsAddContact-203-baseline-screens.zip) · [trace](../../raw/0306b684c84144ccbd9214be4c15e260/attempts/ab8aa04153684cc28b58ae638063b8b7/trace.jsonl) · [result](../../raw/0306b684c84144ccbd9214be4c15e260/attempts/ab8aa04153684cc28b58ae638063b8b7/result.json)

![Every screen the model saw, numbered by step; the last one is after the episode](sheets/ContactsAddContact-203-baseline.jpg)

| Step | Video | Action | Target | Outcome |
| --- | --- | --- | --- | --- |
| 1 | 00:00 | open_app Contacts |  | done |
| 2 | 00:04 | wait |  | done |
| 3 | 00:10 | click #0 | Create contact | done |
| 4 | 00:13 | input_text #7 "Alice" | First name | done |
| 5 | 00:20 | input_text #8 "Alves" | Last name | done |
| 6 | 00:26 | input_text #10 "+17930949303" | Phone | done |
| 7 | 00:32 | click #2 | Save | done |
| 8 | 00:37 | complete |  | episode ends |

Video times are the sum of the earlier step durations (about ±1 s). The score comes from AndroidWorld's official verifier.
