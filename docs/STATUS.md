# Implementation status — 7 October 2026

Scope: accepted option B, implemented on local branch `codex/option-b-runtime` from handoff `cb3b9016bf67f62a386125fda752f1d245564f94`. This status concerns the actual source checkout, including the new files; the earlier planning PDF is a proposal snapshot.

Implemented: independent live task registry/selectors; OpenAI Responses, compatible chat and Ollama transports; shared observed history; evidence/postcondition variant; SMS action support; stale-coordinate checks; separate verifier/claim; physical request/action budgets; process and phase watchdog; exclusive emulator lock; uncertain-recorder quarantine; authenticated parent-worker handoff; immutable attempt ledger; materialized paired params and original frozen-file digest.

Portability follow-up: common Docker/Compose files for offline checks and plan generation, an explicit platform matrix, and execution-host-neutral live instructions. These remove SSH/laptop access from the architecture and delivery gates. The image is not a full AndroidWorld/emulator distribution, and no remote benchmark API is implemented.

## Observed checks

- **71 offline tests passed**, Windows / Python 3.14.4: `python -B -m unittest discover -s tests -v`. This includes transport mocks, core behavior, runner fixtures and harmless local subprocess deadlines. No Android or model call occurs in this suite.
- Single-task/trial/variant plan produced one pending row. Final plan produced 18 pending rows with no measured outcomes. Both commands completed with zero emulator/model calls.
- `git diff --check` passed on the integrated code state.
- Portability follow-up: Compose YAML parsed locally; all 28 requirement IDs are unique and their evidence paths exist. The unchanged runtime passed the 71-test suite again. This is host/static validation, not `docker compose config`, an image build or cross-platform execution.
- Independent read-only review followed implementation. Provider transport/identity/evidence findings and runner lifecycle/worker-authority/manifest findings were corrected and rereviewed; no unresolved substantive issue remained in the final narrow review scope.
- A separate read-only review of Docker context, non-root permissions, commands and portability documentation found no substantive blocker; live container validation remains pending.
- Runtime source SHA-256 at the final test: `d24b5bc75649ca6eb627d93a9532b3edb8e3b3aa04b94e766120b7db0e8210df`. This covers `agent/*.py` and `project_io.py`; it is not a claim about recorded results or a signed release.

## Not verified

Live provider inference/schema compatibility; installed AndroidWorld/SMS execution; final task scores; complete playable recordings; Docker image build/run and platform reproduction; Linux live reproduction; the configured Gitea CI job; team rehearsal/submission. A mocked 400-second recorder test checks bookkeeping only, not actual duration or codec. Perform a real recording longer than three minutes and verify playback before relying on the console backend for long episodes.

Laptop SSH on the user-specified address/port was retried after the reported fix and still timed out before authentication. No password was used or stored. That was an attempt to reuse earlier setup, not a project dependency. The execution-host repository path/dirty work and current AVD state remain uninspected. No provider credential was configured in this Windows process, and no paid API request was made. Neither Docker nor Podman was found in PATH on this Windows host; WSL listed no installed distributions. No engine, hypervisor or service was installed or reconfigured.

Next gates: build/run the common container on an available Docker host; select and verify a prepared live host (the laptop is optional), preserve existing work, configure an accessible provider privately, then run one recorded Contacts development case and review score/video/cleanup. Continue to Markor and the SMS composite only after this complete pilot. Preserve all failure evidence. Full benchmark portability requires actual supported-platform runs, not merely a Dockerfile.

The delivery is not production-certified or benchmark-complete. Software implementation and offline correctness are narrower than successful operation of the real GUI.
