# Qwen3.8-27B development runs

The before/after evidence for the action-guide fix (runs 4–7 in
[docs/evaluation.md](../../docs/evaluation.md#qwen38-27b-before-the-model-choice)). Each run is a
separate collection, because runs 4 and 6 repeat the same case and `gui-agent report` counts only
the first attempt of a case per report.

[index.json](index.json) holds the counted row of `gui-agent report runs/dev-pilots/<collection>`
for each of the four collections, with a `label` naming the run:

| Label | Collection | Case | Outcome |
| --- | --- | --- | --- |
| `qwen-run4-` | `8e2c7b64fdfc48a5ac9061223e87ffd1` | `MarkorCreateNote` 101, baseline | FAIL, 14 steps (before the fix) |
| `qwen-run5-` | `d89ae9399a6440c69b950e693d5c2ad9` | `MarkorCreateNoteAndSms` 102, baseline | FAIL, 9 steps (before the fix) |
| `qwen-run6-` | `d6bb5ede5e584c4c8ccfc4ba0b29cc06` | `MarkorCreateNote` 101, baseline | PASS, 7 steps (after the fix) |
| `qwen-run7-` | `672f5e490c364e0ca99b21c851d69ebb` | `MarkorCreateNoteAndSms` 102, baseline | PASS, 14 steps (after the fix) |

The episode pages are in [episodes/](../episodes/README.md#development--qwen38-27b-4-episodes),
the traces in [raw/](../raw/).
