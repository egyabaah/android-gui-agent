# Task selection and Codex Desktop handoff

The group chose `ContactsAddContact`, `MarkorCreateNote`, and `BrowserMultiply`: one task from each difficulty row in `D1-Intro.pdf`, pages 6–7. The brief asks for three runs per task with a screen recording of each evaluation. The course PDF is not part of this repository.

These three tasks use apps already prepared on the laptop and give the presentation a progression from form entry, to creating a note, to a multi-app task that requires remembering five numbers and calculating their product. The improvement under study is a bundle of observed-number memory, exact Python multiplication, and phase control. This is a hypothesis until paired real AndroidWorld runs are scored.

| Course difficulty row | Task | Course steps | AndroidWorld complexity |
|---|---|---:|---:|
| Warm-up (easy) | `SystemWifiTurnOn` | 3 | 1.0 |
| Warm-up (easy) | `CameraTakePhoto` | 2 | 1.0 |
| Warm-up (easy) | `ClockTimerEntry` | 3 | 1.0 |
| Warm-up (easy) | **`ContactsAddContact`** | 5 | 1.2 |
| Warm-up (easy) | `SystemCopyToClipboard` | 2 | 1.0 |
| Real work (moderate) | `SimpleSmsSend` | 6 | 1.2 |
| Real work (moderate) | **`MarkorCreateNote`** | 8 | 1.6 |
| Real work (moderate) | `FilesMoveFile` | 10 | 2.0 |
| Real work (moderate) | `SimpleCalendarAddOneEvent` | 17 | 3.4 |
| Real work (moderate) | `ExpenseAddMultiple` | 20 | 6.0 |
| Multi-app and memory (hard) | `MarkorCreateNoteAndSms` | 9 | 1.8 |
| Multi-app and memory (hard) | **`BrowserMultiply`** | 11 | 2.2 |
| Multi-app and memory (hard) | `ExpenseAddMultipleFromMarkor` | 15 | 6.0 |
| Multi-app and memory (hard) | `MarkorMergeNotes` | 39 | 7.8 |
| Multi-app and memory (hard) | `OsmAndTrack` | 60 | 12.0 |

The course steps are its estimates; AndroidWorld's `complexity` is a rough heuristic for allocating agent steps, not a measured success rate. All 15 names and numeric complexity values were checked against the installed AndroidWorld registry at revision `2dfc5ca3dc590efe9c72ce768f2b04182f2f75c7`. Registry presence alone does not mean the agent or emulator is ready to run a task.

`BrowserMultiply` is the decision gate. Consecutive equal numbers can make advancement ambiguous in the accessible UI. Pilot the real task before freezing the evaluation. If this cannot be handled from observations within the time box in [the execution plan](PROJECT_PLAN.md), the fallback is `MarkorCreateNoteAndSms`; that fallback requires preparing Simple SMS Messenger and revising the improvement/evaluation design before collecting results.

The group intends to use homelab HyperQwen (`qwen3.8-27b`). On 7 October 2026, its OpenAI-compatible endpoint at `http://192.168.0.122:8000/v1` responded to a model-catalogue request and one image-plus-structured-JSON smoke request. The live project runner still uses Ollama's native `/api/chat` transport. A HyperQwen provider adapter, model preflight, bounded single-episode selection, and a complete AndroidWorld pilot are pending. No real model-driven AndroidWorld success has been measured yet; the current evidence is an emulator/task-initialization smoke and labelled simulator runs.

For the next session, first connect HyperQwen without changing the agent's action/verification contract. Then add single-episode selection and run one `ContactsAddContact` episode through model action, official verifier, trace, complete video, and teardown. Follow with the `BrowserMultiply` decision gate before the three-trial evaluation. Preserve failures and distinguish real AndroidWorld scores from simulator results.
