<!-- Added to episodes/README.md by scripts/episode_pages.py --intro; links are relative to that file. -->
## Why all six composite episodes are PARTIAL

In every `MarkorCreateNoteAndSms` episode below, the SMS reached the right number with the right
text, and the note got the wrong file name. The first one (seed 201, `baseline`) typed `txt`
without its dot into Markor's extension field. Markor remembers that field, and AndroidWorld
resets app data but not app settings, so each later episode found a dotless extension already
there and kept it or typed another one. Details: [failure analysis](../../docs/failure-analysis.md).

**Series 2** re-ran the same 18 cases after two changes made together (the extension reset and
an exact-value prompt rule). All six composite episodes pass there, and so do six more on the
unseen seeds 301–303: [series 2 episodes](../series2/episodes/README.md).
