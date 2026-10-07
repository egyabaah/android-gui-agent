# Evaluation protocol

Research question: does explicit, observed-evidence-linked postcondition reasoning improve verified completion over the same model with the same observed inputs and action contract? The intervention bundles prompt structure, evidence citation and a carried previous expectation; there is no ablation isolating these components yet.

1. Development: manual paths and one selected recorded pilot; bounded matched model comparison, using seeds 101–103. Development results never enter final denominators. Choose the model by completed tasks, invalid/false-done events and wall time, not provider reputation or token throughput.
2. Freeze: fix one provider/requested/returned identity, code, prompts, observation mode and budgets. Materialize actual final task params using seeds 201–203 and save the resulting inputs. A seed alone does not prove identical inputs; paired params hashes must match. Record platform settings and initialization state.
3. Final: 18 rows, three cases/task/variant, alternate variant order and reset each case through the official task implementation. Same observed fact/history access and budgets across variants; do not deliberately weaken the baseline.
4. Review: inspect complete recordings and traces, score each attempt with the official verifier, classify real first-divergence failures, and report every attempted/aborted case.

Primary outcome is `verifier_success = verifier_score == 1`. Preserve the raw score, `agent_claimed_complete`, stop reason and recording/review status independently. `success` remains a legacy operational field combining claim and score; do not use it as the primary measure. Composite 0.5 is partial success. Missing/invalid verifier output is null/unverified. A recording failure does not retroactively change a measured task score.

Primary table: first-started-attempt verified successes / 3 planned cases for each task/variant, alongside unverified and recording-incomplete counts. For example, two successes and one unavailable score means 2/3 planned cases verified complete plus one unverified, not one measured model failure. If reporting success among evaluated attempts, state that denominator separately. Replacements are disclosed separately and never improve the original first-attempt count. Across collection directories, reconcile by case_id/variant and actual chronological start time.

Report individual episode times, median steps, physical model requests, error counts, returned identity and exact setup. Three cases are too few to estimate general reliability or meaningful per-task p95 latency. Any speed/reliability claim is limited to the measured sample. Keep actual usage separate from assumed token cost.

Failure classes follow the course: grounding, too_early, lost_value, wrong_app, false_done. A human reviewer chooses the supported primary class from the first divergence, with trace line and video timestamp. Infrastructure failures have their own field. Do not manufacture failures or gains; if all final cases succeed, analyse a labelled genuine development failure. Negative or unchanged before/after outcomes remain valid findings.

Fallback if time is insufficient: nine baseline recorded cases plus three matched improved hard-task cases (12 total), fixed before final collection. Improvement claims then apply only to that task. The instructor's minimum remains at least three evaluated recorded attempts for each of the three tasks; failed model attempts may count, empty/failed setup without evaluation does not.
