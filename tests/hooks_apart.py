"""
Hooks that are started without waiting for them, so that several run at the same moment.
"""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

from conftest import SCRIPT, Repo

# Runs the script that comes after the first argument, which is a file that it makes right before it asks for
# its turn, also when nobody else has it.
SAYS_IT_WAITS = """
import pathlib, runpy, sys
try:
    import fcntl as system
    name = "flock"
except ImportError:
    import msvcrt as system
    name = "locking"
sign, turn = pathlib.Path(sys.argv[1]), getattr(system, name)
sys.argv = sys.argv[2:]

def wait(*given):
    sign.touch()
    return turn(*given)

setattr(system, name, wait)
runpy.run_path(sys.argv[0], run_name="__main__")
"""


def start_hook(repo: Repo, event: dict[str, str], *flags: str, sign: Path | None = None) -> subprocess.Popen[str]:
    """
    With a sign, it makes that file right before it asks for its turn.
    """
    says_so = ["-c", SAYS_IT_WAITS, str(sign)] if sign else []
    process = subprocess.Popen(
        [sys.executable, *says_so, str(SCRIPT), "hook", *flags],
        cwd=repo.path,
        env=repo.env,
        stdin=subprocess.PIPE,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        encoding="utf-8",
    )
    assert process.stdin
    process.stdin.write(json.dumps(event))
    process.stdin.flush()
    return process


def end_event(hook: subprocess.Popen[str]) -> None:
    """
    A hook starts its work once it has the whole event.
    """
    assert hook.stdin
    hook.stdin.close()
    hook.stdin = None
