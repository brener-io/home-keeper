"""
Other versions of the script: newer ones, made from this one, and the last one that had no version.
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
VERSION_LINE = re.compile(r"^VERSION = (\d+)$", re.MULTILINE)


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
    Without a number it is the next one.
    """
    version = version or read_now() + 1
    folder = repo.path.parent / f"version-{version}"
    shutil.rmtree(folder, ignore_errors=True)
    shutil.copytree(SCRIPT.parent, folder, ignore=shutil.ignore_patterns("__pycache__"))
    start = folder / SCRIPT.name
    start.write_bytes(VERSION_LINE.sub(f"VERSION = {version}", start.read_text(encoding="utf-8")).encode())
    for module in (folder / "keeper").glob("*.py"):
        with module.open("ab") as file:
            file.write(f"# from version {version}\n".encode())
    return start


@cache
def read_the_one_before_versions() -> bytes:
    asked = ["git", "archive", BEFORE_VERSIONS, "skills/home-repair"]
    done = subprocess.run(asked, cwd=ROOT, capture_output=True, check=False)
    assert done.returncode == 0, f"This needs the whole history, not a shallow clone: {done.stderr.decode()}"
    return done.stdout


def install_the_one_before_versions(repo: Repo) -> None:
    folder = repo.path.parent / "before-versions"
    with tarfile.open(fileobj=io.BytesIO(read_the_one_before_versions())) as files:
        for file in files:
            content = files.extractfile(file) if file.isfile() else None
            if content:
                place = folder / file.name
                place.parent.mkdir(parents=True, exist_ok=True)
                place.write_bytes(content.read())
    install_from(repo, folder / "skills/home-repair" / SCRIPT.name)


def install_from(repo: Repo, start: Path) -> None:
    done = repo.run(sys.executable, str(start), "install", ".")
    assert done.returncode == 0, done.stderr


def renew(repo: Repo, start: Path, *more: str) -> subprocess.CompletedProcess[str]:
    return repo.run(sys.executable, str(start), "renew", ".", *more)
