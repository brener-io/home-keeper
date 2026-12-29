"""
Tries a new copy of home-keeper in a project, as a program of its own, before it takes the place of the old one.
"""

from __future__ import annotations

import subprocess
import sys
from pathlib import Path

from keeper.errors import SetupError

SECONDS = 60  # far more than it takes, also on a busy computer


def try_copy(starter: Path, root: Path) -> None:
    """
    Its command "version" loads every module and reads the settings of the project, and changes nothing. With -B it
    leaves no cache of a place that is gone in a moment.
    """
    try:
        done = subprocess.run(
            [sys.executable, "-B", str(starter), "version"],
            cwd=root,
            stdin=subprocess.DEVNULL,
            capture_output=True,
            check=False,
            timeout=SECONDS,
        )
    except subprocess.TimeoutExpired:
        raise SetupError(f"the new one didn't start within {SECONDS} seconds") from None
    if done.returncode:
        said = done.stderr.decode(errors="replace").strip().splitlines() or [f"it ended with {done.returncode}"]
        raise SetupError(f"the new one doesn't work here: {said[-1].removeprefix('home-keeper: ')}")
