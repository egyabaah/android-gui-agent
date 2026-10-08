# ContactsAddContact · seed 202 · baseline

[← all episodes](../README.md) · phase `final` · collection `d1e76b71df9d42839743a68054acd00a` · attempt `0acaaacac234497abb3dd91f5439672b`

| Verifier | Agent claimed done | Stop | Steps | Wall time | Tokens in / out | Cost |
| --- | --- | --- | --- | --- | --- | --- |
| PASS (1) | yes | `agent_done` | 7 | 40 s | 77,305 / 724 | $0.0081 |

**Goal:** Create a new contact for Santiago Lopez. Their number is +17633606770.

**Evidence:** [video](https://github.com/felixapel/agentic-ai-group-project/releases/download/v1.0.0/final-ContactsAddContact-202-baseline.webm) · [screenshots (zip)](https://github.com/felixapel/agentic-ai-group-project/releases/download/v1.0.0/final-ContactsAddContact-202-baseline-screens.zip) · [trace](../../raw/d1e76b71df9d42839743a68054acd00a/attempts/0acaaacac234497abb3dd91f5439672b/trace.jsonl) · [result](../../raw/d1e76b71df9d42839743a68054acd00a/attempts/0acaaacac234497abb3dd91f5439672b/result.json)

![Every screen the model saw, numbered by step; the last one is after the episode](sheets/ContactsAddContact-202-baseline.jpg)

| Step | Video | Action | Target | Outcome |
| --- | --- | --- | --- | --- |
| 1 | 00:00 | open_app Contacts |  | done |
| 2 | 00:05 | click #0 | Create contact | done |
| 3 | 00:09 | input_text #7 "Santiago" | First name | done |
| 4 | 00:16 | input_text #8 "Lopez" | Last name | done |
| 5 | 00:22 | input_text #10 "+17633606770" | Phone | done |
| 6 | 00:29 | click #2 | Save | done |
| 7 | 00:34 | complete |  | episode ends |

Video times are the sum of the earlier step durations (about ±1 s). The score comes from AndroidWorld's official verifier.
