# ContactsAddContact · seed 202 · baseline

[← all episodes](../README.md) · phase `final` · series `series3` · collection `0306b684c84144ccbd9214be4c15e260` · attempt `46fa69564c6345a4a7f4d83fabbdc42a`

| Verifier | Agent claimed done | Stop | Steps | Wall time | Tokens in / out | Cost |
| --- | --- | --- | --- | --- | --- | --- |
| PASS (1) | yes | `agent_done` | 8 | 43 s | 90,024 / 1,553 | $0.0098 |

**Goal:** Create a new contact for Santiago Lopez. Their number is +17633606770.

**Evidence:** [video](https://github.com/felixapel/agentic-ai-group-project/releases/download/v1.4.1/series3-final-ContactsAddContact-202-baseline.webm) · [screenshots (zip)](https://github.com/felixapel/agentic-ai-group-project/releases/download/v1.4.1/series3-final-ContactsAddContact-202-baseline-screens.zip) · [trace](../../raw/0306b684c84144ccbd9214be4c15e260/attempts/46fa69564c6345a4a7f4d83fabbdc42a/trace.jsonl) · [result](../../raw/0306b684c84144ccbd9214be4c15e260/attempts/46fa69564c6345a4a7f4d83fabbdc42a/result.json)

![Every screen the model saw, numbered by step; the last one is after the episode](sheets/ContactsAddContact-202-baseline.jpg)

| Step | Video | Action | Target | Outcome |
| --- | --- | --- | --- | --- |
| 1 | 00:00 | open_app Contacts |  | done |
| 2 | 00:04 | open_app Contacts |  | done |
| 3 | 00:09 | click #0 | Create contact | done |
| 4 | 00:12 | input_text #7 "Santiago" | First name | done |
| 5 | 00:20 | input_text #8 "Lopez" | Last name | done |
| 6 | 00:27 | input_text #10 "+17633606770" | Phone | done |
| 7 | 00:33 | click #2 | Save | done |
| 8 | 00:38 | complete |  | episode ends |

Video times are the sum of the earlier step durations (about ±1 s). The score comes from AndroidWorld's official verifier.
