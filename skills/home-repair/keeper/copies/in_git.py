"""
What Git already knows about other versions of the copy in a project, so that a renewal doesn't get in its way.
"""

from __future__ import annotations

from pathlib import Path
from typing import NamedTuple

from keeper.copies.state import PARTS, PUT_IN
from keeper.copies.version import LIST, find_version, read_list, understand_list
from keeper.errors import SetupError
from keeper.git import find_in_git_folder, find_main_on_server, git, has_a_commit, read_blobs, split_names
from keeper.settings import HOME, WORK

LISTED = f"{PARTS[1]}/{LIST}"
# What Git keeps while a merge, a rebase or a search is half done.
HALF_DONE = ("MERGE_HEAD", "CHERRY_PICK_HEAD", "REVERT_HEAD", "BISECT_LOG", "rebase-merge", "rebase-apply")
MOST_COMMITS = 50  # that changed the copy, to look back at


class Ahead(NamedTuple):
    """
    A branch that has a newer copy, and what gets it from there.
    """

    branch: str
    version: int
    command: str


def is_git_half_done(root: Path) -> bool:
    folder = find_in_git_folder(root, HALF_DONE[0]).parent  # a worktree has its own
    return any((folder / name).exists() for name in HALF_DONE)


def find_copy_ahead(root: Path, version: int) -> Ahead | None:
    """
    Whether somebody else renewed it first, as far as Git was told at the last fetch. The same change made here would
    stop a pull, a merge or a switch.
    """
    if not has_a_commit(root):
        return None
    upstream, main = find_upstream(root), find_main_on_server(root) or ""
    branches = {main: f"git merge {main}", upstream: "git pull"}
    branches.pop("", None)
    for branch, there in reversed([*zip(branches, read_versions(root, [*branches]))]):
        if there > version and git(root, "rev-list", "--max-count=1", branch, "--not", "HEAD"):
            return Ahead(branch, there, branches[branch])
    return None


def explain_half_copy(root: Path) -> str:
    """
    Of a commit that leaves out files that the copy needs. `git commit -a` does that, because it takes no new files.
    The list can be left out itself. Then the one on this computer says what belongs to the same version.
    """
    texts = read_blobs(root, [LISTED, PARTS[0]], ":")
    version = find_version("", texts.get(PARTS[0], ""))
    in_commit, here = understand_list(texts.get(LISTED, "")), read_list(root / LISTED)
    if in_commit and version in (None, in_commit.version):
        needed = in_commit.files
    elif here and here.version == version:
        needed = here.files
    else:
        return ""
    staged = {*split_names(git(root, "ls-files", "-z", "--cached", "--", *PARTS))}
    is_link = PARTS[1] in staged  # then the modules are elsewhere
    if is_link or {f"{HOME}/{path}" for path in needed} <= staged:
        return ""
    return (
        "this commit has only a part of home-keeper's own files, so nothing is checked for anybody who gets it."
        f" Put the rest in a commit too: {name_add_command(root)}"
    )


def name_add_command(root: Path) -> str:
    """
    What takes the whole copy along, also a part of it that this project ignores.
    """
    force = " --force" if is_any_module_left_out(root) else ""
    return f"git add{force} {' '.join(PARTS)}"


def is_any_module_left_out(root: Path) -> bool:
    return is_any_left_out_by_git(root, [path.relative_to(root).as_posix() for path in (root / PARTS[1]).rglob("*.py")])


def is_any_left_out_by_git(root: Path, paths: list[str]) -> bool:
    try:
        git(root, "check-ignore", "--", *paths)
    except SetupError:
        return False
    return True


def find_upstream(root: Path) -> str:
    try:
        return git(root, "rev-parse", "--abbrev-ref", "@{upstream}").decode().strip()
    except SetupError:
        return ""  # this branch has none


def find_highest_before(root: Path) -> int:
    """
    The highest version that the copy ever had here: as this computer put it in, or in a commit that the project is
    built on, which can be somebody else's. When the copy is older than that, somebody undid it.
    """
    put_in = read_list(root / WORK / PUT_IN)
    commits = []
    if has_a_commit(root):
        asked = ("log", "--full-history", f"--max-count={MOST_COMMITS}", "--format=%H", "HEAD", "--", LISTED)
        commits = git(root, *asked).decode().split()
    return max([put_in.version if put_in else 0, *read_versions(root, commits)])


def read_versions(root: Path, commits: list[str]) -> list[int]:
    """
    Of the copy in each of these commits or branches. 0 is no copy, or one from before there were versions.
    """
    paths = [f"{commit}:{path}" for commit in commits for path in (LISTED, PARTS[0])]
    texts = read_blobs(root, paths, "")
    return [
        find_version(texts.get(f"{commit}:{LISTED}", ""), texts.get(f"{commit}:{PARTS[0]}", "")) or 0
        for commit in commits
    ]
