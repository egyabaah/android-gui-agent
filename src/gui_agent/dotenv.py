"""Minimal .env loader (stdlib only). Real environment variables always win; values are never logged.

cli.main calls it once, before the parser reads its GUI_AGENT_* defaults; the providers then find their
API keys in os.environ.
"""

import os
import re
from pathlib import Path


def _value(raw):
    """The value of a KEY=value line. The quoting rules:

    - Surrounding whitespace is stripped.
    - A value wrapped in one matching pair of single or double quotes is taken as written between
      them: spaces and `#` inside stay, and there are no escape sequences.
    - A quoted value followed by ` # comment` gives the quoted text only.
    - An unquoted value ends at the first ` #` (a space, then #); a `#` with no space before it stays
      part of the value.
    There is no variable expansion.
    """
    raw = raw.strip()
    if len(raw) >= 2 and raw[0] == raw[-1] and raw[0] in "\"'":
        return raw[1:-1]
    quoted = re.match(r"([\"'])(.*?)\1\s+#", raw)  # KEY="a b" # note: keep the quoted text only
    if quoted:
        return quoted.group(2)
    return raw.split(" #", 1)[0].strip()


def load_dotenv(path=".env", environ=None):
    """Set KEY=value pairs from `path` that are not already set; return the loaded key names."""
    environ = os.environ if environ is None else environ
    path = Path(path)
    if not path.is_file():
        return []
    loaded = []
    # utf-8-sig: Windows Notepad writes a BOM that would otherwise glue itself to the first key.
    for line in path.read_text(encoding="utf-8-sig").splitlines():
        line = line.strip()
        if not line or line.startswith("#"):
            continue
        if line.startswith("export "):
            line = line[len("export ") :]
        key, separator, raw = line.partition("=")
        key = key.strip()
        if not separator or not key.isidentifier() or key in environ:
            continue
        environ[key] = _value(raw)
        loaded.append(key)
    return loaded
