# Separate Series 4 candidate packaging

These are offline preparation tools for the [approved protocol](../../docs/series4-protocol.md).
The preserved RC1 ZIP and its original tools stay unchanged. No RC2 ZIP has been built or
verified. Passing the 25 package contract tests does not establish submission readiness.

`build_package.sh` creates a fresh archive only from clean `test/emmanuel-submission` at the
reviewed final `v1.5.0-rc.2` tag. `preflight.py` refuses missing or inconsistent evidence before
output creation. `verify_package.py` independently extracts, installs and checks a new archive.
The PDF renderers use a private external roster; keep student numbers and rendered output
outside Git. Never supply credentials or read `.env` for packaging.

## Inputs required before a real build

- Immutable `series4-runtime-v1.5.0-rc.2` at the tested pre-study runtime and three manifests;
  evidence tag `series4-evidence-v1.5.0-rc.2` targets that same commit. Final `v1.5.0-rc.2`
  contains generated results/docs with unchanged runtime and manifest bytes.
- All 36 counted first-started attempts, every later attempt, generated reports/annotations,
  episode pages and audited comparison. The candidate raw root contains collections only;
  generate reports elsewhere. Existing annotations must be present; regeneration uses copies.
- Original external 455-file baseline inventory, original canonical recordings/release checksum
  staging and the exact original presentation. Do not create a replacement baseline from the
  candidate. Preserve all historical data/results/slides, release refs and Emmanuel's 17 commits.
- A fresh staging directory with `01_presentation_2026-10-09.pdf`,
  `06_git-repository-v1.4.7.bundle`, historical `demo/` and `videos/videos-*.zip`, plus
  `series4-evidence.json` and authenticated release downloads in `evidence/`.
- External UTF-8 roster TSV with five rows: name, then student number. Its values stay in
  process memory and private PDFs; the verifier never puts student numbers into subprocess
  arguments or diagnostics.

The release-download index records the frozen target and each asset's exact URL, byte count,
SHA-256, kind and original attempt IDs. For example, this is a schema illustration, **not
measured evidence**:

```json
{
  "release_tag": "series4-evidence-v1.5.0-rc.2",
  "freeze_commit": "<full reviewed runtime freeze commit>",
  "assets": [
    {
      "name": "<asset filename>",
      "kind": "recording",
      "attempt_ids": ["<original attempt ID>"],
      "bytes": 0,
      "sha256": "<actual downloaded SHA-256>",
      "url": "https://github.com/felixapel/agentic-ai-group-project/releases/download/series4-evidence-v1.5.0-rc.2/<asset filename>"
    }
  ]
}
```

Require one `recording` and one `screenshots` ZIP per counted attempt, plus one `raw` ZIP
covering every counted and later attempt. Recordings must equal the original `recording.webm`
bytes. Screenshot ZIPs contain exactly the original `screen_*.png` and `terminal.png` basenames.
The raw ZIP uses `collections/` and contains every original `.json`, `.jsonl`, `.csv` and `.log`
file with its path and bytes intact. No links or unsafe ZIP paths are accepted. Optional
`metadata` assets remain checksummed but cannot substitute for required evidence coverage.

The checks bind staged downloads to original raw files. Retain release metadata, authenticated
download logs, decoder results and named human playback separately; the local hash checks
cannot establish repository access or full human review.

## Commands after the gates exist

Use full reviewed hashes and real external paths below. Angle-bracket values are placeholders;
do not run these commands until the protocol's development, CI, freeze, study and release gates
are satisfied. Creating or publishing tags/releases needs its separate authorization.

```bash
export CANDIDATE_COMMIT='<full final candidate commit>'
export CANDIDATE_SOURCE_SHA256='<full runtime source SHA-256>'
export CANDIDATE_FREEZE_COMMIT='<full pre-study freeze commit>'
export CANDIDATE_BASELINE='<absolute original baseline.json>'
export SERIES4_RAW_ROOT='<absolute runs/emmanuel-series4-2026-10-15/collections>'
export PACKAGING_PYTHON='<absolute prepared packaging Python>'
export MEMBERS_TSV='<absolute private external roster.tsv>'
export PACKAGE_STAGING='<absolute verified release-download staging>'
export ORIGINAL_RECORDINGS_ROOT='<absolute canonical historical recordings root>'
export CANDIDATE_EXPECTED_TESTS='<actual final zero-skip host suite count>'
export CANDIDATE_VERIFICATION_DIR='<fresh absolute verification directory>'

"$PACKAGING_PYTHON" -B scripts/submission/preflight.py \
  "$PWD" v1.5.0-rc.2 "$PACKAGE_STAGING"

scripts/submission/build_package.sh "$PWD" v1.5.0-rc.2 "$PACKAGE_STAGING" \
  '<fresh runs/emmanuel-series4-candidate-2026-10-15 output directory>'

PYTHONPATH="$PWD/src" "$PACKAGING_PYTHON" -I scripts/submission/verify_package.py \
  '<new package.zip>' "$PWD" v1.5.0-rc.2 "$CANDIDATE_SOURCE_SHA256" \
  '<original presented PDF>' "$MEMBERS_TSV" '<historical release checksum directory>'
```

The packaging interpreter needs the existing PDF/Markdown/image dependencies, with Chromium,
Mermaid CLI 11.12.0, `git`, `uv`, `zip`/`unzip`, PDF utilities, ImageMagick and FFmpeg available.
Mermaid rendering may fetch its pinned CLI if it is not cached; there is no model/API call.
The verifier installs the candidate in a fresh environment with Anthropic and the pinned test
image dependencies, then requires the actual recorded suite count with zero skips. The local
archive cap is 100 MiB; the real Moodle cap remains unconfirmed. No tool sends a message,
publishes a release or uploads to Moodle.

## Review and limitations

Current preparation: 407 host tests, zero skips, on Python 3.11.15 and 3.13.13; Docker runs
407 with four documented image-library skips. The tools received independent read-only review.
The full RC2 positive build/verifier, final-head CI, PDF/media/access checks and named human
playback are pending. Preserve failed/unverified attempts and refuse a readiness claim until
the required evidence exists. See the [validation record](../../docs/course/emmanuel-submission-validation.md).
