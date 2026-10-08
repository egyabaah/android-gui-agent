"""Entry point for ``python -m gui_agent``: the same command line as the ``gui-agent`` script (cli.main).

runner.py also starts every episode's worker process this way (``python -m gui_agent _worker``).
"""

from .cli import main

raise SystemExit(main())
