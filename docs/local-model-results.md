# Small local model: Qwen3-VL 4B on a Mac

Can the agent work with a model that is small enough to run on a laptop? I tried `qwen3-vl:4b-instruct`
through Ollama on an Apple M5 Mac with 24 GB of memory, in October and December 2026. In the last round it
passed 8 of 9 runs of the three course tasks. It never passed either of the two harder tasks.

These are my own development runs. AndroidWorld's official verifier scored every finished episode,
but the logs and recordings are not in this repository, so the numbers are author-reported. All runs
use the development seeds 101–103, the same seeds I used to find the problems. They show that this
can work, not how often, and they are never pooled with the published series.

## Course tasks

`baseline` variant, one episode per seed. Each cell is the number of passes.

| Task | 14 Oct, start | 14 Oct, click rule | 14 Oct, element names | 17 Dec, last round |
| --- | --- | --- | --- | --- |
| `ContactsAddContact` | 2 of 3 | 3 of 3 | not run | 3 of 3 |
| `MarkorCreateNote` | 3 of 3 | 3 of 3 | not run | 2 of 3 |
| `MarkorCreateNoteAndSms` | 0 of 3 | 0 of 3 | 2 of 3 | 3 of 3 |
| **All** | **5 of 9** | **6 of 9** | **2 of 3** | **8 of 9** |

A passing episode in the last round took 7 to 32 minutes.

The one failure in the last round was the note on seed 103. The model tapped the same element
eleven times in a row until the time ran out.

## What changed between the rounds

- **Click rule.** The model often filled in every field of a click, for example index 900, x 900,
  y 150. The index won, named no element on the screen, and the click was refused. With the rule, an
  index that names no element and equals x or y counts as a copied coordinate, and the click uses
  x and y. Any other wrong index is still refused.
- **Element names.** Buttons with no text or description now show their short Android view-ID name,
  so the model can tell them apart. An instruction to leave unused click fields empty, added with the
  click rule, was removed again because it made the model drop its coordinates.
- **December code.** The last round also had the later fixes on `main`, such as the separate budget
  for refused actions.

Several things changed at once and each cell is one to three runs, so the gain cannot be credited to
one change.

**The code of the last round.** The click rule was on a separate branch when I ran these episodes,
not on `main`. It is now: the source code of commit `eed5af5` on `main` is identical to the code of
the last round.

## Harder tasks

No finished episode passed. The app skills were available where they existed at the time: OsmAnd in
all rounds, Pro Expense in December.

| Task | Finished episodes | Passed |
| --- | --- | --- |
| `ExpenseAddMultipleFromMarkor` | 10 | 0 |
| `OsmAndTrack` | 7 | 0 |

- **More time did not help.** In the last six of these episodes the agent had about 3 hours 12 minutes
  each instead of 39 minutes. Two used up their time and four ended after too many refused actions.
- **Context window.** In three earlier episodes, two of them OsmAnd, Ollama refused requests
  because the replayed history was larger than the 32,768-token window. For the last six episodes I
  made the history fit the window. The refused requests stopped, but the tasks still failed. Neither
  this change nor the longer time limit is part of `main`, which allows at most one hour.
- **Repeating itself.** In several episodes the model sent the same action again and again, up to
  37 times in a row.

## Every run

| Started | Model | What ran | Finished | Passed |
| --- | --- | --- | --- | --- |
| 14 Oct | instruct | Contacts, seed 101, both variants | 1 `baseline`, 1 `evidence_state` | 1 `baseline` |
| 14 Oct | thinking | Contacts, seed 101, both variants | 2 | 0 |
| 14 Oct | thinking, longer time limit | Contacts, seed 101 | 0 (stopped early) | – |
| 14 Oct | instruct | Course tasks, start | 9 | 5 |
| 14 Oct | instruct | Course tasks, click rule | 9 | 6 |
| 14 Oct | instruct | Harder tasks, click rule | 3 | 0 |
| 14 Oct | instruct | Note and SMS, element names | 3 | 2 |
| 14 Oct | instruct | Harder tasks, element names | 6 | 0 |
| 17 Dec | instruct | Course tasks, last round | 9 | 8 |
| 17 Dec | instruct | Expense, last round | 1 | 0 |
| 17 Dec | instruct | OsmAnd, four-hour limit | 1 | 0 |
| 17 Dec | instruct | Harder tasks, four-hour limit, history fitted to the window | 6 | 0 |
| | | **Total** | **51** | **22** |

Five more episodes started but never finished, so they have no score. `evidence_state` was tried
once to the end with the instruct model and failed; after that I used only `baseline`.

In all 51 finished episodes the model said it was done 22 times, and the verifier agreed every time.

Animations were off in the December runs. The October runs did not record the setting.
