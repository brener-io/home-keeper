"""
Other versions of the script: newer ones, made from this one, and two older ones from the history.
"""

from __future__ import annotations

import io
import re
import shutil
import subprocess
import sys
import tarfile
from functools import cache
from pathlib import Path

from conftest import ROOT, SCRIPT, Repo

BEFORE_VERSIONS = "7701b69703d0"  # the last commit without one
BEFORE_FOLDERS = "d4be9695d853"  # the last commit with all modules side by side. It is version 14
VERSION_LINE = re.compile(r"^VERSION = (\d+)$", re.MULTILINE)
FAR = 1000  # no real version gets here


@cache
def read_now() -> int:
    """
    The number of this version.
    """
    (number,) = VERSION_LINE.findall(SCRIPT.read_text(encoding="utf-8"))
    return int(number)


def make_version(repo: Repo, version: int = 0) -> Path:
    """
    The skill's folder of another version, which a test can change. Each of its modules says which one it is from.
    Without a number it is the next one. A number that a test writes down is a far one: a near one works until
    the script itself gets it.
    """
    assert version in (0, read_now()) or version > FAR, f"{version} is too near. Take one above {FAR}"
    version = version or read_now() + 1
    folder = repo.path.parent / f"version-{version}"
    shutil.rmtree(folder, ignore_errors=True)
    shutil.copytree(SCRIPT.parent, folder, ignore=shutil.ignore_patterns("__pycache__"))
    start = folder / SCRIPT.name
    start.write_bytes(VERSION_LINE.sub(f"VERSION = {version}", start.read_text(encoding="utf-8")).encode())
    for module in (folder / "keeper").rglob("*.py"):
        with module.open("ab") as file:
            file.write(f"# from version {version}\n".encode())
    return start


@cache
def read_from_history(commit: str) -> bytes:
    """
    The script as it was then: one file in the root at first, and the folder of the skill later.
    """
    asked = ["git", "archive", commit, "home_keeper.py", *(["skills/home-repair"] if has_skills(commit) else [])]
    done = subprocess.run(asked, cwd=ROOT, capture_output=True, check=False)
    assert done.returncode == 0, f"This needs the whole history, not a shallow clone: {done.stderr.decode()}"
    return done.stdout


def has_skills(commit: str) -> bool:
    asked = ["git", "ls-tree", "--name-only", commit, "skills"]
    return bool(subprocess.run(asked, cwd=ROOT, capture_output=True, check=False).stdout)


def install_from_history(repo: Repo, commit: str, *more: str) -> str:
    """
    Install with the script of that commit, and return what it said.
    """
    folder = repo.path.parent / f"from-{commit}"
    with tarfile.open(fileobj=io.BytesIO(read_from_history(commit))) as files:
        for file in files:
            content = files.extractfile(file) if file.isfile() else None
            if content:
                place = folder / file.name
                place.parent.mkdir(parents=True, exist_ok=True)
                place.write_bytes(content.read())
    start = folder / "skills/home-repair" / SCRIPT.name
    return install_from(repo, start if start.exists() else folder / SCRIPT.name, *more)


def install_the_one_before_versions(repo: Repo) -> None:
    install_from_history(repo, BEFORE_VERSIONS)


def install_the_one_before_folders(repo: Repo) -> None:
    install_from_history(repo, BEFORE_FOLDERS)


def install_from(repo: Repo, start: Path, *more: str) -> str:
    done = repo.run(sys.executable, str(start), "install", ".", *more)
    assert done.returncode == 0, done.stderr
    return done.stdout


def renew(repo: Repo, start: Path, *more: str) -> subprocess.CompletedProcess[str]:
    return repo.run(sys.executable, str(start), "renew", ".", *more)
