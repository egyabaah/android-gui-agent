"""Render the repository's main documents into one report PDF for the Moodle package.

Run: python -I build_report.py <source tree> <videos dir> <members.tsv> <version> <diagram.png> <out.pdf>

<source tree> is the repository at the tag (the package's 05_source-code/); <videos dir> is the
package's 04_videos/ with one MANIFEST.csv per folder. Sections 1-5 are the repository's documents
with their text unchanged; only links change, because a reader of the PDF has no access to the
private repository: links between included documents jump inside the PDF, other repository files
are named by their path, and video links name the copy in 04_videos/.
"""

import csv
import html
import json
import posixpath
import re
import shutil
import subprocess
import sys
import tempfile
import unicodedata
from pathlib import Path

from markdown_it import MarkdownIt
from mdit_py_plugins.anchors import anchors_plugin
from playwright.sync_api import sync_playwright
from pypdf import PdfReader, PdfWriter

sys.path.insert(0, str(Path(__file__).resolve().parent))
from package_checks import episode_pages

tree, videos, members_path = Path(sys.argv[1]).resolve(), Path(sys.argv[2]).resolve(), Path(sys.argv[3])
version, diagram, out = sys.argv[4], Path(sys.argv[5]).resolve(), Path(sys.argv[6]).resolve()
REPO = "https://github.com/felixapel/agentic-ai-group-project"
RELEASE_VIDEOS = {
    "v1.0.0": "04_videos/v1.0.0-final/",
    "v1.1.0": "04_videos/v1.1.0-series2/",
    "v1.4.1": "04_videos/v1.4.1-series3/",
}
evidence = json.loads((videos.parent / "08_series4_evidence.json").read_text())
asset_urls = {asset["url"] for asset in evidence["assets"]}

SECTIONS = [
    ("1", "Overview and use case", [("README.md", "## Find everything")]),
    (
        "2",
        "Current candidate design and implementation",
        [("docs/architecture.md", None), ("docs/model-card.md", None)],
    ),
    (
        "2a",
        "Candidate verification and unverified exploration",
        [("docs/emmanuel-submission-validation.md", None), ("docs/osmand-exploration.md", None)],
    ),
    ("3", "Historical evaluation setup and requirements", [("docs/evaluation.md", None)]),
    ("4", "Historical results", [("docs/results.md", None)]),
    ("5", "Historical failures and findings", [("docs/failure-analysis.md", None)]),
    (
        "6",
        "Series 4: candidate evidence and comparison",
        [("docs/series4-protocol.md", None), ("docs/generated/series4-comparison/comparison.md", None)],
    ),
]
RUN_LOGS = [
    ("A.1", "v1.0.0 final study: 18 episodes, seeds 201–203", "results"),
    ("A.2", "Series 2, final: the same 18 cases after the fix", "results/series2/final"),
    ("A.3", "Series 2, confirmation: seeds 301–303", "results/series2/confirmation"),
    ("A.4", "Series 3, final: the same 18 cases with memory and a completion gate", "results/series3/final"),
    ("A.5", "Series 3, confirmation: seeds 301–303", "results/series3/confirmation"),
    ("A.6", "Development runs with Claude Haiku 5.5 (not counted)", "results/development"),
    ("A.7", "Series 4, standard final: 24 candidate episodes", "results/series4/final"),
    ("A.8", "Series 4, composite confirmation: 6 candidate episodes", "results/series4/confirmation"),
    ("A.9", "Series 4, OsmAnd final: 6 candidate episodes at the longer budget", "results/series4/osmand"),
]
EPISODE_DIRS = [
    "results/episodes/final",
    "results/series2/episodes/final",
    "results/series2/episodes/confirmation",
    "results/series3/episodes/final",
    "results/series3/episodes/confirmation",
]
DEMO_EPISODE = "results/episodes/final/MarkorCreateNote-203-baseline.md"

members = [line.split("\t") for line in members_path.read_text(encoding="utf-8").splitlines() if line.strip()]
assert len(members) == 5 and all(re.fullmatch(r"\d{8}", number) for _, number in members), (
    "private roster is invalid"
)

# Every video copy in the package, by the attempt it records and by its original release asset.
video_by_attempt, video_by_asset = {}, {}
for manifest in sorted(videos.glob("*/MANIFEST.csv")):
    for row in csv.DictReader(manifest.open(encoding="utf-8")):
        path = f"04_videos/{manifest.parent.name}/{row['copy_file']}"
        video_by_attempt[row["attempt_id"]] = path
        video_by_asset[row["original_asset"]] = path
for asset in evidence["assets"]:
    if asset["kind"] == "recording":
        for attempt_id in asset["attempt_ids"]:
            video_by_attempt[attempt_id] = f"[video (private download)]({asset['url']})"

md = MarkdownIt("gfm-like", {"html": True, "linkify": False}).use(anchors_plugin, max_level=6)


def doc_id(path):
    return re.sub(r"[^a-z0-9]+", "-", path.lower()).strip("-")


def render(path, text):
    """Markdown to HTML; headings one level down, ids prefixed with the document's id."""
    body = md.render(text)
    body = re.sub(r"<(/?)h([1-5])", lambda m: f"<{m.group(1)}h{int(m.group(2)) + 1}", body)
    return re.sub(
        r'(<h[2-6][^>]*) id="([^"]+)"', lambda m: f'{m.group(1)} id="{doc_id(path)}--{m.group(2)}"', body
    )


# Appendix B: the demo episode and every counted episode that did not pass.
failed = []
for folder in EPISODE_DIRS:
    for page in sorted((tree / folder).glob("*.md")):
        if page.name == "README.md":
            continue
        verdict = re.search(r"^\| (PASS|PARTIAL|FAIL)\b", page.read_text(encoding="utf-8"), flags=re.M)
        assert verdict, page
        if verdict.group(1) != "PASS":
            failed.append(page.relative_to(tree).as_posix())
assert len(failed) == 7, f"Appendix B's introduction counts 7 failed episodes, found {failed}"
comparison = json.loads((tree / "docs/generated/series4-comparison/comparison.json").read_text())
new_failed = [
    p.relative_to(tree).as_posix()
    for p in episode_pages(tree / "results/series4", comparison["candidate"]["rows"])
]
episodes = [DEMO_EPISODE, *failed, *new_failed]

# A PDF shows only an animation's first frame (the home screen): show four frames of the README's
# demo GIF side by side instead, and name the full clip.
work = Path(tempfile.mkdtemp())
subprocess.run(
    ["magick", str(tree / "docs/assets/demo-markor.gif"), "-coalesce", str(work / "f-%03d.png")], check=True
)
frames = sorted(work.glob("f-*.png"))
strip = work / "demo-strip.png"
subprocess.run(
    [
        "magick",
        "montage",
        *(str(frames[i]) for i in (24, 72, 120, -1)),
        "-tile",
        "4x1",
        "-geometry",
        "+8+0",
        str(strip),
    ],
    check=True,
)
demo_clip = next((videos.parent / "03_demo").glob("demo-1_*.mp4")).name
DEMO_STRIP = (
    f'<img src="{strip.as_uri()}" class="strip" alt="Four frames of the demo: Markor opens, the file is named, the text is typed, the note is saved"><br>'
    f'<sub>Four frames of the README\'s animation; the full episode is <span class="file">03_demo/{demo_clip}</span>.</sub><br>'
)

# Pass 1: render every included document, so that links can be checked against real anchors.
docs = {}
for _, _, sources in SECTIONS:
    for path, stop in sources:
        text = (tree / path).read_text(encoding="utf-8")
        if stop:
            text = text[: text.index("\n" + stop)]
        if path == "README.md":
            text, count = re.subn(r'<img src="docs/assets/demo-markor\.gif"[^>]*>\s*<br>', DEMO_STRIP, text)
            assert count == 1, "README demo GIF not found"
        if path == "docs/architecture.md":
            text = re.sub(
                r"```mermaid\n.*?```",
                f'<p class="diagram"><img src="{diagram.as_uri()}" alt="The step loop"></p>',
                text,
                count=1,
                flags=re.S,
            )
        docs[path] = render(path, text)
for path in episodes:
    docs[path] = render(path, (tree / path).read_text(encoding="utf-8"))
anchor_of = {path: doc_id(path) for path in docs}
for _, _, folder in RUN_LOGS:
    anchor_of[f"{folder}/run-log.md"] = anchor_of[f"{folder}/summary.md"] = doc_id(folder + "/run-log")
all_ids = set(anchor_of.values()) | {i for body in docs.values() for i in re.findall(r' id="([^"]+)"', body)}


def plain(fragment):
    return html.unescape(re.sub(r"<[^>]+>", "", fragment))


def rewrite(path, body):
    """Make every link usable without the private repository."""

    def link(m):
        href, text = html.unescape(m.group(1)), m.group(3)
        if href in asset_urls:
            return m.group(0)
        if href.startswith(REPO):
            download = re.match(r"/releases/download/([^/]+)/([^#?]+)", href[len(REPO) :])
            if download and download.group(2) in video_by_asset:
                return f'{text} (<span class="file">{video_by_asset[download.group(2)]}</span>)'
            if download:
                return f"{text} (release {download.group(1)}, not in this upload)"
            release = re.match(r"/releases/tag/([^/#?]+)$", href[len(REPO) :])
            if release and release.group(1) in RELEASE_VIDEOS:
                return f'{text} (its videos: <span class="file">{RELEASE_VIDEOS[release.group(1)]}</span>)'
            return text
        if re.match(r"[a-z]+:", href):
            return m.group(0)
        target, _, anchor = href.partition("#")
        target = posixpath.normpath(posixpath.join(posixpath.dirname(path), target)) if target else path
        if target in anchor_of:
            inner = f"{doc_id(target)}--{anchor}"
            return f'<a href="#{inner if anchor and inner in all_ids else anchor_of[target]}">{text}</a>'
        if plain(text).startswith("←"):
            return ""
        if posixpath.basename(target) in plain(text):
            return f'<span class="file">{text}</span>'
        return f'{text} <span class="path">({target})</span>'

    body = re.sub(r'<a href="([^"]*)"([^>]*)>(.*?)</a>', link, body, flags=re.S)
    body = re.sub(r'<img[^>]*src="https?://github\.com/felixapel[^"]*"[^>]*>', "", body)

    def image(m):
        src = m.group(2)
        if re.match(r"[a-z]+:", src):
            return m.group(0)
        image_path = tree / posixpath.normpath(posixpath.join(posixpath.dirname(path), src))
        if image_path.suffix == ".jpg":
            # The contact sheets print at about 180 mm wide: 1300 px is enough, and keeps the zip under 100 MB.
            small = work / "sheets" / f"{doc_id(path)}.jpg"
            small.parent.mkdir(exist_ok=True)
            subprocess.run(
                ["magick", str(image_path), "-resize", "1300x>", "-quality", "80", str(small)], check=True
            )
            image_path = small
        return f'{m.group(1)}"{image_path.as_uri()}"'

    return re.sub(r'(<img[^>]*?src=)"([^"]+)"', image, body)


def run_log(folder):
    """The summary and the run log of one report, with each recording named by its copy in 04_videos/."""
    summary = (tree / folder / "summary.md").read_text(encoding="utf-8")
    summary = "\n".join(line for line in summary.splitlines() if not line.startswith("# "))
    log = (tree / folder / "run-log.md").read_text(encoding="utf-8")
    log = "\n".join(line for line in log.splitlines() if not line.startswith("# "))
    missing = []

    def video(m):
        copy = video_by_attempt.get(m.group(1))
        if copy is None:
            missing.append(m.group(1))
            return m.group(0)
        return copy

    log = re.sub(r"[0-9a-f]{32}/attempts/([0-9a-f]{32})/recording\.webm", video, log)
    assert not missing, f"{folder}: no video copy for {missing}"
    return md.render(summary), md.render(log)


title = "A GUI agent for AndroidWorld: UNVALIDATED CANDIDATE"
parts = [
    '<section class="title">',
    f"<h1>{html.escape(title)}</h1>",
    "<p class='sub'>TUM Agentic AI block course · group project · presented on 9 October 2026</p>",
    "<table class='members'><tr><th>Group member</th><th>Student number</th></tr>",
    *(f"<tr><td>{html.escape(name)}</td><td>{number}</td></tr>" for name, number in members),
    "</table>",
    f"<p>Built from tag <code>{version}</code> of the project repository (in this upload: "
    "<span class='file'>05_source-code/</span>). Sections 1–2a describe the current candidate and its evidence limits. Sections 3–5 retain the historical study. Section 6 and the separately labelled run logs describe Series 4. "
    "Appendix A collects the summaries and run logs written by <code>gui-agent report</code>, in the course's run-log format. "
    "Appendix B shows the demo episode and every counted episode that did not pass, step by step, with the screens the model saw.</p>",
    "<p><b>Links.</b> Blue links jump inside this report. Grey names are files: <span class='file'>04_videos/…</span> "
    "is in this upload, every other path is in <span class='file'>05_source-code/</span>. Issues, pull requests and "
    "releases of the private GitHub repository appear as plain text. Series 4 evidence links are checked private downloads; repository access is required.</p>",
    "<h2>Series 4 evidence downloads</h2><ul>",
    *(
        f"<li><a href='{html.escape(asset['url'])}'>{html.escape(asset['name'])}</a> · SHA-256 <code>{asset['sha256']}</code></li>"
        for asset in evidence["assets"]
    ),
    "</ul>",
    "<h2 class='toc-title'>Contents</h2><ol class='toc'>",
]
for number, name, sources in SECTIONS:
    parts.append(
        f"<li><a href='#section-{number}'>{number} {html.escape(name)}</a> <span class='path'>({', '.join(p for p, _ in sources)})</span></li>"
    )
parts.append("<li><a href='#appendix-a'>A Run logs</a><ol>")
parts += [
    f"<li><a href='#{doc_id(folder + '/run-log')}'>{number} {html.escape(name)}</a></li>"
    for number, name, folder in RUN_LOGS
]
parts.append(
    "</ol></li><li><a href='#appendix-b'>B Trajectories: the demo episode and every counted failure</a><ol>"
)
parts += [
    f"<li><a href='#{anchor_of[path]}'>B.{i} {html.escape(path)}</a></li>"
    for i, path in enumerate(episodes, 1)
]
parts.append("</ol></li></ol></section>")

for number, name, sources in SECTIONS:
    parts.append(f"<section class='part'><h1 id='section-{number}'>{number} {html.escape(name)}</h1>")
    for path, stop in sources:
        source = f"{path}, up to “{stop.lstrip('# ')}”" if stop else path
        parts.append(
            f"<div id='{anchor_of[path]}' class='source'>Source: {html.escape(source)}</div>{rewrite(path, docs[path])}"
        )
    parts.append("</section>")

parts.append("<section class='wide'><h1 id='appendix-a'>A Run logs</h1>")
parts.append(
    "<p class='note'>One row per episode, as written by <code>gui-agent report</code>. Here the <code>recording</code> column names the "
    "video in this upload; the repository's run logs name the original recording "
    "(<code>&lt;collection&gt;/attempts/&lt;attempt&gt;/recording.webm</code>, attached to the GitHub releases). "
    "Each row's step-by-step page is in <span class='file'>05_source-code/results/…/episodes/</span> under the video's name without its prefix.</p>"
)
for number, name, folder in RUN_LOGS:
    summary, log = run_log(folder)
    parts.append(
        f"<div class='runlog'><h2 id='{doc_id(folder + '/run-log')}'>{number} {html.escape(name)}</h2>"
        f"<div class='source'>Source: {folder}/summary.md and {folder}/run-log.md</div>"
        f"<h3>Summary</h3>{summary}<h3>Run log</h3>{log}</div>"
    )
parts.append("</section>")

parts.append(
    "<section class='part'><h1 id='appendix-b'>B Trajectories: the demo episode and every counted failure</h1>"
)
parts.append(
    "<p class='note'>The demo episode (slide 12), then each counted episode whose verifier score is below 1: the six composite "
    "episodes of v1.0.0 (PARTIAL) and the one failure of series 2. Series 3 had none. All non-PASS Series 4 pages follow, including UNVERIFIED attempts if any. These are the repository's episode pages; "
    "the contact sheet shows every screen the model saw, numbered by step.</p>"
)
for i, path in enumerate(episodes, 1):
    parts.append(
        f"<div class='episode'><div id='{anchor_of[path]}' class='source'>B.{i} · Source: {path}</div>{rewrite(path, docs[path])}</div>"
    )
parts.append("</section>")

css = """
@page { size: A4; margin: 16mm 15mm 18mm; }
@page wide { size: A4 landscape; margin: 12mm 11mm 16mm; }
body { font-family: "Noto Sans", "Liberation Sans", sans-serif; font-size: 9.2pt; line-height: 1.42; color: #161616; }
h1 { color: #0C4AC4; font-size: 18pt; margin: 0 0 8pt; break-before: page; }
.title h1 { break-before: auto; font-size: 22pt; margin-top: 30mm; }
h2 { color: #0C4AC4; font-size: 13pt; margin: 16pt 0 5pt; border-bottom: 1px solid #c9d5ee; padding-bottom: 2pt; }
h3 { font-size: 11pt; margin: 12pt 0 4pt; }
h4, h5, h6 { font-size: 9.8pt; margin: 9pt 0 3pt; }
h2, h3, h4, h5, h6 { break-after: avoid; }
p { margin: 4pt 0 6pt; }
a { color: #0C4AC4; text-decoration: none; }
table { border-collapse: collapse; width: 100%; margin: 5pt 0 9pt; font-size: 8.2pt; }
th, td { border: 1px solid #c9d5ee; padding: 2.5pt 4pt; vertical-align: top; text-align: left; }
th { background: #eef3fc; }
tr, pre, img { break-inside: avoid; }
code { font-family: "DejaVu Sans Mono", monospace; font-size: 7.8pt; background: #f2f4f8; padding: 0 1.5pt; overflow-wrap: anywhere; }
pre { background: #f2f4f8; padding: 6pt 8pt; border-radius: 3pt; font-size: 7.8pt; line-height: 1.35; white-space: pre-wrap; }
pre code { background: none; padding: 0; }
blockquote { margin: 6pt 0; padding: 2pt 10pt; border-left: 3px solid #c9d5ee; color: #333; }
img { max-width: 100%; }
.diagram { text-align: center; } .diagram img { width: 76%; }
.strip { width: 150mm; }
.sub { color: #444; font-size: 11pt; margin-bottom: 14pt; }
.members { width: 70%; font-size: 10pt; margin: 10pt 0 16pt; }
.toc-title { border: none; margin-top: 18pt; }
.toc, .toc ol { margin: 2pt 0; padding-left: 16pt; } .toc li { margin: 2pt 0; }
.toc { list-style: none; padding-left: 0; } .toc ol { list-style: none; }
.source { color: #666; font-size: 7.8pt; margin: 2pt 0 6pt; padding-top: 4pt; }
.file { font-family: "DejaVu Sans Mono", monospace; font-size: 7.8pt; color: #555; overflow-wrap: anywhere; }
.path { color: #777; font-size: 7.6pt; overflow-wrap: anywhere; }
.note { color: #333; font-size: 8.6pt; }
.wide { page: wide; }
.wide table { font-size: 6.6pt; } .wide th, .wide td { padding: 1.6pt 2.6pt; }
.runlog { break-before: page; } .runlog:first-of-type { break-before: auto; }
.wide h2 { margin-top: 4pt; }
.episode { break-before: page; } .episode table { font-size: 7.4pt; }
.episode img { max-height: 120mm; display: block; margin: 4pt auto; }
"""
document = f"<!doctype html><html lang='en'><head><meta charset='utf-8'><title>{html.escape(title)}</title><style>{css}</style></head><body>{''.join(parts)}</body></html>"
broken = sorted(
    {
        h
        for h in re.findall(r'href="#([^"]+)"', document)
        if h not in all_ids | {f"section-{n}" for n, _, _ in SECTIONS} | {"appendix-a", "appendix-b"}
    }
)
assert not broken, f"internal links without a target: {broken}"
leaks = [
    u
    for u in re.findall(r'href="([^"]+)"', document)
    if u.startswith(REPO) and html.unescape(u) not in asset_urls
]
assert not leaks, leaks

page_html = work / "report.html"
page_html.write_text(document, encoding="utf-8")
printed = work / "report.pdf"
with sync_playwright() as p:
    browser = p.chromium.launch(executable_path="/usr/bin/chromium")
    page = browser.new_page()
    page.goto(page_html.as_uri(), wait_until="load")
    # Untagged: a tagged PDF is 1.6 MB larger, and the zip must stay under 100 MB. Chromium writes
    # bookmarks only for tagged PDFs, so they are added below from the headings' pages.
    page.pdf(
        path=str(printed),
        prefer_css_page_size=True,
        display_header_footer=True,
        header_template="<div></div>",
        footer_template=(
            "<div style='font-size:7px;width:100%;padding:0 12mm;color:#666;display:flex;justify-content:space-between'>"
            f"<span>{html.escape(title)} · {version}</span><span><span class='pageNumber'></span> / <span class='totalPages'></span></span></div>"
        ),
    )
    browser.close()

reader = PdfReader(printed)
# NFKC turns ligatures such as "ﬁ" back into letters.
page_text = [
    re.sub(r"\s+", " ", unicodedata.normalize("NFKC", page.extract_text() or "")) for page in reader.pages
]


def page_of(heading, start):
    """The first page from `start` on that shows the heading."""
    key = re.sub(r"\s+", " ", heading)[:32]
    found = next((i for i in range(start, len(page_text)) if key in page_text[i]), None)
    assert found is not None, f"heading not found: {heading}"
    return found


writer = PdfWriter(clone_from=reader)
writer.add_outline_item("Title page and contents", 0)
cursor = 1
for number, name, _ in SECTIONS:
    cursor = page_of(f"{number} {name}", cursor)
    writer.add_outline_item(f"{number} {name}", cursor)
cursor = page_of("A Run logs", cursor)
parent = writer.add_outline_item("A Run logs", cursor)
for number, name, _ in RUN_LOGS:
    cursor = page_of(f"{number} {name}", cursor)
    writer.add_outline_item(f"{number} {name}", cursor, parent=parent)
cursor = page_of("B Trajectories", cursor)
parent = writer.add_outline_item("B Trajectories: the demo episode and every counted failure", cursor)
for i, path in enumerate(episodes, 1):
    cursor = page_of(f"B.{i} · Source:", cursor)
    writer.add_outline_item(f"B.{i} {Path(path).stem}", cursor, parent=parent)
writer.add_metadata({"/Title": title, "/Author": ", ".join(name for name, _ in members)})
writer.page_mode = "/UseOutlines"
with out.open("wb") as handle:
    writer.write(handle)
shutil.rmtree(work)
print(f"report: {len(episodes)} episode pages, {len(RUN_LOGS)} run logs")
