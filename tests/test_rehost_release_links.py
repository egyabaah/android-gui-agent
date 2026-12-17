"""scripts/rehost_release_links.py: only release URLs of the listed tags change."""

import contextlib
import io
import sys
import tempfile
import unittest
from pathlib import Path

# So "python -m unittest tests.<module>" finds support.
sys.path.insert(0, str(Path(__file__).resolve().parent))
from support import ROOT, TEST_TMP

sys.path.insert(0, str(ROOT / "scripts"))
import rehost_release_links  # noqa: E402

OLD, NEW = "old-owner/old-repo", "new-owner/new-repo"


class RehostReleaseLinksTests(unittest.TestCase):
    def test_rewrites_download_and_tag_links_of_listed_tags_only(self):
        text = (
            f"[video](https://github.com/{OLD}/releases/download/v1.0.0/a.webm), "
            f"[notes](https://github.com/{OLD}/releases/tag/v1.0.0). "
            f"Not listed: https://github.com/{OLD}/releases/tag/v2.0.0 "
            f"Longer tag: https://github.com/{OLD}/releases/tag/v1.0.0-rc.1 "
            f"Code: https://github.com/{OLD}/tree/main/src"
        )
        new_text, count = rehost_release_links.rewrite(text, OLD, NEW, ["v1.0.0"])
        self.assertEqual(count, 2)
        self.assertIn(f"https://github.com/{NEW}/releases/download/v1.0.0/a.webm", new_text)
        self.assertIn(f"https://github.com/{NEW}/releases/tag/v1.0.0)", new_text)
        for kept in ("releases/tag/v2.0.0", "releases/tag/v1.0.0-rc.1", "tree/main/src"):
            self.assertIn(f"https://github.com/{OLD}/{kept}", new_text)
        self.assertTrue(rehost_release_links.only_links_changed(text, new_text, OLD, NEW))

    def test_writes_only_with_write_and_refuses_existing_new_links(self):
        with tempfile.TemporaryDirectory(dir=TEST_TMP) as tmp:
            page = Path(tmp) / "page.md"
            original = f"[v](https://github.com/{OLD}/releases/download/v1.0.0/a.webm)\n"
            page.write_text(original, encoding="utf-8")
            args = ["--old", OLD, "--new", NEW, str(page), "--tags", "v1.0.0"]
            with contextlib.redirect_stdout(io.StringIO()):
                self.assertEqual(rehost_release_links.main(args), 0)
                self.assertEqual(page.read_text(encoding="utf-8"), original)  # report only
                self.assertEqual(rehost_release_links.main(["--write", *args]), 0)
            self.assertEqual(page.read_text(encoding="utf-8"), original.replace(OLD, NEW))
            # A second run would make the undo check ambiguous, so it refuses.
            with contextlib.redirect_stderr(io.StringIO()):
                self.assertEqual(rehost_release_links.main(["--write", *args]), 1)


if __name__ == "__main__":
    unittest.main()
