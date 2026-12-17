"""Point release links at the repository that now hosts the releases.

The course study's episode videos and screenshot archives were release assets of the course
repository (felixapel/agentic-ai-group-project), which is private. The public repository hosts the
same files under the same tags, so only the owner/name part of each release URL changes.

results/ is normally regenerated with `gui-agent report` and `scripts/episode_pages.py`, never edited.
That needs the run directories on the host that ran the study, which the public repository does not
have; this script is the one documented exception (results/README.md). It rewrites nothing but
`https://github.com/<old>/releases/(download|tag)/<tag>` for the listed tags, and refuses to write a
file in which anything else would change.

Usage:
    python -I scripts/rehost_release_links.py --old felixapel/agentic-ai-group-project \
        --new egyabaah/android-gui-agent --tags v1.0.0 v1.1.0 v1.2.0 v1.4.0 v1.4.1 [--write] results docs
"""

import argparse
import re
import sys
from pathlib import Path

TEXT_SUFFIXES = {".md", ".html", ".csv", ".json", ".txt"}


def rewrite(text, old, new, tags):
    """Return (new_text, count): release URLs of `old` for `tags` pointed at `new`."""
    pattern = re.compile(
        rf"https://github\.com/{re.escape(old)}/releases/(download|tag)/({'|'.join(map(re.escape, tags))})(?=[/\s)\]\"'<>#,?`]|$)"
    )
    return pattern.subn(lambda m: f"https://github.com/{new}/releases/{m.group(1)}/{m.group(2)}", text)


def only_links_changed(before, after, old, new):
    """True when undoing the owner/name swap gives back the original text exactly."""
    return (
        after.replace(f"https://github.com/{new}/releases/", f"https://github.com/{old}/releases/") == before
    )


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--old", required=True, help="owner/name that held the releases")
    parser.add_argument("--new", required=True, help="owner/name that holds them now")
    parser.add_argument("--tags", nargs="+", required=True, help="release tags present in the new repository")
    parser.add_argument("--write", action="store_true", help="write the files (default: report only)")
    parser.add_argument("paths", nargs="+", help="files or folders to rewrite")
    args = parser.parse_args(argv)
    if f"https://github.com/{args.new}/releases/" in "".join(
        p.read_text(encoding="utf-8")
        for root in map(Path, args.paths)
        for p in ([root] if root.is_file() else root.rglob("*"))
        if p.is_file() and p.suffix in TEXT_SUFFIXES
    ):
        print(f"Some files already link {args.new}; the undo check would be ambiguous.", file=sys.stderr)
        return 1
    total = files = 0
    for root in map(Path, args.paths):
        for path in sorted([root] if root.is_file() else root.rglob("*")):
            if not path.is_file() or path.suffix not in TEXT_SUFFIXES:
                continue
            before = path.read_text(encoding="utf-8")
            after, count = rewrite(before, args.old, args.new, args.tags)
            if not count:
                continue
            if not only_links_changed(before, after, args.old, args.new):
                print(f"refused: {path} would change beyond its release links", file=sys.stderr)
                return 1
            total, files = total + count, files + 1
            if args.write:
                path.write_text(after, encoding="utf-8")
    print(f"{'rewrote' if args.write else 'would rewrite'} {total} link(s) in {files} file(s)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
