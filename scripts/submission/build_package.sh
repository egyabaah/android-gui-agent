#!/usr/bin/env bash
# Build a NEW Series4 package; historical tools/outputs are retained separately.
# Usage: build_package.sh <repo> <version> <staged dir> <out dir>
# <staged dir> holds 01_presentation_2026-10-09.pdf, 06_git-repository-v1.4.7.bundle, demo/ (clips +
# MANIFEST.csv), videos/videos-*.zip and series4-evidence.json (see scripts/submission/README.md).
set -euo pipefail
repo=$(realpath "$1"); version=$2; staged=$(realpath "$3"); out=$(realpath "$4")
here=$(dirname "$(realpath "$0")")
top=AgenticAI_GroupProject_AndroidWorld
pkg="$out/$top"

test "$(git -C "$repo" rev-parse HEAD)" = "$(git -C "$repo" rev-parse "$version^{commit}")" || { echo "HEAD is not $version" >&2; exit 1; }
test "$(git -C "$repo" branch --show-current)" = test/emmanuel-submission || { echo "unexpected candidate branch" >&2; exit 1; }
test -z "$(git -C "$repo" status --porcelain)" || { echo "source tree is dirty" >&2; exit 1; }
: "${CANDIDATE_COMMIT:?record the reviewed full archive commit}"
test "$(git -C "$repo" rev-parse HEAD)" = "$CANDIDATE_COMMIT" || { echo "candidate commit mismatch" >&2; exit 1; }
: "${CANDIDATE_SOURCE_SHA256:?record the reviewed full source hash}"
: "${PACKAGING_PYTHON:?use the prepared packaging interpreter}"
: "${MEMBERS_TSV:?private roster path required}"
actual=$(cd "$repo" && "$PACKAGING_PYTHON" -B -c 'import sys; sys.path.insert(0, "src"); from gui_agent.runner import source_hash; print(source_hash())')
test "$actual" = "$CANDIDATE_SOURCE_SHA256" || { echo "candidate source mismatch" >&2; exit 1; }
PYTHONPATH="$repo/src" "$PACKAGING_PYTHON" -B "$here/preflight.py" "$repo" "$version" "$staged"
# A verified asset-download index is prepared only after the private evidence release exists.
test -f "$staged/series4-evidence.json" || { echo "Series4 downloaded-asset evidence is missing" >&2; exit 1; }
test ! -e "$pkg" && test ! -e "$out/${top}_$version.zip" || { echo "refusing to replace an existing package" >&2; exit 1; }
mkdir -p "$pkg/04_videos" "$pkg/05_source-code"
work=$(mktemp -d)
trap 'rm -rf "$work"' EXIT

# 01: preserve the exact historical 29-page deck, including its two errata pages.
cp "$staged/01_presentation_2026-10-09.pdf" "$pkg/01_presentation_2026-10-09.pdf"
# Its unchanged errata names the historical bundle, retained alongside the candidate bundle.
cp "$staged/06_git-repository-v1.4.7.bundle" "$pkg/06_git-repository-v1.4.7.bundle"

# 03-06: demo clips, videos unpacked, the source tree, the history.
cp -r "$staged/demo" "$pkg/03_demo"
for zip in "$staged"/videos/videos-*.zip; do
    name=$(basename "$zip" .zip); name=${name#videos-}
    mkdir "$pkg/04_videos/$name" && unzip -q "$zip" -d "$pkg/04_videos/$name"
done
git -C "$repo" archive "$version" | tar -x -C "$pkg/05_source-code"
# HEAD first, so that `git clone <bundle> agent` checks out the tag; then main and the release tags.
git -C "$repo" bundle create "$pkg/06_git-repository-$version.bundle" HEAD refs/heads/test/emmanuel-submission main $(git -C "$repo" tag -l 'v*') refs/tags/series4-runtime-v1.5.0-rc.2 refs/tags/series4-evidence-v1.5.0-rc.2 2>/dev/null
git -C "$repo" bundle verify "$pkg/06_git-repository-$version.bundle" >/dev/null 2>&1
cp "$staged/series4-evidence.json" "$pkg/08_series4_evidence.json"

# 00: this page from the tag, with names and student numbers.
git -C "$repo" show "$version:SUBMISSION.md" >"$work/SUBMISSION.md"
"$PACKAGING_PYTHON" -I "$here/render_cover.py" "$work/SUBMISSION.md" "$MEMBERS_TSV" "$work/cover.html"
chromium --headless --disable-gpu --no-pdf-header-footer --print-to-pdf="$pkg/00_START_HERE.pdf" "$work/cover.html" 2>/dev/null

# 02: the report; the architecture diagram drawn top to bottom to fit a portrait page.
awk '/^```mermaid/{f=1;next} f&&/^```/{exit} f' "$pkg/05_source-code/docs/architecture.md" | sed '1s/flowchart LR/flowchart TD/' >"$work/arch.mmd"
echo '{"executablePath":"/usr/bin/chromium","args":["--no-sandbox"]}' >"$work/puppeteer.json"
PUPPETEER_SKIP_DOWNLOAD=1 npx -y @mermaid-js/mermaid-cli@11.12.0 -q -p "$work/puppeteer.json" -i "$work/arch.mmd" -o "$work/arch.png" -b white -s 2
"$PACKAGING_PYTHON" -I "$here/build_report.py" "$pkg/05_source-code" "$pkg/04_videos" "$MEMBERS_TSV" "$version" "$work/arch.png" "$pkg/02_report.pdf"

"$PACKAGING_PYTHON" -I "$here/build_supplement.py" "$pkg/05_source-code/docs/post-presentation-extension-2026-10-15.md" "$pkg/07_post_presentation_extension.pdf"

(cd "$pkg" && find . -type f ! -name SHA256SUMS.txt | sed 's|^\./||' | LC_ALL=C sort | xargs -d '\n' sha256sum >SHA256SUMS.txt)
(cd "$out" && zip -q -9 -r -X -n .zip:.mp4:.bundle:.pdf:.jpg:.png:.gif "${top}_$version.zip" "$top")
ls -l "$out/${top}_$version.zip"
