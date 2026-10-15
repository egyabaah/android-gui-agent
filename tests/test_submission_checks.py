"""Offline negative controls for candidate packaging; no private roster or real archive."""

import hashlib
import os
import shutil
import sys
import tempfile
import unittest
import zipfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts" / "submission"))
import package_checks as checks
from package_checks import evidence_files, historical_files, private_values_absent, suite_passed, zip_members
from support import symlink_or_skip


class PackageChecksTests(unittest.TestCase):
    def setUp(self):
        self.scratch = tempfile.TemporaryDirectory(dir=Path(__file__).parent / ".tmp")
        self.addCleanup(self.scratch.cleanup)
        self.root = Path(self.scratch.name)
        self.old = self.root / "results" / "series3" / "summary.md"
        self.old.parent.mkdir(parents=True)
        self.old.write_bytes(b"preserved official results\n")
        self.baseline = {
            "tracked_file_sha256": {
                "results/series3/summary.md": hashlib.sha256(self.old.read_bytes()).hexdigest()
            }
        }

    def test_all_historical_bytes_preserved_with_only_declared_series4_additions(self):
        new = self.root / "results" / "series4" / "final" / "index.json"
        new.parent.mkdir(parents=True)
        new.write_text("{}")
        (self.root / "data").mkdir()
        (self.root / "data" / "series4_final_inputs.json").write_text("{}")
        historical_files(self.root, self.baseline)

    def test_changed_historical_file_refused(self):
        self.old.write_bytes(b"rewritten results\n")
        with self.assertRaisesRegex(ValueError, "Historical"):
            historical_files(self.root, self.baseline)

    def test_missing_historical_file_refused(self):
        self.old.unlink()
        with self.assertRaisesRegex(ValueError, "Historical"):
            historical_files(self.root, self.baseline)

    def test_extra_file_under_old_results_refused(self):
        self.old.with_name("new-score.md").write_text("invented")
        with self.assertRaisesRegex(ValueError, "Unexpected"):
            historical_files(self.root, self.baseline)

    def test_extra_input_outside_three_new_manifests_refused(self):
        (self.root / "data").mkdir()
        (self.root / "data" / "series4_replacement_inputs.json").write_text("{}")
        with self.assertRaisesRegex(ValueError, "Unexpected"):
            historical_files(self.root, self.baseline)

    def test_private_scan_reads_bytes_without_a_subprocess_or_exposing_value(self):
        number = "12" + "345678"
        self.old.write_bytes(b"binary\x00" + number.encode())
        self.assertFalse(private_values_absent(self.root, [number]))
        self.assertTrue(private_values_absent(self.root, ["87" + "654321"]))

    def test_exact_suite_count_and_zero_skips_required(self):
        self.assertTrue(suite_passed(0, "Ran 382 tests in 1.2s\n\nOK\n", 382))
        for status, text in (
            (1, "Ran 382 tests in 1.2s\nOK\n"),
            (0, "Ran 381 tests in 1.2s\nOK\n"),
            (0, "Ran 382 tests in 1.2s\nOK (skipped=1)\n"),
            (0, "Ran 382 tests in 1.2s\nFAILED (failures=1)\n"),
        ):
            with self.subTest(status=status, text=text):
                self.assertFalse(suite_passed(status, text, 382))

    def archive(self, names):
        path = self.root / "candidate.zip"
        with zipfile.ZipFile(path, "w") as archive:
            for name in names:
                archive.writestr(name, "sample")
        return path

    def test_zip_top_level_and_unique_contained_paths(self):
        path = self.archive(["Candidate/README.md", "Candidate/src/a.py"])
        with zipfile.ZipFile(path) as archive:
            self.assertEqual(zip_members(archive, "Candidate"), archive.namelist())

    def test_zip_parent_traversal_refused_before_extract(self):
        path = self.archive(["Candidate/../../outside"])
        with zipfile.ZipFile(path) as archive, self.assertRaises(ValueError):
            zip_members(archive, "Candidate")

    def test_zip_duplicate_paths_refused_before_extract(self):
        import warnings

        with warnings.catch_warnings():
            warnings.simplefilter("ignore", UserWarning)
            path = self.archive(["Candidate/README.md", "Candidate/README.md"])
        with zipfile.ZipFile(path) as archive, self.assertRaises(ValueError):
            zip_members(archive, "Candidate")

    def evidence(self):
        (self.root / "evidence").mkdir()
        self.raw = self.root / "collections"
        attempt = self.raw / "collection-one" / "attempts" / "attempt-one"
        attempt.mkdir(parents=True)
        (attempt / "recording.webm").write_bytes(b"original video fixture")
        (attempt / "screen_001.png").write_bytes(b"original screenshot fixture")
        (attempt / "result.json").write_bytes(b"{}")
        (attempt / "trace.jsonl").write_bytes(b"{}\n")
        (self.raw / "collection-one" / "inputs.json").write_bytes(b"{}")
        assets = []
        for kind, name in (("recording", "one.webm"), ("screenshots", "one.zip"), ("raw", "raw.zip")):
            path = self.root / "evidence" / name
            if kind == "recording":
                shutil.copyfile(attempt / "recording.webm", path)
            else:
                with zipfile.ZipFile(path, "w") as archive:
                    if kind == "screenshots":
                        archive.write(attempt / "screen_001.png", "screen_001.png")
                    else:
                        for original in self.raw.rglob("*"):
                            if original.is_file() and original.suffix in (".json", ".jsonl"):
                                archive.write(
                                    original, "collections/" + original.relative_to(self.raw).as_posix()
                                )
            assets.append(
                {
                    "name": name,
                    "kind": kind,
                    "attempt_ids": ["attempt-one"],
                    "bytes": path.stat().st_size,
                    "sha256": hashlib.sha256(path.read_bytes()).hexdigest(),
                    "url": "https://github.com/felixapel/agentic-ai-group-project/releases/download/"
                    "series4-evidence-v1.5.0-rc.2/" + name,
                }
            )
        document = {
            "release_tag": "series4-evidence-v1.5.0-rc.2",
            "freeze_commit": "a" * 40,
            "assets": assets,
        }
        return document

    def test_downloaded_evidence_hashes_and_attempt_coverage_required(self):
        doc = self.evidence()
        evidence_files(self.root, doc, {"attempt-one"}, set(), "a" * 40, self.raw)
        (self.root / "evidence" / "one.webm").write_bytes(b"damaged")
        with self.assertRaisesRegex(ValueError, "bytes|checksum"):
            evidence_files(self.root, doc, {"attempt-one"}, set(), "a" * 40, self.raw)

    def test_missing_recording_mapping_refused(self):
        doc = self.evidence()
        doc["assets"] = [a for a in doc["assets"] if a["kind"] != "recording"]
        with self.assertRaisesRegex(ValueError, "coverage"):
            evidence_files(self.root, doc, {"attempt-one"}, set(), "a" * 40, self.raw)

    def test_later_attempt_must_remain_in_raw_evidence(self):
        doc = self.evidence()
        with self.assertRaisesRegex(ValueError, "coverage"):
            evidence_files(self.root, doc, {"attempt-one"}, {"later-one"}, "a" * 40, self.raw)

    def test_private_asset_cannot_change_to_another_release_or_path(self):
        doc = self.evidence()
        for change in ({"url": "https://example.com/one.webm"}, {"name": "../one.webm"}):
            altered = {**doc, "assets": [{**doc["assets"][0], **change}, *doc["assets"][1:]]}
            with self.assertRaises(ValueError):
                evidence_files(self.root, altered, {"attempt-one"}, set(), "a" * 40, self.raw)

    def update_asset(self, doc, name):
        path = self.root / "evidence" / name
        asset = next(a for a in doc["assets"] if a["name"] == name)
        asset.update(bytes=path.stat().st_size, sha256=hashlib.sha256(path.read_bytes()).hexdigest())

    def test_unrelated_recording_with_consistent_download_hash_is_refused(self):
        doc = self.evidence()
        (self.root / "evidence" / "one.webm").write_bytes(b"unrelated media")
        self.update_asset(doc, "one.webm")
        with self.assertRaisesRegex(ValueError, "original recording"):
            evidence_files(self.root, doc, {"attempt-one"}, set(), "a" * 40, self.raw)

    def test_screenshots_cannot_omit_or_replace_an_original_screen(self):
        doc = self.evidence()
        with zipfile.ZipFile(self.root / "evidence" / "one.zip", "w") as archive:
            archive.writestr("other.png", b"other screen")
        self.update_asset(doc, "one.zip")
        with self.assertRaisesRegex(ValueError, "archive"):
            evidence_files(self.root, doc, {"attempt-one"}, set(), "a" * 40, self.raw)

    def test_raw_archive_cannot_omit_an_attempt_trace(self):
        doc = self.evidence()
        with zipfile.ZipFile(self.root / "evidence" / "raw.zip", "w") as archive:
            archive.writestr("collections/collection-one/inputs.json", b"{}")
        self.update_asset(doc, "raw.zip")
        with self.assertRaisesRegex(ValueError, "archive"):
            evidence_files(self.root, doc, {"attempt-one"}, set(), "a" * 40, self.raw)

    def test_checksum_traversal_refused_before_any_listed_read(self):
        from unittest.mock import patch

        with patch.object(Path, "read_bytes", side_effect=AssertionError("must not read")):
            with self.assertRaisesRegex(ValueError, "inventory|path"):
                checks.checksum_files(self.root, "0" * 64 + "  ../outside\n")

    def test_changed_source_is_a_fatal_gate(self):
        other = self.root / "expected"
        other.mkdir()
        with self.assertRaisesRegex(ValueError, "archive"):
            checks.require_same_archive(self.old.parent, other)

    def test_missing_or_wrong_failure_page_refused(self):
        rows = [
            {
                "phase": "final",
                "task": "ContactsAddContact",
                "seed": 201,
                "variant": "baseline",
                "attempt_id": "attempt-one",
                "outcome": "FAIL",
            }
        ]
        with self.assertRaisesRegex(ValueError, "episode"):
            checks.episode_pages(self.root, rows)
        page = self.root / "episodes/final/ContactsAddContact-201-baseline.md"
        page.parent.mkdir(parents=True)
        page.write_text("| PASS |\nattempt-one\n")
        with self.assertRaisesRegex(ValueError, "episode"):
            checks.episode_pages(self.root, rows)
        page.write_text("| FAIL |\nattempt-one\n")
        self.assertEqual(checks.episode_pages(self.root, rows), [page])

    def test_all_generated_report_files_must_match(self):
        generated, published = self.root / "generated", self.root / "published"
        generated.mkdir()
        published.mkdir()
        for name in ("summary.md", "run-log.md", "index.json", "index.csv"):
            (generated / name).write_bytes(b"same\n")
            (published / name).write_bytes(b"same\n")

        checks.report_files(generated, published)
        for name in ("summary.md", "run-log.md", "index.csv"):
            (published / name).write_bytes(b"altered outcome\n")
            with self.subTest(name=name), self.assertRaisesRegex(ValueError, "report"):
                checks.report_files(generated, published)
            (published / name).write_bytes(b"same\n")

    def test_symlinked_original_recording_refused_before_read(self):
        from unittest.mock import patch

        doc = self.evidence()
        original = self.raw / "collection-one/attempts/attempt-one/recording.webm"
        outside = self.root / "outside.webm"
        original.rename(outside)
        symlink_or_skip(self, original, outside)
        real_read = Path.read_bytes

        def guarded_read(path):
            if path == original or path == outside:
                raise AssertionError("outside original must not be read")
            return real_read(path)

        with patch.object(Path, "read_bytes", guarded_read):
            with self.assertRaisesRegex(ValueError, "raw|original"):
                evidence_files(self.root, doc, {"attempt-one"}, set(), "a" * 40, self.raw)

    def test_missing_annotations_refused_without_creating_worktree_files(self):
        from preflight import verify_report

        published = self.root / "published"
        published.mkdir()
        with self.assertRaisesRegex(ValueError, "annotations"):
            verify_report([], published)
        self.assertEqual(list(published.iterdir()), [])

    def test_report_generation_cannot_change_tracked_annotations(self):
        from unittest.mock import patch

        from preflight import verify_report

        published = self.root / "published"
        published.mkdir()
        annotation = published / "annotations.csv"
        annotation.write_text("preserved review")
        for name in ("summary.md", "run-log.md", "index.json", "index.csv"):
            (published / name).write_text("original generated output")

        def build(collections, annotations):
            Path(annotations).write_text("generator attempted mutation")
            return {"warnings": []}

        def write(result, directory):
            for name in ("summary.md", "run-log.md", "index.json", "index.csv"):
                (Path(directory) / name).write_text("original generated output")

        with (
            patch("preflight.report.build", side_effect=build),
            patch("preflight.report.write", side_effect=write),
        ):
            verify_report([], published)
        self.assertEqual(annotation.read_text(), "preserved review")

    def test_evidence_tag_cannot_target_the_final_results_commit(self):
        from unittest.mock import patch

        from preflight import preflight

        repo = self.root / "repo"
        frozen, candidate = "b" * 40, "c" * 40
        metadata = {
            ("rev-parse", "HEAD"): candidate,
            ("rev-parse", "v1.5.0-rc.2^{commit}"): candidate,
            ("branch", "--show-current"): "test/emmanuel-submission",
            ("status", "--porcelain"): "",
            ("rev-parse", "series4-runtime-v1.5.0-rc.2^{commit}"): frozen,
            ("rev-parse", "series4-evidence-v1.5.0-rc.2^{commit}"): candidate,
        }

        def git_metadata(actual_repo, *args):
            self.assertEqual(actual_repo, repo.resolve())
            return metadata[args]

        pins = {
            "CANDIDATE_COMMIT": candidate,
            "CANDIDATE_SOURCE_SHA256": "a" * 64,
            "CANDIDATE_FREEZE_COMMIT": frozen,
        }
        with (
            patch.dict(os.environ, pins),
            patch("gui_agent.runner.source_hash", return_value="a" * 64),
            patch("preflight.git", side_effect=git_metadata),
        ):
            with self.assertRaisesRegex(ValueError, "Evidence tag"):
                preflight(repo, "v1.5.0-rc.2", self.root)


if __name__ == "__main__":
    unittest.main()
