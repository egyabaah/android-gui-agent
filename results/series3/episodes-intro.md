<!-- Added to episodes/README.md by scripts/episode_pages.py --intro; links are relative to that file. -->
## What changed since series 2

The same 24 cases as series 2 (identical task parameters), run with the code of tag `v1.4.0`:
the model now sees its own earlier answers (an append-only transcript), the harness keeps its
progress notes, and `complete` may rest on an earlier screen that nothing since contradicts.
`evidence_state` also gets open issues and a completion gate checked in code. All 24 episodes
passed. Against series 2 one outcome changed: `MarkorCreateNote` 201 `evidence_state`, which
declared done before saving in series 2, saved first and passed. The gate checked 12 claims and
refused none. Series-2 pages: [episodes](../../series2/episodes/README.md). Protocol and
limits: [series 3](../README.md).
