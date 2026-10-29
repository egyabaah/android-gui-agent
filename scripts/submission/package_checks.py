"""Shared offline guards for the submission builder and verifier.

Private roster values remain in process memory, never command arguments or diagnostics.
The baseline is the original inventory, not a new inventory made from the candidate.
"""

import hashlib
import re
import stat
import zipfile
from pathlib import Path, PurePosixPath

MANIFESTS = (
    "data/series4_final_inputs.json",
    "data/series4_confirmation_inputs.json",
    "data/series4_osmand_inputs.json",
)
FREEZE_TAG = "series4-runtime-v1.5.0-rc.2"
EVIDENCE_TAG = "series4-evidence-v1.5.0-rc.2"
FINAL_TAG = "v1.5.0-rc.2"


def historical_files(root, baseline):
    """Keep every inventoried byte; additions in data/results/slides are Series4 only."""
    root = Path(root)
    recorded = baseline["tracked_file_sha256"]
    for name, digest in recorded.items():
        path = root / name
        if not path.is_file() or hashlib.sha256(path.read_bytes()).hexdigest() != digest:
            raise ValueError(f"Historical file is missing or changed: {name}")
    allowed = {name for p in MANIFESTS for name in (p, p + ".sha256")}
    for folder in ("data", "results", "docs/slides"):
        for path in (root / folder).rglob("*"):
            if not path.is_file():
                continue
            name = path.relative_to(root).as_posix()
            if name not in recorded and name not in allowed and not name.startswith("results/series4/"):
                raise ValueError(f"Unexpected addition outside the Series4 evidence: {name}")


def private_values_absent(root, values):
    """Scan binary/text files without placing private values in subprocess argv."""
    needles = [value.encode("utf-8") for value in values]
    return all(
        not any(needle in path.read_bytes() for needle in needles)
        for path in Path(root).rglob("*")
        if path.is_file()
    )


def suite_passed(returncode, stderr, expected_count):
    lines = stderr.splitlines()
    return (
        returncode == 0
        and any(re.fullmatch(rf"Ran {expected_count} tests in .+", line) for line in lines)
        and "OK" in lines
        and not any("skipped" in line for line in lines)
    )


def zip_members(archive, top):
    """Validate paths before extractall, including aliases, duplicate entries and symlinks."""
    names = archive.namelist()
    normalized = set()
    for entry in archive.infolist():
        path = PurePosixPath(entry.filename)
        key = path.as_posix()
        mode = entry.external_attr >> 16
        if (
            path.is_absolute()
            or not path.parts
            or path.parts[0] != top
            or ".." in path.parts
            or "\\" in entry.filename
            or key in normalized
            or stat.S_ISLNK(mode)
        ):
            raise ValueError("ZIP has an unsafe or duplicate member.")
        normalized.add(key)
    return names


def checksum_files(root, text):
    """Validate the complete checksum inventory before reading any listed file."""
    root = Path(root).resolve()
    listed = {}
    for line in text.splitlines():
        digest, name = line.split("  ", 1)
        relative = PurePosixPath(name)
        if (
            relative.is_absolute()
            or ".." in relative.parts
            or "\\" in name
            or relative.as_posix() != name
            or name in listed
            or not re.fullmatch(r"[a-f0-9]{64}", digest)
        ):
            raise ValueError("Invalid checksum inventory path or digest.")
        listed[name] = digest
    actual = {p.relative_to(root).as_posix() for p in root.rglob("*") if p.is_file()} - {"SHA256SUMS.txt"}
    if listed.keys() != actual:
        raise ValueError("Checksum inventory differs from package files.")
    for name, digest in listed.items():
        path = root / name
        if not path.resolve().is_relative_to(root) or path.is_symlink():
            raise ValueError("Checksum path escapes the package.")
        if hashlib.sha256(path.read_bytes()).hexdigest() != digest:
            raise ValueError("Package checksum differs.")


def require_same_archive(actual, expected):
    def files(root):
        return {p.relative_to(root).as_posix(): p for p in Path(root).rglob("*") if p.is_file()}

    actual, expected = files(actual), files(expected)
    if actual.keys() != expected.keys() or any(
        actual[n].read_bytes() != expected[n].read_bytes() for n in actual
    ):
        raise ValueError("Extracted source differs from the immutable git archive; installation refused.")


def report_files(generated, published):
    for name in ("summary.md", "run-log.md", "index.json", "index.csv"):
        a, b = (Path(generated) / name).read_bytes(), (Path(published) / name).read_bytes()
        if name == "index.csv":
            a, b = a.replace(b"\r\n", b"\n"), b.replace(b"\r\n", b"\n")
        if a != b:
            raise ValueError(f"Generated report differs: {name}")


def episode_pages(root, rows):
    """Require all counted episode pages with matching official outcomes and attempt IDs."""
    expected, failures = set(), []
    for row in rows:
        path = Path(root) / "episodes" / row["phase"] / f"{row['task']}-{row['seed']}-{row['variant']}.md"
        expected.add(path.resolve())
        if not path.is_file():
            raise ValueError("A counted episode page is missing.")
        text = path.read_text()
        verdicts = re.findall(r"^\| (PASS|PARTIAL|FAIL|UNVERIFIED)\b", text, flags=re.M)
        if verdicts != [row["outcome"]] or row["attempt_id"] not in text:
            raise ValueError("A counted episode page differs from its official outcome/attempt.")
        if row["outcome"] != "PASS":
            failures.append(path)
    actual = {p.resolve() for p in (Path(root) / "episodes").glob("*/*.md") if p.name != "README.md"}
    if actual != expected:
        raise ValueError("Unexpected episode page inventory.")
    return failures


def _archive_matches(path, originals, top=None):
    with zipfile.ZipFile(path) as archive:
        if top:
            zip_members(archive, top)
        entries = {}
        for entry in archive.infolist():
            p = PurePosixPath(entry.filename)
            if (
                p.is_absolute()
                or ".." in p.parts
                or "\\" in entry.filename
                or stat.S_ISLNK(entry.external_attr >> 16)
            ):
                raise ValueError("Evidence archive has unsafe paths.")
            if entry.is_dir():
                continue
            name = p.relative_to(top).as_posix() if top else p.as_posix()
            if name in entries:
                raise ValueError("Evidence archive has duplicate members.")
            entries[name] = entry
        if entries.keys() != originals.keys():
            raise ValueError("Evidence archive inventory differs from original raw files.")
        for name, entry in entries.items():
            if (
                hashlib.sha256(archive.read(entry)).digest()
                != hashlib.sha256(originals[name].read_bytes()).digest()
            ):
                raise ValueError("Evidence archive content differs from original raw files.")


def evidence_files(staging, document, counted, later, freeze, raw_root):
    """Rehash staged release downloads and require media mappings for every counted attempt.

    This binds local downloads to original recordings, screenshots and every raw text file,
    including later attempts. It does not verify GitHub access rights or human playback. Release
    metadata/target and authenticated download evidence must be retained by the publisher too.
    """
    if document["release_tag"] != EVIDENCE_TAG or document["freeze_commit"] != freeze:
        raise ValueError("Evidence release differs from the recorded runtime freeze.")
    staging = Path(staging).resolve() / "evidence"
    raw_root = Path(raw_root).resolve()
    # Reject links before reading any original evidence, including links that remain
    # inside the raw tree. The raw inventory must contain preserved regular files.
    for original in raw_root.rglob("*"):
        if original.is_symlink() or not original.resolve().is_relative_to(raw_root):
            raise ValueError("Unsafe original raw evidence path.")
    attempts = {}
    for result in raw_root.glob("**/attempts/*/result.json"):
        if result.parent.name in attempts or not result.resolve().is_relative_to(raw_root):
            raise ValueError("Duplicate or escaping raw attempt path.")
        attempts[result.parent.name] = result.parent
    names, coverage = set(), {"recording": set(), "screenshots": set(), "raw": set()}
    for asset in document["assets"]:
        name = asset["name"]
        if Path(name).name != name or name in (".", "..") or name in names:
            raise ValueError("Evidence asset has a duplicate or unsafe name.")
        names.add(name)
        path = staging / name
        url = f"https://github.com/felixapel/agentic-ai-group-project/releases/download/{EVIDENCE_TAG}/{name}"
        if asset["url"] != url or not path.resolve().is_relative_to(staging.resolve()):
            raise ValueError("Evidence asset URL or path differs from the private release.")
        if (
            path.stat().st_size != asset["bytes"]
            or hashlib.sha256(path.read_bytes()).hexdigest() != asset["sha256"]
        ):
            raise ValueError("Evidence downloaded bytes/checksum differ.")
        kind = asset["kind"]
        if kind == "metadata":
            continue
        if kind not in coverage:
            raise ValueError("Unknown evidence asset kind.")
        ids = asset["attempt_ids"]
        if len(ids) != len(set(ids)) or coverage[kind].intersection(ids):
            raise ValueError("Duplicate evidence attempt mapping.")
        coverage[kind].update(ids)
        if not set(ids) <= counted | later:
            raise ValueError("Evidence attempt coverage differs.")
        if kind in ("recording", "screenshots"):
            if len(ids) != 1 or ids[0] not in attempts:
                raise ValueError("Evidence attempt coverage differs.")
            original = attempts[ids[0]]
            if kind == "recording":
                if (
                    hashlib.sha256(path.read_bytes()).digest()
                    != hashlib.sha256((original / "recording.webm").read_bytes()).digest()
                ):
                    raise ValueError("Downloaded media differs from its original recording.")
            else:
                shots = list(original.glob("screen_*.png")) + list(original.glob("terminal.png"))
                if not shots:
                    raise ValueError("Original screenshot archive is empty.")
                _archive_matches(path, {p.name: p for p in shots})
        elif kind == "raw":
            originals = {
                p.relative_to(raw_root).as_posix(): p
                for p in raw_root.rglob("*")
                if p.is_file() and p.suffix in (".json", ".jsonl", ".csv", ".log")
            }
            _archive_matches(path, originals, "collections")
    if (
        coverage["recording"] != counted
        or coverage["screenshots"] != counted
        or coverage["raw"] != counted | later
    ):
        raise ValueError("Evidence asset attempt coverage is incomplete or unexpected.")
