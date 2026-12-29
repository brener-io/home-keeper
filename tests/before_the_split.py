"""
The script as it was when it was still a single file, for projects that have that one.
"""

from __future__ import annotations

import subprocess
import sys
from functools import cache

from conftest import ROOT, Repo

BEFORE_THE_SPLIT = "1c404a982e5d"  # the last commit with it
COPY = ".home-keeper/home_keeper.py"


@cache
def read_the_single_file() -> bytes:
    asked = ["git", "show", f"{BEFORE_THE_SPLIT}:skills/home-repair/home_keeper.py"]
    done = subprocess.run(asked, cwd=ROOT, capture_output=True, check=False)
    assert done.returncode == 0, f"This needs the whole history, not a shallow clone: {done.stderr.decode()}"
    return done.stdout


def install_the_single_file(repo: Repo) -> str:
    script = repo.path.parent / "before" / "home_keeper.py"
    script.parent.mkdir(exist_ok=True)
    script.write_bytes(read_the_single_file())
    done = repo.run(sys.executable, str(script), "install", ".")
    assert done.returncode == 0, done.stderr
    assert (repo.path / COPY).read_bytes() == read_the_single_file()
    return done.stdout
