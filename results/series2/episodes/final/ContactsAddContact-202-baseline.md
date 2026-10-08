# ContactsAddContact · seed 202 · baseline

[← all episodes](../README.md) · phase `final` · series `series2` · collection `e4eb44fe099642b7888ed59b44ebd81b` · attempt `d0ed53bdf01c4aed9a1590b9497ee244`

| Verifier | Agent claimed done | Stop | Steps | Wall time | Tokens in / out | Cost |
| --- | --- | --- | --- | --- | --- | --- |
| PASS (1) | yes | `agent_done` | 8 | 45 s | 94,963 / 755 | $0.0099 |

**Goal:** Create a new contact for Santiago Lopez. Their number is +17633606770.

**Evidence:** [video](https://github.com/felixapel/agentic-ai-group-project/releases/download/v1.1.0/series2-final-ContactsAddContact-202-baseline.webm) · [screenshots (zip)](https://github.com/felixapel/agentic-ai-group-project/releases/download/v1.1.0/series2-final-ContactsAddContact-202-baseline-screens.zip) · [trace](../../raw/e4eb44fe099642b7888ed59b44ebd81b/attempts/d0ed53bdf01c4aed9a1590b9497ee244/trace.jsonl) · [result](../../raw/e4eb44fe099642b7888ed59b44ebd81b/attempts/d0ed53bdf01c4aed9a1590b9497ee244/result.json)

![Every screen the model saw, numbered by step; the last one is after the episode](sheets/ContactsAddContact-202-baseline.jpg)

| Step | Video | Action | Target | Outcome |
| --- | --- | --- | --- | --- |
| 1 | 00:00 | open_app Contacts |  | done |
| 2 | 00:05 | click #0 | Create contact | done |
| 3 | 00:10 | click #7 | First name | done |
| 4 | 00:14 | input_text #7 "Santiago" | First name | done |
| 5 | 00:21 | input_text #8 "Lopez" | Last name | done |
| 6 | 00:28 | input_text #10 "+17633606770" | Phone | done |
| 7 | 00:34 | click #2 | Save | done |
| 8 | 00:39 | complete |  | episode ends |

Video times are the sum of the earlier step durations (about ±1 s). The score comes from AndroidWorld's official verifier.
