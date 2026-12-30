"""
Whether what a try-out made is in a branch of the person.
"""

from __future__ import annotations

from contextlib import suppress
from pathlib import Path

from keeper.errors import SetupError
from keeper.git import find_commit, find_main_on_server, git, read_blobs, read_setting
from keeper.settings import CONFIG, parse_config
from keeper.try_out_place import HEADS, TryOut


def find_own_branch(root: Path) -> str:
    """
    The one that the person is on, as a whole name. Empty when they are on none.
    """
    try:
        return git(root, "symbolic-ref", "--quiet", "HEAD").decode(errors="replace").strip()
    except SetupError:
        return ""


def name_branch(ref: str) -> str:
    return ref.removeprefix(HEADS).removeprefix("refs/remotes/")


def is_part_of(root: Path, commit: str, other: str) -> bool:
    try:
        git(root, "merge-base", "--is-ancestor", commit, other)
    except SetupError:
        return False
    return True


def find_where_it_is(root: Path, one: TryOut) -> str:
    """
    The branch that has all the work of the try-out, by its name. Empty when that isn't sure.
    """
    own = (one.branch_ref, one.starting_ref)
    places = [place for place in (find_own_branch(root), find_main_on_server(root)) if place and place not in own]
    return next((name_branch(place) for place in places if has_all_of_it(root, one, place)), "")


def has_all_of_it(root: Path, one: TryOut, place: str) -> bool:
    """
    Also when it went in as one new commit. Then merging it once more would change nothing. An older Git than 2.38 can't
    say so, and a way of merging that the person made up could leave work out without a word.
    """
    if not find_commit(root, one.branch_ref) or not find_commit(root, place):
        return False
    if is_part_of(root, one.branch_ref, place):
        return True
    if read_setting(root, "--get-regexp", r"^merge\..*\.driver$"):
        return False
    try:
        merged = git(root, "-c", "merge.renames=true", "merge-tree", "--write-tree", place, one.branch_ref)
    except SetupError:
        return False
    return merged.split()[:1] == git(root, "rev-parse", f"{place}^{{tree}}").split()


def find_start(root: Path, one: TryOut) -> str:
    """
    The commit that it began from, also when somebody added one to the starting point since.
    """
    try:
        return git(root, "merge-base", one.setup, one.starting_ref).decode().strip()
    except SetupError:
        return ""


def read_starting_commits(root: Path, refs: list[str]) -> list[str]:
    """
    What the settings of each branch remember of the try-out that they came from. Empty where they remember none.
    """
    names = [f"{ref}:{CONFIG}" for ref in refs]
    texts = read_blobs(root, names, "")
    return [read_remembered(texts.get(name)) for name in names]


def read_remembered(text: str | None) -> str:
    with suppress(SetupError):
        return parse_config(text)["try_out"]["starting_commit"] if text is not None else ""
    return ""


def is_starting_point_needed(root: Path, one: TryOut) -> bool:
    """
    A branch besides its own has settings that remember it, here or as last seen on a Git server.
    """
    start = find_start(root, one)
    refs = git(root, "for-each-ref", "--format=%(refname)", "refs/heads", "refs/remotes").decode(errors="replace")
    others = [ref for ref in refs.splitlines() if not ref.endswith(f"/{one.branch}")]
    return bool(start) and start in read_starting_commits(root, others)
