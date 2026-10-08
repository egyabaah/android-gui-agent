# ContactsAddContact · seed 101 · baseline

[← all episodes](../README.md) · phase `development` · collection `81c388b1f52e4f9fb063af3557d3e8b8` · attempt `e90f47f2176540e892b0b8a6e6e64fde`

| Verifier | Agent claimed done | Stop | Steps | Wall time | Tokens in / out | Cost |
| --- | --- | --- | --- | --- | --- | --- |
| PASS (1) | yes | `agent_done` | 9 | 51 s | 98,602 / 1,417 | $0.0106 |

**Goal:** Create a new contact for Emilia Wang. Their number is +18570839347.

**Evidence:** [video](https://github.com/felixapel/agentic-ai-group-project/releases/download/v1.0.0/development-ContactsAddContact-101-baseline.webm) · [screenshots (zip)](https://github.com/felixapel/agentic-ai-group-project/releases/download/v1.0.0/development-ContactsAddContact-101-baseline-screens.zip) · [trace](../../raw/81c388b1f52e4f9fb063af3557d3e8b8/attempts/e90f47f2176540e892b0b8a6e6e64fde/trace.jsonl) · [result](../../raw/81c388b1f52e4f9fb063af3557d3e8b8/attempts/e90f47f2176540e892b0b8a6e6e64fde/result.json)

![Every screen the model saw, numbered by step; the last one is after the episode](sheets/ContactsAddContact-101-baseline.jpg)

| Step | Video | Action | Target | Outcome |
| --- | --- | --- | --- | --- |
| 1 | 00:00 | open_app Contacts |  | done |
| 2 | 00:07 | wait |  | done |
| 3 | 00:13 | click #1 | Create contact | done |
| 4 | 00:16 | click #1 | Create contact | rejected: The screen changed since this observation, so the action was not sent; decide a… |
| 5 | 00:21 | input_text #7 "Emilia" | First name | done |
| 6 | 00:26 | input_text #8 "Wang" | Last name | done |
| 7 | 00:33 | input_text #10 "+18570839347" | Phone | done |
| 8 | 00:40 | click #2 | Save | done |
| 9 | 00:44 | complete |  | episode ends |

Video times are the sum of the earlier step durations (about ±1 s). The score comes from AndroidWorld's official verifier.
