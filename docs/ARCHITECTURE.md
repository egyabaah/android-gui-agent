# Runtime architecture

The agent does not depend on SSH or a particular laptop. The common development container packages the Python source, offline tests and plan generation for Docker on Windows, macOS and Linux. It deliberately has no Android SDK or live model credentials; [portability](PORTABILITY.md) separates implemented entry points from unverified deployment targets.

The current live backend is colocated: runner, AndroidWorld Python environment, ADB, emulator and recording files share one execution host. Native Linux is the reference target. A future Linux/KVM container can preserve that boundary by packaging them together. The upstream remote server is not a drop-in backend: equivalent accessibility observations, exact frozen parameters, recording, locks and timeout recovery would first need explicit transport contracts and tests. The project does not expose such a server today.

The parent validates selectors, nonsecret provider settings, installed AndroidWorld revision and task-app mappings. It verifies the named emulator, records its build/locale/timezone/display/package versions, saves actual case params, and acquires an exclusive per-emulator lock shared across checkouts. A new worker process runs each selected row once.

```mermaid
flowchart LR
  P[Selected frozen case] --> W[Isolated worker]
  W --> O[Screen and accessibility observation]
  O --> M[Explicit model provider]
  M --> V[Action validation]
  V --> A[One UI action]
  A --> O
  W --> S[External verifier after stop]
  W --> E[Trace and full recording]
  D[Parent phase watchdog] --> W
```

`GuiAgent.step(goal)` keeps its existing interface. Both variants see the current screenshot and canonical recent observation text, actions and outcomes. History is bounded to the last 12 steps and at most 30 elements/observation with bounded field text; this is an explicit limitation, not lossless long-term memory. Old images are retained on disk but not resubmitted. All coordinates use original screenshot dimensions; indexed actions and coordinate clicks are rechecked against current UI, with exact pixels required for coordinate clicks. Dynamic pixels may cause conservative rejection.

The shared ModelPolicy uses one required-field action schema and validates the normalized action again in Python. OpenAI Responses uses `store=false`, image input and strict schema output. Compatible chat and Ollama use separate request shapes. One decide invocation makes at most one physical provider request; malformed responses may consume another agent turn within the error/request/time limits. There is no hidden retry or provider fallback.

The requested and returned model identity must agree, or an explicit `--expected-returned-model` must declare the alias/snapshot mapping. Raw rejected output, bounded HTTP errors, usage and timings are retained with configured-key redaction. Redirects are blocked. Keyed HTTP outside loopback requires an explicit flag; HTTPS is the default for hosted APIs.

The treatment stores the previous evidence register inside its episode-local policy instance. It cites its indexed target, names an expected next state, then reports whether the previous expectation appears met/not_met/unknown. This model assessment is labelled and cannot override the external verifier. The baseline has the same observed facts; the treatment adds a derived register and response/prompt structure. Effects can only be attributed to that bundle.

The child writes phase checkpoints before each potentially blocking operation. The parent enforces 900 seconds for the policy loop and 1500 for the whole attempt, plus operation deadlines: observation 10s, UI submission 15s, provider request 60s, recording 30s, initialization 180s, verifier 30s and cleanup 120s. Final verification and cleanup have a bounded reserve after policy_end. A timeout terminates the worker (and its process group on Linux), preserves available artifacts and quarantines the AVD lock. Killing a client does not prove an Android action was cancelled; no side effect is replayed blindly.

Recording begins before the first policy observation. Before model calls and before validated actions, an atomic in-progress checkpoint preserves intent if the process is killed. Completed trace entries and the attempt ledger are flushed to disk. Final scores are saved before teardown. A failed initialization, unknown teardown or abnormal worker exit prevents the next case. Recording file existence remains separate from full playback review.

Provenance: runtime source hash, exact task params/hash/seed, provider config and returned identity, Python/AndroidWorld revision, AVD metadata, attempt ID and immutable input copy. The original goal is the only task-generated input given to the policy. The custom runner remains the integration path; an upstream base-class wrapper is optional and not implemented here.
