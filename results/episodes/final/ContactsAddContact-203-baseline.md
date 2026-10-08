# ContactsAddContact · seed 203 · baseline

[← all episodes](../README.md) · phase `final` · collection `d1e76b71df9d42839743a68054acd00a` · attempt `cd8a263f6be34c51bdf0eaca9415d24c`

| Verifier | Agent claimed done | Stop | Steps | Wall time | Tokens in / out | Cost |
| --- | --- | --- | --- | --- | --- | --- |
| PASS (1) | yes | `agent_done` | 7 | 41 s | 77,177 / 952 | $0.0082 |

**Goal:** Create a new contact for Alice Alves. Their number is +17930949303.

**Evidence:** [video](https://github.com/felixapel/agentic-ai-group-project/releases/download/v1.0.0/final-ContactsAddContact-203-baseline.webm) · [screenshots (zip)](https://github.com/felixapel/agentic-ai-group-project/releases/download/v1.0.0/final-ContactsAddContact-203-baseline-screens.zip) · [trace](../../raw/d1e76b71df9d42839743a68054acd00a/attempts/cd8a263f6be34c51bdf0eaca9415d24c/trace.jsonl) · [result](../../raw/d1e76b71df9d42839743a68054acd00a/attempts/cd8a263f6be34c51bdf0eaca9415d24c/result.json)

![Every screen the model saw, numbered by step; the last one is after the episode](sheets/ContactsAddContact-203-baseline.jpg)

| Step | Video | Action | Target | Outcome |
| --- | --- | --- | --- | --- |
| 1 | 00:00 | open_app Contacts |  | done |
| 2 | 00:04 | click #0 | Create contact | done |
| 3 | 00:08 | input_text #7 "Alice" | First name | done |
| 4 | 00:16 | input_text #8 "Alves" | Last name | done |
| 5 | 00:23 | input_text #10 "+17930949303" | Phone | done |
| 6 | 00:30 | click #2 | Save | done |
| 7 | 00:34 | complete |  | episode ends |

Video times are the sum of the earlier step durations (about ±1 s). The score comes from AndroidWorld's official verifier.
