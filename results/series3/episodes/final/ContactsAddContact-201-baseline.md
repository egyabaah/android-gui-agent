# ContactsAddContact · seed 201 · baseline

[← all episodes](../README.md) · phase `final` · series `series3` · collection `0306b684c84144ccbd9214be4c15e260` · attempt `ad8cb6e86cb44743b784bd4d69afc727`

| Verifier | Agent claimed done | Stop | Steps | Wall time | Tokens in / out | Cost |
| --- | --- | --- | --- | --- | --- | --- |
| PASS (1) | yes | `agent_done` | 7 | 35 s | 81,588 / 530 | $0.0084 |

**Goal:** Create a new contact for Thiago Alves. Their number is +15604579477.

**Evidence:** [video](https://github.com/felixapel/agentic-ai-group-project/releases/download/v1.4.1/series3-final-ContactsAddContact-201-baseline.webm) · [screenshots (zip)](https://github.com/felixapel/agentic-ai-group-project/releases/download/v1.4.1/series3-final-ContactsAddContact-201-baseline-screens.zip) · [trace](../../raw/0306b684c84144ccbd9214be4c15e260/attempts/ad8cb6e86cb44743b784bd4d69afc727/trace.jsonl) · [result](../../raw/0306b684c84144ccbd9214be4c15e260/attempts/ad8cb6e86cb44743b784bd4d69afc727/result.json)

![Every screen the model saw, numbered by step; the last one is after the episode](sheets/ContactsAddContact-201-baseline.jpg)

| Step | Video | Action | Target | Outcome |
| --- | --- | --- | --- | --- |
| 1 | 00:00 | open_app Contacts |  | done |
| 2 | 00:05 | click #0 | Create contact | done |
| 3 | 00:09 | input_text #7 "Thiago" | First name | done |
| 4 | 00:15 | input_text #8 "Alves" | Last name | done |
| 5 | 00:21 | input_text #10 "+15604579477" | Phone | done |
| 6 | 00:26 | click #2 | Save | done |
| 7 | 00:30 | complete |  | episode ends |

Video times are the sum of the earlier step durations (about ±1 s). The score comes from AndroidWorld's official verifier.
