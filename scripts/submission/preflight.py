"""Fail closed before creating a Series4 package. No model, emulator, publish or cleanup.

Usage: python -B preflight.py REPO VERSION STAGING
Required environment: CANDIDATE_COMMIT, CANDIDATE_SOURCE_SHA256, CANDIDATE_FREEZE_COMMIT,
CANDIDATE_BASELINE, SERIES4_RAW_ROOT. The final tag and runtime tag must already be immutable.
"""

import hashlib
import json
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
if __name__ == "__main__" and len(sys.argv) == 4:
    sys.path.insert(0, str(Path(sys.argv[1]).resolve() / "src"))
from compare_series import audit, compare, render_markdown, validate_series4
from package_checks import (
    EVIDENCE_TAG,
    FINAL_TAG,
    FREEZE_TAG,
    MANIFESTS,
    episode_pages,
    evidence_files,
    historical_files,
    report_files,
)

from gui_agent import report


def git(repo, *args):
    return subprocess.check_output(["git", "-C", str(repo), *args], text=True).strip()


def verify_report(collections, published):
    """Regenerate against a copy: report.build can create/update its annotations input."""
    annotation = Path(published) / "annotations.csv"
    if not annotation.is_file():
        raise ValueError("Required Series4 annotations file is missing.")
    with tempfile.TemporaryDirectory() as scratch:
        copied = Path(scratch) / "annotations.csv"
        shutil.copyfile(annotation, copied)
        rebuilt = report.build(collections, annotations=copied)
        if rebuilt["warnings"]:
            raise ValueError("Series4 report regeneration has warnings.")
        report.write(rebuilt, scratch)
        report_files(scratch, published)


def preflight(repo, version, staging):
    from gui_agent.runner import source_hash

    repo = Path(repo).resolve()
    candidate = os.environ["CANDIDATE_COMMIT"]
    source = os.environ["CANDIDATE_SOURCE_SHA256"]
    freeze = os.environ["CANDIDATE_FREEZE_COMMIT"]
    if source_hash() != source:
        raise ValueError("Runtime source hash differs from its recorded candidate pin.")
    if version != FINAL_TAG or git(repo, "rev-parse", "HEAD") != candidate:
        raise ValueError("Unexpected final tag or candidate HEAD.")
    if git(repo, "rev-parse", f"{version}^{{commit}}") != candidate:
        raise ValueError("Final tag differs from the reviewed candidate.")
    if git(repo, "branch", "--show-current") != "test/emmanuel-submission":
        raise ValueError("Packaging requires the separate Emmanuel submission branch.")
    if git(repo, "status", "--porcelain"):
        raise ValueError("Source tree is dirty.")
    if git(repo, "rev-parse", f"{FREEZE_TAG}^{{commit}}") != freeze:
        raise ValueError("Runtime freeze tag differs from its recorded commit.")
    if git(repo, "rev-parse", f"{EVIDENCE_TAG}^{{commit}}") != freeze:
        raise ValueError("Evidence tag must target the runtime freeze commit.")
    subprocess.run(["git", "-C", str(repo), "merge-base", "--is-ancestor", freeze, candidate], check=True)
    if git(repo, "diff", "--name-only", freeze, candidate, "--", "src"):
        raise ValueError("Runtime changed after the freeze.")
    for name in MANIFESTS:
        path = repo / name
        content = path.read_bytes()
        digest = hashlib.sha256(content).hexdigest()
        if path.with_suffix(path.suffix + ".sha256").read_text().strip() != digest:
            raise ValueError("Series4 manifest sidecar differs.")
        original = subprocess.check_output(["git", "-C", str(repo), "show", f"{freeze}:{name}"])
        if content != original or json.loads(content)["source_sha256"] != source:
            raise ValueError("Series4 inputs differ from the runtime freeze.")
    baseline = json.loads(Path(os.environ["CANDIDATE_BASELINE"]).read_text())
    if len(baseline["tracked_file_sha256"]) != 455:
        raise ValueError("Expected the original 455-file historical inventory.")
    historical_files(repo, baseline)
    reference = audit(
        [repo / "data/series3_final_inputs.json", repo / "data/series3_confirmation_inputs.json"],
        [repo / "results/series3/raw"],
        [repo / f"results/series3/{cohort}/index.json" for cohort in ("final", "confirmation")],
    )
    candidate_evidence = audit(
        [repo / name for name in MANIFESTS],
        [Path(os.environ["SERIES4_RAW_ROOT"])],
        [repo / f"results/series4/{cohort}/index.json" for cohort in ("final", "confirmation", "osmand")],
    )
    comparison = compare(reference, candidate_evidence)
    validate_series4(comparison)
    saved = json.loads((repo / "docs/generated/series4-comparison/comparison.json").read_text())
    if comparison != saved:
        raise ValueError("Committed comparison differs from the raw evidence audit.")
    if (repo / "docs/generated/series4-comparison/comparison.md").read_text() != render_markdown(comparison):
        raise ValueError("Committed comparison Markdown differs from the raw evidence audit.")
    raw_root = Path(os.environ["SERIES4_RAW_ROOT"]).resolve()
    collections = {p.parent.name: p.parent for p in raw_root.rglob("results.json")}
    for cohort in ("final", "confirmation", "osmand"):
        published = repo / f"results/series4/{cohort}"
        index = json.loads((published / "index.json").read_text())
        verify_report([collections[c["collection"]] for c in index["collections"]], published)
    episode_pages(repo / "results/series4", candidate_evidence["rows"])
    assets = json.loads((Path(staging) / "series4-evidence.json").read_text())
    evidence_files(
        staging,
        assets,
        {row["attempt_id"] for row in candidate_evidence["rows"]},
        set(candidate_evidence["not_counted_attempts"]),
        freeze,
        raw_root,
    )
    print("Preflight passed: immutable runtime/manifests, all historical bytes and 36 audited attempts.")


if __name__ == "__main__":
    try:
        preflight(*sys.argv[1:4])
    except (ValueError, KeyError, OSError, subprocess.CalledProcessError) as exc:
        raise SystemExit(f"Package preflight unavailable: {exc}") from None
