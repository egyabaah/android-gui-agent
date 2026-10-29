"""Audit raw study provenance before comparing official outcomes; never run an episode.

Report indexes omit parameter hashes. Resolve every collection and started attempt back to its
frozen manifest, then check regenerated report rows. Each --*-root must contain only the raw
collections for that study (not generated copies). Missing/orphan evidence fails closed.
"""

import argparse
import hashlib
import json
import math
from datetime import datetime
from pathlib import Path

from gui_agent import report
from gui_agent.runner import canonical_hash
from gui_agent.tasks import ALL_TASKS, TASKS, make_plan

IDENTITY = (
    "phase",
    "case_id",
    "task",
    "trial",
    "seed",
    "variant",
    "pair_order",
    "provider",
    "requested_model",
    "params_sha256",
)


def _json(path):
    return json.loads(Path(path).read_text(encoding="utf-8"))


def _safe(base, relative):
    """Contain paths from raw evidence before another reader can follow them."""
    relative = Path(relative)
    if relative.is_absolute() or ".." in relative.parts:
        raise ValueError("Evidence path is absolute or traverses its parent.")
    target = base / relative
    if not target.resolve().is_relative_to(base.resolve()):
        raise ValueError("Evidence path escapes through a symlink.")
    return target


def _key(row):
    return row["phase"], row["case_id"], row["variant"]


def _unique(rows, label):
    result = {}
    for row in rows:
        key = _key(row)
        if key in result:
            raise ValueError(f"Duplicate {label} row: {key}.")
        result[key] = row
    return result


def _matches(row, frozen, digest):
    if any(row.get(key) != frozen.get(key) for key in IDENTITY):
        raise ValueError("Actual attempt/input identity or params hash differs from the manifest.")
    if row.get("params") != frozen["params"] or canonical_hash(row["params"]) != row["params_sha256"]:
        raise ValueError("Actual attempt params differ from the manifest.")
    if row.get("source_manifest_sha256") != digest:
        raise ValueError("Actual attempt/input manifest digest differs from the freeze.")


def _manifests(paths):
    manifests, expected, pairs = {}, {}, {}
    for path in map(Path, paths):
        digest = hashlib.sha256(path.read_bytes()).hexdigest()
        if Path(str(path) + ".sha256").read_text(encoding="utf-8").strip() != digest:
            raise ValueError("Frozen manifest sidecar does not match its bytes.")
        document = _json(path)
        if (
            document.get("format") != "GUI_EXPERIMENT_V1"
            or document.get("state") != "frozen_inputs_not_results"
        ):
            raise ValueError("Expected frozen input manifest, not results.")
        if digest in manifests:
            raise ValueError("Duplicate manifest.")
        manifests[digest] = document
        for key, row in _unique(document["rows"], "manifest").items():
            if key in expected or row.get("status") != "pending":
                raise ValueError("Duplicate or nonpending frozen manifest row.")
            if not isinstance(row.get("params"), dict) or canonical_hash(row["params"]) != row.get(
                "params_sha256"
            ):
                raise ValueError("Frozen manifest params do not match their hash.")
            if any(
                row.get(field) is not None
                for field in ("verifier_score", "success", "agent_claimed_complete")
            ):
                raise ValueError("Frozen manifest contains results.")
            expected[key] = (digest, row)
            pair = (row["phase"], row["case_id"])
            identity = row["task"], row["seed"], row["params_sha256"]
            if pair in pairs and pairs[pair] != identity:
                raise ValueError("Paired frozen cases differ in task, seed or params.")
            pairs[pair] = identity
    if len({d["source_sha256"] for d in manifests.values()}) != 1:
        raise ValueError("A study must use one runtime source hash.")
    return manifests, expected


def _collections(roots):
    paths = set()
    for root in map(Path, roots):
        if not root.is_dir():
            raise ValueError("Missing raw collection root.")
        for pattern in ("attempts.jsonl", "results.json"):
            for path in root.rglob(pattern):
                _safe(root, path.relative_to(root))
                paths.add(path.parent.resolve())
    collections = {p.name: p for p in paths}
    if len(collections) != len(paths):
        raise ValueError("Ambiguous duplicate collection names under raw roots.")
    if not paths:
        raise ValueError("No raw collections; a plan is not a result.")
    return collections


def _attempts(path, manifests, expected):
    document = _json(_safe(path, "results.json"))
    inputs = _json(_safe(path, "inputs.json"))
    metadata = document["metadata"]
    digest = metadata.get("source_manifest_sha256")
    if digest not in manifests:
        raise ValueError("Collection references an undeclared manifest.")
    frozen = manifests[digest]
    for field, input_field in (
        ("code_sha256", "source_sha256"),
        ("configuration", "configuration"),
        ("androidworld_revision", "androidworld_revision"),
    ):
        if metadata.get(field) != frozen[input_field] or inputs.get(input_field) != frozen[input_field]:
            raise ValueError(f"Collection {field} differs from its frozen manifest.")
    if canonical_hash(inputs) != metadata.get("inputs_sha256"):
        raise ValueError("Collection inputs hash differs from actual inputs.")
    selected = _unique(inputs["rows"], "input")
    for key, row in selected.items():
        if key not in expected or expected[key][0] != digest:
            raise ValueError("Collection input is absent from its declared manifest.")
        _matches(row, expected[key][1], digest)
    rows = document["rows"]
    result_ids, pending_keys = set(), set()
    for row in rows:
        key = _key(row)
        if key not in selected:
            raise ValueError("Raw result is absent from selected collection inputs.")
        _matches(row, expected[key][1], digest)
        attempt_id = row.get("attempt_id")
        if attempt_id:
            if attempt_id in result_ids:
                raise ValueError("Duplicate raw result attempt id.")
            result_ids.add(attempt_id)
        elif key in pending_keys:
            raise ValueError("Duplicate pending raw result.")
        else:
            pending_keys.add(key)
    if pending_keys.intersection(_key(r) for r in rows if r.get("attempt_id")):
        raise ValueError("Pending raw result duplicates a started case.")
    if {_key(r) for r in rows} != selected.keys():
        raise ValueError("Selected inputs and raw result inventories differ.")
    starts, attempts = {}, []
    for line in _safe(path, "attempts.jsonl").read_text(encoding="utf-8").splitlines():
        if not line.strip():
            continue
        event = json.loads(line)
        if event.get("event") != "started":
            continue
        attempt_id = event["attempt_id"]
        if attempt_id in starts or Path(attempt_id).name != attempt_id or attempt_id in (".", ".."):
            raise ValueError("Duplicate or invalid started attempt id.")
        utc = datetime.fromisoformat(event["utc"].replace("Z", "+00:00"))
        if utc.tzinfo is None:
            raise ValueError("Started attempt timestamp lacks a timezone.")
        starts[attempt_id] = utc
        attempt_dir = _safe(path, Path("attempts") / attempt_id)
        result_path = _safe(attempt_dir, "result.json")
        if not result_path.is_file():
            raise ValueError("Started orphan attempt has no result; retain it as an open evidence gate.")
        row = _json(result_path)
        key = _key(row)
        if key not in selected:
            raise ValueError("Started attempt is absent from collection inputs.")
        _matches(row, expected[key][1], digest)
        if row.get("attempt_id") != attempt_id or row.get("run_directory") != f"attempts/{attempt_id}":
            raise ValueError("Actual attempt directory identity differs.")
        if event.get("case_id") != row["case_id"] or event.get("variant") != row["variant"]:
            raise ValueError("Started event identity differs from actual attempt.")
        if row not in rows:
            raise ValueError("Started attempt result is omitted or differs from collection results.")
        trace = _safe(attempt_dir, row.get("trace") or "trace.jsonl")
        if not trace.is_file():
            raise ValueError("Started attempt trace is missing.")
        recording = row.get("recording") or {}
        if recording.get("file"):
            _safe(attempt_dir, recording["file"])
        score = row.get("verifier_score")
        if score is not None and (
            isinstance(score, bool)
            or not isinstance(score, (int, float))
            or not math.isfinite(score)
            or not 0 <= score <= 1
        ):
            raise ValueError("Invalid official verifier score.")
        attempts.append((utc, path.name, row, digest))
    if {r.get("attempt_id") for r in rows if r.get("attempt_id")} != set(starts):
        raise ValueError("Collection result and started attempt inventories differ.")
    if {p.parent.name for p in _safe(path, "attempts").glob("*/result.json")} != set(starts):
        raise ValueError("Attempt files and started event inventories differ.")
    return attempts


def audit(manifest_paths, roots, indexes):
    """Bind all counted rows to raw first attempts and immutable input bytes; raise on gaps."""
    manifests, expected = _manifests(manifest_paths)
    collections = _collections(roots)
    attempts = [a for path in collections.values() for a in _attempts(path, manifests, expected)]
    if len({a[2]["attempt_id"] for a in attempts}) != len(attempts):
        raise ValueError("Duplicate attempt ids across collections.")
    published, covered = {}, set()
    for index in map(_json, indexes):
        names = [c["collection"] for c in index["collections"]]
        if (
            len(set(names)) != len(names)
            or covered.intersection(names)
            or not set(names) <= collections.keys()
        ):
            raise ValueError("Duplicate, missing or unknown report collection.")
        covered.update(names)
        rebuilt = report.build([collections[name] for name in names])
        if rebuilt["warnings"] or index.get("warnings"):
            raise ValueError("Report warnings must be resolved; keep different budget cohorts separate.")
        actual = _unique(index["rows"], "published")
        regenerated = _unique(rebuilt["rows"], "regenerated")
        if actual.keys() != regenerated.keys():
            raise ValueError("Published and regenerated report row inventories differ.")
        for key, row in actual.items():
            if key in published:
                raise ValueError("Duplicate published row across reports.")
            if any(row.get(k) != v for k, v in regenerated[key].items() if k not in report.REVIEW_FIELDS):
                raise ValueError("Published result differs from raw regenerated report.")
            published[key] = row
        if index["not_counted"] != rebuilt["not_counted"]:
            raise ValueError("Published later-attempt inventory differs from raw evidence.")
    if covered != collections.keys():
        raise ValueError("Report omitted a raw collection, possibly its first attempt.")
    if published.keys() != expected.keys():
        raise ValueError("Expected frozen cases are missing from reports.")
    ordered = {}
    for attempt in sorted(attempts, key=lambda a: (a[0], a[1])):
        key = _key(attempt[2])
        if key in ordered and ordered[key][0][0] == attempt[0]:
            raise ValueError("Tied start times cannot establish the first attempt.")
        ordered.setdefault(key, []).append(attempt)
    audited, later = [], []
    for key in sorted(expected):
        if key not in ordered:
            raise ValueError("A frozen case never started; study remains incomplete.")
        _, name, row, digest = ordered[key][0]
        entry = published[key]
        if (entry["collection"], entry["attempt_id"]) != (name, row["attempt_id"]):
            raise ValueError("Published result is not the globally first started attempt.")
        audited.append(
            {
                **entry,
                "params_sha256": row["params_sha256"],
                "pair_order": row["pair_order"],
                "source_sha256": manifests[digest]["source_sha256"],
                "manifest_sha256": digest,
                "configuration": manifests[digest]["configuration"],
                "androidworld_revision": manifests[digest]["androidworld_revision"],
            }
        )
        later.extend(a[2]["attempt_id"] for a in ordered[key][1:])
    return {"rows": audited, "not_counted_attempts": sorted(later)}


def compare(reference, candidate):
    """Match historical cases only on identical inputs/settings; keep added tasks separate."""
    old, new = _unique(reference["rows"], "reference"), _unique(candidate["rows"], "candidate")
    if not old.keys() <= new.keys():
        raise ValueError("Candidate is missing historical matched cases.")
    matched = []
    for key in sorted(old):
        before, after = old[key], new[key]
        for field in (*IDENTITY, "configuration", "androidworld_revision"):
            if before.get(field) != after.get(field):
                raise ValueError(f"Historical comparison {field} differs.")
        matched.append(
            {
                "phase": after["phase"],
                "task": after["task"],
                "seed": after["seed"],
                "variant": after["variant"],
                "reference_attempt": before["attempt_id"],
                "candidate_attempt": after["attempt_id"],
                "transition": f"{before['outcome']} → {after['outcome']}",
            }
        )
    additions = [new[key] for key in sorted(new.keys() - old.keys())]
    if any(row["task"] in {r["task"] for r in old.values()} for row in additions):
        raise ValueError("Additional historical task cases are not new-task rows.")
    return {
        "matched_count": len(matched),
        "new_count": len(additions),
        "matched": matched,
        "new": additions,
        "reference": reference,
        "candidate": candidate,
    }


def validate_series4(result):
    """Require the predeclared 24 historical plus 12 Expense/OsmAnd identities and budgets."""
    final = make_plan("claude-haiku-5-5", tasks=ALL_TASKS)
    confirmation = make_plan("claude-haiku-5-5", tasks=["MarkorCreateNoteAndSms"], phase="confirmation")
    planned = _unique(final + confirmation, "declared cohort")
    original = {k for k, row in planned.items() if row["task"] in TASKS}
    reference = _unique(result["reference"]["rows"], "reference")
    candidate = _unique(result["candidate"]["rows"], "candidate")
    if candidate.keys() != planned.keys() or reference.keys() != original:
        raise ValueError("Series4 cohort identities differ from the declared 24+12 design.")
    standard = reference[next(iter(sorted(reference)))]["configuration"]
    budgets = {
        "max_steps": 80,
        "max_model_requests": 80,
        "max_ui_actions": 60,
        "policy_seconds": 900,
        "attempt_seconds": 1500,
    }
    if any(standard.get(k) != v for k, v in budgets.items()):
        raise ValueError("Historical configuration does not have the declared standard budgets.")
    osmand = {
        **standard,
        "max_steps": 160,
        "max_model_requests": 160,
        "max_ui_actions": 120,
        "policy_seconds": 2400,
        "attempt_seconds": 3000,
    }
    for key, row in candidate.items():
        if any(row.get(k) != planned[key].get(k) for k in IDENTITY if k != "params_sha256"):
            raise ValueError("Series4 identity or pair order differs from the declared cohort.")
        expected_config = osmand if row["task"] == "OsmAndTrack" else standard
        if row["configuration"] != expected_config:
            raise ValueError("Series4 task configuration/budget differs from the declared cohort.")
    if any(row["configuration"] != standard for row in reference.values()):
        raise ValueError("Historical standard configurations differ.")


def render_markdown(result):
    """One generated Markdown representation, shared with package verification."""
    lines = [
        "# Series 4: historical reference and additional tasks",
        "",
        "These are descriptive historical reruns, not an isolated causal or unseen-case comparison.",
        "Named reviewer annotations do not establish full human playback; consult the review checklist.",
        "",
        "| Task | Seed | Variant | Official transition |",
        "| --- | --- | --- | --- |",
    ]
    lines += [
        f"| {r['task']} | {r['seed']} | {r['variant']} | {r['transition']} |" for r in result["matched"]
    ]
    lines += [
        "",
        "## New tasks (separate from historical matched results)",
        "",
        "| Task | Seed | Variant | Official outcome | Step limit |",
        "| --- | --- | --- | --- | --- |",
    ]
    lines += [
        f"| {r['task']} | {r['seed']} | {r['variant']} | {r['outcome']} | {r['configuration']['max_steps']} |"
        for r in result["new"]
    ]
    return "\n".join(lines) + "\n"


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    for side in ("reference", "candidate"):
        for kind in ("manifest", "root", "report"):
            parser.add_argument(f"--{side}-{kind}", action="append", required=True)
    parser.add_argument(
        "--out",
        type=Path,
        required=True,
        help="fresh output directory, e.g. docs/generated/series4-comparison",
    )
    args = parser.parse_args(argv)
    try:
        sides = [
            audit(
                getattr(args, f"{side}_manifest"),
                getattr(args, f"{side}_root"),
                getattr(args, f"{side}_report"),
            )
            for side in ("reference", "candidate")
        ]
        result = compare(*sides)
        validate_series4(result)
        if (result["matched_count"], result["new_count"]) != (24, 12):
            raise ValueError("Series4 requires 24 historical matched rows and 12 new-task rows.")
        args.out.mkdir(parents=True, exist_ok=False)
        (args.out / "comparison.json").write_text(
            json.dumps(result, indent=2, ensure_ascii=False, allow_nan=False) + "\n", encoding="utf-8"
        )
        (args.out / "comparison.md").write_text(render_markdown(result), encoding="utf-8")
        print(
            "Audited 24 historical matched rows and 12 new-task rows; human playback remains a separate gate."
        )
        return 0
    except (ValueError, KeyError, OSError, TypeError) as exc:
        parser.exit(1, f"Comparison unavailable: {exc}\n")


if __name__ == "__main__":
    raise SystemExit(main())
