# Results

**Final study.** Claude Haiku 5.5 (`claude-haiku-5-5`, effort `high`) ran 18 episodes:
3 tasks × 3 frozen cases (seeds 201–203) × 2 variants. All 18 started attempts were scored by
AndroidWorld's official verifiers and recorded on video. None aborted, none was re-run. The
batch ran on 8 Oct 2026 from 00:10 to 00:52 CEST, collection `d1e76b71…`.

Every number below comes from `gui-agent report` ([results/summary.md](../results/summary.md))
or from the traces via `scripts/episode_pages.py` ([results/usage.md](../results/usage.md)).
The episodes themselves are in [results/episodes](../results/episodes/README.md): goal, video,
every screen and every step.

## Verified completion

| Course row | Task | `baseline` | `evidence_state` |
| --- | --- | --- | --- |
| Warm-up | `ContactsAddContact` | **3/3** PASS | **3/3** PASS |
| Real work | `MarkorCreateNote` | **3/3** PASS | **3/3** PASS |
| Multi-app and memory | `MarkorCreateNoteAndSms` | 0/3 PASS, **3 PARTIAL** (0.5) | 0/3 PASS, **3 PARTIAL** (0.5) |

| Task | Variant | Median steps | Median time | Median model requests | Tokens in / out |
| --- | --- | --- | --- | --- | --- |
| `ContactsAddContact` | baseline | 7 | 41 s | 7 | 231,716 / 2,321 |
| `ContactsAddContact` | evidence_state | 8 | 65 s | 8 | 288,506 / 12,955 |
| `MarkorCreateNote` | baseline | 8 | 46 s | 8 | 284,511 / 5,078 |
| `MarkorCreateNote` | evidence_state | 8 | 69 s | 8 | 329,601 / 18,025 |
| `MarkorCreateNoteAndSms` | baseline | 15 | 99 s | 15 | 794,546 / 25,150 |
| `MarkorCreateNoteAndSms` | evidence_state | 31 | 355 s | 31 | 1,531,689 / 115,135 |

- Every episode ended with the agent declaring the task complete (`agent_done`). No episode hit
  a budget, aborted, or lost its video.
- The six composite episodes each scored 0.5: the SMS half passed, the note half failed. The
  agent sent the right text to the right number every time (in two episodes it sent it twice),
  but saved the note under a name without the dot before its extension (`kind_tiger_arURtxt` for
  `kind_tiger_arUR.txt`). The verifier logs only the mean of its two halves. With that file
  name the note half cannot pass, so the 0.5 is the SMS half.
- Paired cases had identical task parameters (same parameter hashes in
  [data/final_inputs.json](../data/final_inputs.json)). Outcomes were identical in all nine
  pairs.

## What the results say

**The single-app tasks are solved on these cases.** Both variants passed all 12 Contacts and
Markor episodes, in 7–9 steps and 40–82 s each. The development failure on Markor (declaring
success before the note was saved) did not recur.

**The composite task failed for one reason, six times.** The first composite episode typed `txt`
instead of `.txt` into Markor's extension field. Markor remembers the last extension and
AndroidWorld does not reset app settings, so every later composite episode started with a
dotless extension in the dialog. One dropped dot became six partial scores. The analysis,
with the steps and video times, is in [failure-analysis.md](failure-analysis.md).

**Research question: does `evidence_state` raise verified completion?** Not on these cases.
Both variants reached 6 PASS and 3 PARTIAL, identical pair by pair. The single-app tasks were at
ceiling for both variants. On the composite task the comparison is confounded by the leftover
extension, so it says nothing about the variants.

**What `evidence_state` did change:**

- **It noticed the defect.** In all three composite episodes its evidence register flagged that
  the file name lacked the dot, at steps 5–8. Baseline writes no reasoning, so there is nothing
  to compare; none of its episodes tried to repair the name. But nothing in the loop acted on
  the register either: the model searched the editor for a rename option, found none, and
  declared success against its own evidence. A completion gate on the register is the clear
  next step.
- **It cost more.** Its requests took 5.1–8.3 s at the median per task against 2.3–3.3 s for
  baseline, because the model writes the register with every action. On the composite task its
  repair attempts doubled the steps (31 vs 15) and more than tripled the time (355 s vs 99 s).

## Cost and latency

| Phase | Episodes | Model requests | Cost at list price | Median request | Slowest request |
| --- | --- | --- | --- | --- | --- |
| Final (seeds 201–203) | 18 | 233 | $0.4354 | 5.3 s | 27.7 s |
| Development (seed 101) | 6 | 57 | $0.0889 | 4.2 s | 9.5 s |

A request carried a median of 15,649 input tokens (largest 23,242), far below the 100,000-token
price threshold. Thinking made up 72% of the output tokens. Per task and variant:
[results/usage.md](../results/usage.md). For comparison, the local Qwen3.8-27B used during
development took a median of 12.2 s per request.

## Provenance

| | |
| --- | --- |
| Frozen inputs | [`data/final_inputs.json`](../data/final_inputs.json), SHA-256 `2fee68ab4eeb05f5e28616afece580d013c9db5ddf62c7a7e9efed15035b17f2` |
| Source hash | `f5797ed8fec8cb05049888d46e51e1bdb5124297ac985935d4b504d57a2c2b4d` (`src/gui_agent/**/*.py`, equal to the manifest's) |
| Model identity | 233 of 233 requests returned `claude-haiku-5-5` (`identity_match: exact`) |
| Benchmark | AndroidWorld at `2dfc5ca`, official task verifiers |
| Device | AVD `AgenticTum_Disposable`: Android 13 emulator image (`sdk_gphone64_x86_64`), 1080 × 2400, on Felix's laptop (Linux, KVM) |
| Recording | emulator console WebM, 1080 × 2400, 24 fps, one per episode |
| Accounting | [`raw/d1e76b71…/attempts.jsonl`](../results/raw/d1e76b71df9d42839743a68054acd00a/attempts.jsonl): 18 started, 18 finished, 18 evaluated |
| Code for a rerun | tag [`v1.0.0`](https://github.com/felixapel/agentic-ai-group-project/releases/tag/v1.0.0). Later code changes (from the Windows fix for #14 on) change the source hash, and the runner refuses the frozen manifest on them. |

## Limits

- **Three cases per task and variant.** Enough to describe these cases, not to estimate a
  success rate or to rank variants.
- **The composite comparison is confounded.** Paired episodes did not start from identical app
  state (see [failure-analysis.md](failure-analysis.md#the-confound-markor-remembers-the-last-extension)).
- **One model, one effort level, one prompt.**
- **Failure classes are proposed, not yet reviewed.** The protocol asks a teammate to watch each
  failed episode in full and confirm the class in
  [results/annotations.csv](../results/annotations.csv). Until then the run log shows
  `pending review`.
- **"Agent claimed done" is not success.** All 18 episodes claimed completion; 12 were complete.
