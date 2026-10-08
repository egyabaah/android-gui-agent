# ContactsAddContact · seed 201 · baseline

[← all episodes](../README.md) · phase `final` · collection `d1e76b71df9d42839743a68054acd00a` · attempt `a7a05f38f1a94c8da25289252398c4ba`

| Verifier | Agent claimed done | Stop | Steps | Wall time | Tokens in / out | Cost |
| --- | --- | --- | --- | --- | --- | --- |
| PASS (1) | yes | `agent_done` | 7 | 42 s | 77,234 / 645 | $0.0080 |

**Goal:** Create a new contact for Thiago Alves. Their number is +15604579477.

**Evidence:** [video](https://github.com/felixapel/agentic-ai-group-project/releases/download/v1.0.0/final-ContactsAddContact-201-baseline.webm) · [screenshots (zip)](https://github.com/felixapel/agentic-ai-group-project/releases/download/v1.0.0/final-ContactsAddContact-201-baseline-screens.zip) · [trace](../../raw/d1e76b71df9d42839743a68054acd00a/attempts/a7a05f38f1a94c8da25289252398c4ba/trace.jsonl) · [result](../../raw/d1e76b71df9d42839743a68054acd00a/attempts/a7a05f38f1a94c8da25289252398c4ba/result.json)

![Every screen the model saw, numbered by step; the last one is after the episode](sheets/ContactsAddContact-201-baseline.jpg)

| Step | Video | Action | Target | Outcome |
| --- | --- | --- | --- | --- |
| 1 | 00:00 | open_app Contacts |  | done |
| 2 | 00:05 | click #0 | Create contact | done |
| 3 | 00:09 | input_text #7 "Thiago" | First name | done |
| 4 | 00:17 | input_text #8 "Alves" | Last name | done |
| 5 | 00:23 | input_text #10 "+15604579477" | Phone | done |
| 6 | 00:29 | click #2 | Save | done |
| 7 | 00:35 | complete |  | episode ends |

Video times are the sum of the earlier step durations (about ±1 s). The score comes from AndroidWorld's official verifier.
