# ContactsAddContact · seed 201 · baseline

[← all episodes](../README.md) · phase `final` · series `series2` · collection `e4eb44fe099642b7888ed59b44ebd81b` · attempt `107af30d7a2a4d94aa5624ab363d73a3`

| Verifier | Agent claimed done | Stop | Steps | Wall time | Tokens in / out | Cost |
| --- | --- | --- | --- | --- | --- | --- |
| PASS (1) | yes | `agent_done` | 7 | 41 s | 77,753 / 826 | $0.0082 |

**Goal:** Create a new contact for Thiago Alves. Their number is +15604579477.

**Evidence:** [video](https://github.com/felixapel/agentic-ai-group-project/releases/download/v1.1.0/series2-final-ContactsAddContact-201-baseline.webm) · [screenshots (zip)](https://github.com/felixapel/agentic-ai-group-project/releases/download/v1.1.0/series2-final-ContactsAddContact-201-baseline-screens.zip) · [trace](../../raw/e4eb44fe099642b7888ed59b44ebd81b/attempts/107af30d7a2a4d94aa5624ab363d73a3/trace.jsonl) · [result](../../raw/e4eb44fe099642b7888ed59b44ebd81b/attempts/107af30d7a2a4d94aa5624ab363d73a3/result.json)

![Every screen the model saw, numbered by step; the last one is after the episode](sheets/ContactsAddContact-201-baseline.jpg)

| Step | Video | Action | Target | Outcome |
| --- | --- | --- | --- | --- |
| 1 | 00:00 | open_app Contacts |  | done |
| 2 | 00:06 | click #0 | Create contact | done |
| 3 | 00:10 | input_text #7 "Thiago" | First name | done |
| 4 | 00:17 | input_text #8 "Alves" | Last name | done |
| 5 | 00:23 | input_text #10 "+15604579477" | Phone | done |
| 6 | 00:30 | click #2 | Save | done |
| 7 | 00:35 | complete |  | episode ends |

Video times are the sum of the earlier step durations (about ±1 s). The score comes from AndroidWorld's official verifier.
