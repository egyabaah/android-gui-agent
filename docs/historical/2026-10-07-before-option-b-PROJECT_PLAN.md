# Group execution plan: Wednesday 7 to Friday 9 October 2026

The assignment needs a working GUI agent, three difficulty-row tasks with three recorded evaluations each, traces, one analysed failure, and a documented before/after improvement. The laptop now has the emulator and AndroidWorld installed, with a limited environment smoke test passed. **The critical missing milestone is one complete real model episode.** The Friday submission time and team capacity are still unconfirmed, so reserve Friday for evidence and delivery rather than new features.

## Scope and owners

Keep the three selected tasks: `ContactsAddContact`, `MarkorCreateNote`, and `BrowserMultiply`. The [task selection handoff](TASK_SELECTION.md) records the complete course menu and the HyperQwen model choice. Compare the same model and task parameters with the base policy versus the bundled intervention (numeric memory, Python product, phase controller). The current runner makes an 18-row paired plan. A 12-row core (nine baseline rows plus three improved Browser rows) is a possible time-saving interpretation only if the instructor accepts it and the intervention is restricted to Browser; the runner first needs selection support. If there is no clarification, aim for the full 18 rows and preserve failures.

Assign one person as the **integration/code owner** and one as the **single emulator/run owner**. A third role, which can be combined with either, owns **evidence, report, and presentation**. Only the emulator owner runs episodes; others can inspect completed traces and videos. If two people edit code, use separate branches and merge before the experiment freeze.

| Gate | Work and exit condition | Target |
|---|---|---|
| 1. Runnable pilot | Connect HyperQwen, add bounded task/trial/variant selection, and run one contact episode end to end: initial state, model action, official verifier, cleanup, trace, and complete playable video. Fix integration errors before expanding. | Wednesday |
| 2. Fair comparison | Give both variants the same bounded accessible-observation history. Preserve rejected model outputs for diagnosis. Test `BrowserMultiply` on a real visible sequence, including repeated factors, without reading hidden task state. Decide whether the current treatment can be evaluated honestly. | Wednesday evening |
| 3. Freeze | Record model ID, AndroidWorld SHA, source commit, prompt/temperature, perception mode, seeds, task parameters, step/time budget, and episode order. Run focused offline tests and one final pilot. No unrecorded code changes during collection. | Thursday early |
| 4. Evaluate | Run selected episodes sequentially on one AVD. Keep every attempt and infrastructure failure. Check verifier score, agent claim, trace, and video as each finishes; do not retry ordinary agent failures until they pass. | Thursday |
| 5. Deliver | Build a run index, real failure analysis with first divergence and video time, before/after table, limits, slides, and a reproducible source bundle. Rehearse once. | Thursday evening; Friday buffer |

**BrowserMultiply decision gate:** after the pilot, spend at most 45–60 minutes determining whether its accessible UI gives reliable evidence that an identical factor advanced. A click acknowledgement, focus change, or clock movement alone does not prove a new factor. If this cannot be solved with observable state, report the negative result or freeze a documented fallback task and suitable improvement before formal collection. Do not substitute easier seeds after seeing outcomes.

Before starting the batch, estimate duration from a real pilot. At 10 minutes per episode, 18 episodes need about 3 hours plus reset/review time; at 20 minutes, about 6 hours plus overhead. A run may hit the 50-step budget or model timeout. Reserve 30% slack and choose a common budget during development, before results are viewed.

## Evidence contract

Every row in the [pending plan](../data/experiment_plan.json) needs an immutable run ID, task/variant/trial, actual parameters, model and code revision, verifier result or explicit unverified status, step and model-call counts, trace path, recording path, and manual playback review. Report official verifier outcomes separately from the agent's completion claim. For comparison, pair the same task case across variants and show Browser results out of three for each; do not compare unmatched overall denominators. The intervention changes several components, so any observed effect belongs to the bundle, not memory alone.

The evidence owner should select a real failed episode and trace its first observable divergence, using a video timestamp and the action/observation lines. Label `grounding`, `too_early`, `lost_value`, `wrong_app`, or `false_done` only when supported. A missing recording or verifier is an infrastructure gap, not an agent reasoning failure. The final write-up must distinguish AndroidWorld scores from scripted or model-on-simulator evidence.

The report and slides should explain the loop `observe → decide → validate → act → verify`, show a real trajectory, justify the treatment, present the measured table and costs, analyse one failure, and state the sample-size and accessibility limits. A positive improvement is a hypothesis, not a deliverable.
