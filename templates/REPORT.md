# Seminar report template

## Abstract

State the use case, three tasks, one agent, exact model, intervention, number of attempted episodes and measured findings. Fill after collection; do not insert expected scores.

## Problem and task choice

Map tasks to the course rows. Explain reuse, scope and why hard-task complexity is adequate. Name alternatives and the deadline trade-off without claiming empirical optimality.

## System and research question

Explain observation, policy, grounding, tool/action execution, state and external verification. Distinguish model decisions from deterministic code. State exactly what differs between baseline and treatment.

## Method

Give development/final split, pairing, actual parameters and seeds, initialization/reset, model/settings, revisions, budgets, recording protocol and any deviations. Include all attempted and replaced rows, with infrastructure outcomes separate.

## Results (pending)

| Task | Baseline full successes/3 | Treatment full successes/3 | Partial scores | Episode time / calls | Evidence completeness |
| --- | --- | --- | --- | --- | --- |
| Warm-up selected task | pending | pending | pending | pending | pending |
| Middle selected task | pending | pending | pending | pending | pending |
| Hard selected task | pending | pending | pending | pending | pending |

Primary outcome: raw official score == 1; show agent done separately. Do not pool denominators with different models/configs. Three cases per task do not establish general reliability or statistical superiority. If a zero-delta result occurs, report it and the cost/latency of the intervention.

## Failure and before/after analysis

Include first divergence, trace/video evidence, causal hypothesis, change and matched observations. Development cases used to tune a fix must not be presented as unseen confirmation.

## Threats to validity

Small sample, task-specific scaffolding, provider nondeterminism/model updates, accessibility dependence, initialization variance, media gaps and selection bias. Explain what was controlled and what remains unknown.

## Reproducibility and contribution

Link source commit, dependency lock, prompts/configs, frozen manifest, all runs, videos and hashes. List actual member work and AI assistance. Cite sources and dependency licenses.
