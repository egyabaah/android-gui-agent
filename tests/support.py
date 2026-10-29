"""Shared test helpers: the repository root, one scratch directory and a fake HTTP response.

Imported as ``from support import ...`` by the other test modules. Each of them puts ``tests/`` on
``sys.path`` first, so both ``python -m unittest discover -s tests`` and
``python -m unittest tests.<module>`` find it.
"""

import json
import os
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

# Tests create their temporary directories here (git ignores it), so leftovers never land beside the
# sources. Creating it at import lets any single test file run on a fresh clone.
TEST_TMP = ROOT / "tests" / ".tmp"
TEST_TMP.mkdir(parents=True, exist_ok=True)

# Windows refuses to create a symlink without Developer Mode or admin rights (ERROR_PRIVILEGE_NOT_HELD).
WINDOWS_SYMLINK_PRIVILEGE = 1314


def symlink_or_skip(test, link, target):
    """Make `link` point to `target`, or skip `test` where this Windows host may not create symlinks.

    Only that privilege error skips; any other failure still errors, so POSIX CI runs the symlink checks.
    """
    try:
        link.symlink_to(target)
    except OSError as exc:
        if os.name == "nt" and getattr(exc, "winerror", None) == WINDOWS_SYMLINK_PRIVILEGE:
            test.skipTest("creating symlinks needs Developer Mode or admin rights on Windows")
        raise


class FakeResponse:
    """What ``urlopen`` returns: a context manager whose ``read`` gives one fixed body.

    A dict or list is sent as JSON, bytes as they are (for a body that is not JSON). ``read`` ignores
    a size argument, so both ``read()`` and ``read(4097)`` work.
    """

    def __init__(self, payload):
        self.payload = payload if isinstance(payload, bytes) else json.dumps(payload).encode("utf-8")

    def __enter__(self):
        return self

    def __exit__(self, *_):
        return False

    def read(self, *_):
        return self.payload
