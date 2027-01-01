"""
What tests do with a try-out: ask Git about it, find its folder, keep it and take it in.
"""

from __future__ import annotations

import re
import subprocess
from pathlib import Path
from typing import TYPE_CHECKING, NamedTuple

if TYPE_CHECKING:  # conftest imports this file
    from conftest import Repo

PLAN = "# The plan\n\n" + "".join(f"Step {number} of the plan has words of its own.\n" for number in range(40))
HOW = "# How\n\n" + "".join(f"Way {number} goes like this.\n" for number in range(20))

# What the person said yes to. The last one has no number, because it stays as it is
STEPS: list[dict[str, object]] = [
    {"note": "docs/how.md", "do": "shorten", "words": 90},
    {"note": "PLAN.md", "do": "move", "to": "docs/plan.md"},
    {"note": "docs/index.md", "do": "fix"},
    {"note": "docs/old.md", "do": "remove", "why": "finished"},
    {"note": "AGENTS.md", "do": "leave"},
]


class Tried(NamedTuple):
    mine: Repo  # the person's own folder
    there: Repo  # the separate one
    day: str  # what the names of the try-out end with

    @property
    def branch(self) -> str:
        return f"home-keeper-try-out-{self.day}"

    @property
    def starting_point(self) -> str:
        return f"before-home-keeper-{self.day}"


def commit(repo: Repo, message: str) -> None:
    repo.git("add", "-A")
    repo.git("commit", "-q", "--no-verify", "-m", message)


def read(repo: Repo, *args: str) -> str:
    done = repo.run("git", *args)
    assert done.returncode == 0, done.stderr
    return done.stdout.strip()


def list_branches(repo: Repo) -> list[str]:
    return read(repo, "for-each-ref", "--format=%(refname:short)", "refs/heads").splitlines()


def find_folder(repo: Repo) -> Path:
    """
    The separate folder of the try-out, which is the last worktree that Git names.
    """
    listed = read(repo, "worktree", "list", "--porcelain")
    return Path(re.findall(r"^worktree (.+)$", listed, re.MULTILINE)[-1])


def edit(repo: Repo, path: str, old: str, new: str, message: str = "Work that came later") -> None:
    """
    A part of one note, and committed there.
    """
    text = (repo.path / path).read_text(encoding="utf-8")
    assert old in text
    repo.write(path, text.replace(old, new))
    commit(repo, message)


def edit_mine(tried: Tried, path: str, old: str, new: str) -> None:
    """
    In the person's own folder.
    """
    edit(tried.mine, path, old, new, "My own work")


def keep(tried: Tried, *more: str) -> subprocess.CompletedProcess[str]:
    return tried.mine.keeper("try-out", "keep", *more)


def keep_well(tried: Tried, *more: str) -> str:
    done = keep(tried, *more)
    assert (done.returncode, done.stderr) == (0, "")
    return done.stdout


def merge_here(tried: Tried) -> None:
    """
    With the command that keep prints.
    """
    asked = re.findall(r"^  merge it here: git (.+)$", keep_well(tried), re.MULTILINE)[0]
    tried.mine.git(*asked.split())


def squash_here(tried: Tried) -> None:
    """
    As a Git server does it with a pull request, when a project wants one commit for each.
    """
    tried.mine.git("merge", "-q", "--squash", tried.branch)
    tried.mine.git("commit", "-q", "--no-verify", "-m", "Set home-keeper up")


def add_server(tried: Tried) -> None:
    server = tried.mine.path.parent / "server.git"
    tried.mine.git("init", "-q", "--bare", "-b", "main", str(server))
    tried.mine.git("remote", "add", "origin", str(server))


def push_from_elsewhere(tried: Tried, path: str, old: str, new: str) -> None:
    """
    Somebody else's work goes to the Git server, and the person fetches it without pulling.
    """
    place = tried.mine.path.parent / "server.git"
    if not place.exists():
        add_server(tried)
        tried.mine.git("push", "-q", "origin", "main")
    theirs = tried.mine.at(place.with_name("theirs"))
    if not theirs.path.exists():
        tried.mine.git("clone", "-q", str(place), str(theirs.path))
    edit(theirs, path, old, new, "Work of somebody else")
    theirs.git("push", "-q", "origin", "main")
    tried.mine.git("fetch", "-q")
