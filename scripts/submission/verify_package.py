"""Check the one-zip Moodle package from scratch.

Run: python -I verify_package.py <package.zip> <repo> <version> <source hash> <presented.pdf> <members.tsv> <sums dir>
<sums dir> holds the release checksum files as sums-v1.0.0, sums-v1.1.0 and sums-v1.4.1.
Needs pypdf (uv run --with pypdf).
"""

import csv
import filecmp
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import unicodedata
import zipfile
from pathlib import Path

from pypdf import PdfReader

sys.path.insert(0, str(Path(__file__).resolve().parent))
from package_checks import (
    EVIDENCE_TAG,
    FREEZE_TAG,
    checksum_files,
    historical_files,
    private_values_absent,
    require_same_archive,
    suite_passed,
    zip_members,
)

package, repo, version, source = Path(sys.argv[1]), Path(sys.argv[2]), sys.argv[3], sys.argv[4]
presented, members_path, sums_dir = Path(sys.argv[5]), Path(sys.argv[6]), Path(sys.argv[7])
TOP = "AgenticAI_GroupProject_AndroidWorld"
VIDEO_FOLDERS = {"v1.0.0-final": 18, "v1.1.0-series2": 24, "v1.4.1-series3": 24, "development": 10}
failures = []
baseline = json.loads(Path(os.environ["CANDIDATE_BASELINE"]).read_text())
recordings_root = Path(os.environ["ORIGINAL_RECORDINGS_ROOT"])
expected_source = os.environ["CANDIDATE_SOURCE_SHA256"]
expected_tests = int(os.environ["CANDIDATE_EXPECTED_TESTS"])
staging = Path(os.environ["PACKAGE_STAGING"]).resolve()
evidence_index = json.loads((staging / "series4-evidence.json").read_text())
allowed_asset_urls = {a["url"] for a in evidence_index["assets"]}
assert source == expected_source and len(source) == 64


def check(ok, message):
    print(("ok   " if ok else "FAIL ") + message)
    if not ok:
        failures.append(message)


def sha256(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def run(*cmd, cwd=None):
    return subprocess.run(cmd, cwd=cwd, capture_output=True, text=True)


def duration(path):
    return float(
        run("ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(path)).stdout
    )


def pdf_text(path):
    """Text of every page; NFKC turns ligatures back into letters. pypdf, unlike pdftotext, keeps a hyphen at a line break."""
    return unicodedata.normalize(
        "NFKC", "\n".join(page.extract_text() or "" for page in PdfReader(path).pages)
    )


def squeeze(text):
    return re.sub(r"\s+", "", text)


def page_hashes(pdf, first, last, out):
    out.mkdir()
    rendered = run(
        "pdftoppm", "-r", "40", "-png", "-f", str(first), "-l", str(last), str(pdf), str(out / "p")
    )
    assert rendered.returncode == 0, "presentation rendering failed"
    return [sha256(path) for path in sorted(out.glob("p-*.png"))]


def same_tree(a, b):
    """Every file under a and b, compared by content."""
    files_a = {p.relative_to(a).as_posix() for p in a.rglob("*") if p.is_file()}
    files_b = {p.relative_to(b).as_posix() for p in b.rglob("*") if p.is_file()}
    differ = [f for f in files_a & files_b if not filecmp.cmp(a / f, b / f, shallow=False)]
    return files_a == files_b and not differ, sorted(files_a ^ files_b) + differ


members = [line.split("\t") for line in members_path.read_text(encoding="utf-8").splitlines() if line.strip()]
check(
    package.stat().st_size <= 100 * 1024 * 1024,
    f"package is {package.stat().st_size / 2**20:.1f} MiB (local limit 100 MiB; Moodle limit separate)",
)
preflight = run(
    sys.executable, "-B", str(Path(__file__).with_name("preflight.py")), str(repo), version, str(staging)
)
check(preflight.returncode == 0, "frozen runtime, comparison, history and downloaded-asset preflight passed")
if preflight.returncode:
    raise SystemExit("Refusing extraction while candidate preflight remains open.")
tmp = Path(os.environ["CANDIDATE_VERIFICATION_DIR"]).resolve()
tmp.mkdir(parents=True, exist_ok=False)
if True:
    with zipfile.ZipFile(package) as outer:
        zip_members(outer, TOP)
        check(outer.testzip() is None, "package zip is intact")
        names = [name for name in outer.namelist() if not name.endswith("/")]
        check(all(name.startswith(TOP + "/") for name in names), f"everything sits in one folder, {TOP}/")
        outer.extractall(tmp / "pkg")
    up = tmp / "pkg" / TOP
    top_level = sorted(p.name for p in up.iterdir())
    want = [
        "00_START_HERE.pdf",
        "01_presentation_2026-10-09.pdf",
        "02_report.pdf",
        "03_demo",
        "04_videos",
        "05_source-code",
        "06_git-repository-v1.4.7.bundle",
        f"06_git-repository-{version}.bundle",
        "07_post_presentation_extension.pdf",
        "08_series4_evidence.json",
        "SHA256SUMS.txt",
    ]
    check(top_level == sorted(want), f"top level: {top_level}")
    check(not any(p.suffix == ".zip" for p in up.rglob("*")), "no zip inside the package")
    files = {p.relative_to(up).as_posix() for p in up.rglob("*") if p.is_file()}
    checksum_files(up, (up / "SHA256SUMS.txt").read_text())
    check(True, f"complete contained checksum inventory matches all {len(files) - 1} other files")

    # 00: cover with names and student numbers that match the presented title slide.
    cover = run("pdftotext", "-layout", str(up / "00_START_HERE.pdf"), "-").stdout
    title = run("pdftotext", "-f", "1", "-l", "1", str(presented), "-").stdout
    check(len(members) == 5, f"{len(members)} members")
    for name, number in members:
        check(
            re.search(re.escape(name) + r"\s+" + number, cover) is not None,
            f"cover lists roster member {name} with matching private number",
        )
        check(
            number in title and name.split()[0] in title,
            f"presented title slide matches roster member {name}",
        )
    check(
        f"AgenticAI_GroupProject_AndroidWorld_{version}.zip" in cover and "Review it in ten minutes" in cover,
        "cover names the zip and opens with the review path",
    )
    check("not stored in the repository" not in cover, "cover has the table, not the repository's group line")
    named_in_cover = set(
        re.findall(
            r"0[2-7]_[A-Za-z0-9_./-]+?\.(?:pdf|mp4|md|bundle)", squeeze(pdf_text(up / "00_START_HERE.pdf"))
        )
    )
    missing = sorted(p for p in named_in_cover if not (up / p).is_file())
    check(
        len(named_in_cover) >= 4 and not missing,
        f"cover names {len(named_in_cover)} files, all present {missing or ''}",
    )

    # 01: the 27 presented slides unchanged, then the corrections naming this bundle.
    deck = up / "01_presentation_2026-10-09.pdf"
    check(len(PdfReader(deck).pages) == 29, "presentation has 29 pages")
    same = page_hashes(deck, 1, 27, tmp / "deck") == page_hashes(presented, 1, 27, tmp / "presented")
    check(
        same and len(list((tmp / "deck").glob("*.png"))) == 27,
        "pages 1-27 render identically to the presented deck",
    )
    errata = run("pdftotext", "-f", "28", "-l", "29", str(deck), "-").stdout
    check(errata.count("Corrections after the presentation") >= 2, "pages 28-29 are the corrections")
    check(
        "06_git-repository-v1.4.7.bundle" in errata and (up / "06_git-repository-v1.4.7.bundle").is_file(),
        "unchanged errata names the preserved historical bundle",
    )
    check(
        sha256(deck) == sha256(staging / deck.name),
        "entire 29-page historical presentation is byte-identical",
    )
    check(
        sha256(up / "06_git-repository-v1.4.7.bundle") == sha256(staging / "06_git-repository-v1.4.7.bundle"),
        "historical bundle unchanged",
    )
    supplement = pdf_text(up / "07_post_presentation_extension.pdf")
    check(
        "UNVALIDATED CANDIDATE" in supplement
        and "17 original commits" in supplement
        and f"{expected_tests} tests" in supplement,
        "separate supplement includes status, attribution and actual evidence",
    )
    check("UNVALIDATED CANDIDATE" in cover, "cover retains unvalidated status")

    # 02: the report: members, sections, run logs naming existing videos, no link to the private repository.
    report = PdfReader(up / "02_report.pdf")
    text = run("pdftotext", str(up / "02_report.pdf"), "-").stdout
    check(
        len(report.pages) > 40 and len(report.outline) >= 7,
        f"report: {len(report.pages)} pages, {len(report.outline)} top-level bookmarks",
    )
    check(
        all(name in text and number in text for name, number in members),
        "report title page lists every member with their number",
    )
    for heading in (
        "1 Overview and use case",
        "2 Current candidate design and implementation",
        "2a Candidate verification and unverified exploration",
        "3 Historical evaluation setup and requirements",
        "4 Historical results",
        "5 Historical failures and findings",
        "A Run logs",
        "B Trajectories",
    ):
        check(heading in text, f"report has '{heading}'")
    squeezed = squeeze(pdf_text(up / "02_report.pdf"))
    named = set(
        re.findall(
            r"04_videos/(?:v1\.0\.0-final|v1\.1\.0-series2|v1\.4\.1-series3|development)/[A-Za-z0-9_.-]+?\.mp4",
            squeezed,
        )
    )
    missing = sorted(p for p in named if not (up / p).is_file())
    check(
        len(named) >= 72 and not missing,
        f"report names {len(named)} distinct videos, all present {missing[:3] or ''}",
    )
    uris = [
        a.get_object().get("/A", {}).get("/URI", "")
        for page in report.pages
        for a in page.get("/Annots", []) or []
    ]
    check(
        not [
            u
            for u in uris
            if "felixapel/agentic-ai-group-project" in str(u) and str(u) not in allowed_asset_urls
        ],
        f"private links are limited to the checked Series4 asset URLs ({len(uris)} links)",
    )
    check(
        allowed_asset_urls <= {str(u) for u in uris},
        "report includes every checked private evidence download",
    )
    check(
        json.loads((up / "08_series4_evidence.json").read_text()) == evidence_index,
        "packaged asset index matches the checked staged index",
    )
    check(not [u for u in uris if str(u).startswith("file:")], "no link to a local file")

    # 03: demo clips from the videos in 04_videos/.
    for row in csv.DictReader((up / "03_demo" / "MANIFEST.csv").open()):
        clip, source_video = up / "03_demo" / row["clip"], up / row["source_video"]
        start, _, end = row["source_window"].split(" ")[0].partition("-")
        seconds = lambda stamp: int(stamp.split(":")[0]) * 60 + int(stamp.split(":")[1])  # noqa: E731
        ok = (
            clip.is_file()
            and source_video.is_file()
            and abs(duration(clip) - (seconds(end) - seconds(start))) <= 1.0
        )
        if row["note"].startswith("byte-identical"):
            ok = ok and clip.read_bytes() == source_video.read_bytes()
        check(
            ok,
            f"demo {row['clip'][:6]} (slide {row['slide']}): {duration(clip):.1f} s from {row['source_video']}",
        )

    # 04: videos match their manifests, the release checksums and the original durations.
    released = {}
    for release in ("v1.0.0", "v1.1.0", "v1.4.1"):
        for line in (sums_dir / f"sums-{release}").read_text().splitlines():
            digest, name = line.split(maxsplit=1)
            released[name.lstrip("*")] = digest
    attempt_folder = {path.name: path for path in recordings_root.glob("*/*/attempts/*")}
    check(
        sorted(p.name for p in (up / "04_videos").iterdir()) == sorted(VIDEO_FOLDERS),
        "04_videos has the four series folders",
    )
    for folder, count in VIDEO_FOLDERS.items():
        rows = list(csv.DictReader((up / "04_videos" / folder / "MANIFEST.csv").open()))
        mp4s = {p.name for p in (up / "04_videos" / folder).glob("*.mp4")}
        bad = []
        for row in rows:
            copy = up / "04_videos" / folder / row["copy_file"]
            original = attempt_folder[row["attempt_id"]] / "recording.webm"
            if (
                sha256(original) != row["original_sha256"]
                or sha256(copy) != row["copy_sha256"]
                or released.get(row["original_asset"]) != row["original_sha256"]
                or abs(duration(original) - float(row["duration_seconds"])) > 1.5
            ):
                bad.append(row["copy_file"])
        check(
            len(rows) == count and mp4s == {r["copy_file"] for r in rows} and not bad,
            f"04_videos/{folder}: {len(rows)} videos match manifest, release checksums and durations {bad or ''}",
        )

    # 05: the source tree is git archive of the tag; install, tests, plan, published reports rebuilt.
    archived = tmp / "archived"
    archived.mkdir()
    tarball = subprocess.run(
        ["git", "-C", str(repo), "archive", version], capture_output=True, check=True
    ).stdout
    subprocess.run(["tar", "-x", "-C", str(archived)], input=tarball, check=True)
    same, diff = same_tree(up / "05_source-code", archived)
    check(same, f"05_source-code is exactly git archive {version} {diff[:3] or ''}")
    require_same_archive(up / "05_source-code", archived)
    check(
        private_values_absent(up / "05_source-code", [number for _, number in members]),
        "all private roster numbers are absent from source (in-process scan)",
    )
    src = tmp / "src"
    shutil.copytree(up / "05_source-code", src)
    run("uv", "venv", "-q", "--python", "3.11", str(tmp / "venv"))
    python, agent = str(tmp / "venv/bin/python"), str(tmp / "venv/bin/gui-agent")
    check(
        run(
            "uv",
            "pip",
            "install",
            "-q",
            "--python",
            python,
            "-e",
            ".[anthropic]",
            "-r",
            "requirements/test-images.txt",
            cwd=src,
        ).returncode
        == 0,
        "extracted install with SDK/image dependencies works",
    )
    tests = run(python, "-B", "-m", "unittest", "discover", "-s", "tests", cwd=src)
    summary = [line for line in tests.stderr.splitlines() if line.startswith(("Ran ", "OK", "FAILED"))]
    check(suite_passed(tests.returncode, tests.stderr, expected_tests), f"tests: {' / '.join(summary)}")
    plan = run(agent, "plan", "--phase", "final", cwd=src)
    check(
        plan.returncode == 0 and "18 pending rows; 0 model/emulator calls" in plan.stdout,
        f"plan: {plan.stdout.strip()[:60]}",
    )
    for published, collections in (
        ("results", ["results/raw/d1e76b71df9d42839743a68054acd00a"]),
        ("results/series2/final", ["results/series2/raw/e4eb44fe099642b7888ed59b44ebd81b"]),
        ("results/series2/confirmation", ["results/series2/raw/5b32b52e28934c19936704c790aaf9cf"]),
        ("results/series3/final", ["results/series3/raw/0306b684c84144ccbd9214be4c15e260"]),
        ("results/series3/confirmation", ["results/series3/raw/e07c7619f8c04da19d46dbd2dc84085b"]),
        (
            "results/development",
            [
                f"results/raw/{c}"
                for c in (
                    "81c388b1f52e4f9fb063af3557d3e8b8",
                    "c9f2cad6f0544c5c9fe9a834d3753428",
                    "f903cf60b3964696a7f378e10ade33e9",
                )
            ],
        ),
    ):
        out = tmp / ("check-" + published.replace("/", "-"))
        out.mkdir()
        (out / "annotations.csv").write_bytes((src / published / "annotations.csv").read_bytes())
        generated = run(agent, "report", *collections, "--output-dir", str(out), cwd=src)
        check(generated.returncode == 0, f"report generator succeeded for {published}")
        same = generated.returncode == 0 and all(
            (out / name).read_bytes() == (src / published / name).read_bytes()
            for name in ("summary.md", "run-log.md", "index.json")
        )
        csv_same = (out / "index.csv").read_bytes().replace(b"\r\n", b"\n") == (
            src / published / "index.csv"
        ).read_bytes().replace(b"\r\n", b"\n")
        check(csv_same, f"CSV matches with only CRLF normalization for {published}")
        check(same, f"report rebuilt for {published}/ matches byte for byte")

    # 06: the documented clone lands on the tag; every tag and source hash as in the repository.
    clone = tmp / "agent"
    check(
        run("git", "clone", "-q", str(up / f"06_git-repository-{version}.bundle"), str(clone)).returncode
        == 0,
        "bundle clones",
    )
    head = run("git", "rev-parse", "HEAD", cwd=clone).stdout.strip()
    tagged = run("git", "rev-parse", f"{version}^{{commit}}", cwd=repo).stdout.strip()
    check(
        head == tagged == os.environ["CANDIDATE_COMMIT"]
        and run("git", "ls-files", cwd=clone).stdout.strip() != "",
        f"documented clone checks out {version} with its files",
    )
    tags = sorted(run("git", "tag", cwd=clone).stdout.split())
    expected_tags = [
        "v1.0.0",
        "v1.1.0",
        "v1.2.0",
        "v1.3.0",
        "v1.3.1",
        "v1.4.0",
        "v1.4.1",
        "v1.4.2",
        "v1.4.3",
        "v1.4.4",
        "v1.4.5",
        "v1.4.6",
        "v1.4.7",
        "v1.5.0-rc.1",
        FREEZE_TAG,
        EVIDENCE_TAG,
        version,
    ]
    check(tags == sorted(expected_tags), f"bundle tags {tags}")
    moved = [
        t
        for t in expected_tags
        if run("git", "rev-parse", t, cwd=clone).stdout != run("git", "rev-parse", t, cwd=repo).stdout
    ]
    check(not moved, f"every tag points where it points in the repository {moved or ''}")
    historical_hashes = [
        ("v1.0.0", json.loads((repo / "data/final_inputs.json").read_text())["source_sha256"]),
        ("v1.1.0", json.loads((repo / "data/series2_final_inputs.json").read_text())["source_sha256"]),
        ("v1.4.0", json.loads((repo / "data/series3_final_inputs.json").read_text())["source_sha256"]),
    ]
    for tag, expected_hash in [*historical_hashes, ("v1.4.7", historical_hashes[-1][1]), (version, source)]:
        assert run("git", "checkout", "-q", tag, cwd=clone).returncode == 0
        got = run(
            sys.executable,
            "-B",
            "-c",
            "import sys; sys.path.insert(0, 'src'); from gui_agent import runner; print(runner.source_hash())",
            cwd=clone,
        ).stdout.strip()
        check(got == expected_hash, f"{tag} full source hash {got}")
    original_commits = baseline["emmanuel_commits"].splitlines()
    for original in original_commits:
        sha = original.split()[0]
        kept = run("git", "show", "-s", "--format=%H %an <%ae> %s", sha, cwd=clone)
        ancestor = run("git", "merge-base", "--is-ancestor", sha, f"{version}^{{commit}}", cwd=clone)
        check(
            kept.returncode == 0 and kept.stdout.strip() == original and ancestor.returncode == 0,
            f"original Emmanuel commit preserved with authorship: {sha}",
        )
    check(len(original_commits) == 17, "exactly 17 original Emmanuel commits checked")
    historical_files(up / "05_source-code", baseline)
    check(
        True, "all 455 historical file hashes retained; only declared Series4 data/results additions allowed"
    )
    check(
        run("git", "rev-parse", f"{version}:docs/slides", cwd=clone).stdout.strip()
        == baseline["trees"]["docs/slides"],
        "historical slides tree unchanged",
    )
    check(
        run("git", "rev-parse", "refs/remotes/origin/main", cwd=clone).stdout.strip()
        == "7e495289d9df86270f85ce7a6bb766994070fa25",
        "historical main retained",
    )
    assert run("git", "checkout", "-q", version, cwd=clone).returncode == 0
    # Only public object IDs enter argv. Private values stay in this process.
    needles = [number.encode() for _, number in members]
    objects = run("git", "rev-list", "--objects", "--all", cwd=clone)
    check(
        objects.returncode == 0 and bool(objects.stdout.strip()), "Git history object inventory is available"
    )
    clean_history = objects.returncode == 0
    for object_id in {line.split()[0] for line in objects.stdout.splitlines()}:
        kind = run("git", "cat-file", "-t", object_id, cwd=clone)
        if kind.returncode:
            clean_history = False
            break
        if kind.stdout.strip() in ("blob", "commit", "tag"):
            content = subprocess.run(["git", "cat-file", "-p", object_id], cwd=clone, capture_output=True)
            if content.returncode or any(needle in content.stdout for needle in needles):
                clean_history = False
                break
    check(clean_history, "all private roster numbers are absent from Git history (in-process scan)")

(tmp / "result.json").write_text(
    json.dumps(
        {
            "status": "PASS" if not failures else "FAIL",
            "failures": failures,
            "candidate_commit": tagged,
            "source_sha256": source,
            "zip_sha256": sha256(package),
            "zip_bytes": package.stat().st_size,
        },
        indent=2,
    )
    + "\n"
)
print("\nRESULT:", "PASS" if not failures else f"FAIL ({len(failures)})")
sys.exit(1 if failures else 0)
