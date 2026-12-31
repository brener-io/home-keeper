"""
Whether what a try-out made is in a branch of the person.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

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


def is_their_own(one: TryOut, ref: str) -> bool:
    """
    A branch at all, and none of the try-out itself.
    """
    return ref not in ("", one.branch_ref, one.starting_ref)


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
    places = [place or "" for place in (find_own_branch(root), find_main_on_server(root))]
    return next(
        (name_branch(place) for place in places if is_their_own(one, place) and has_all_of_it(root, one, place)), ""
    )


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


def read_starting_commit(root: Path, one: TryOut) -> str:
    return read_what_is_remembered(root, one)["starting_commit"]


def read_what_is_remembered(root: Path, one: TryOut) -> dict[str, Any]:
    """
    By the settings of the try-out: where it began, and how its clean-up left the notes. Empty until it is made ready.
    """
    name, file = f"{one.branch_ref}:{CONFIG}", one.folder / CONFIG
    text = read_blobs(root, [name], "").get(name)
    if text is None:
        raise SetupError(f"the try-out has no settings any more. Put {file} back and commit it. Nothing was changed.")
    try:
        return parse_config(text)["try_out"]
    except SetupError as wrong:
        raise SetupError(f"{wrong}, in {file}. Put that right there and commit it. Nothing was changed.") from None


def is_remembered(root: Path, one: TryOut) -> bool:
    """
    A branch besides its own has settings that name where it began, or had them once. So a branch still counts when
    somebody broke or emptied its settings since. A branch that was only seen on a Git server counts too.
    """
    start = find_start(root, one)
    others = (f"--exclude={one.branch}", "--branches", f"--exclude=*/{one.branch}", "--remotes")
    shown = ("log", "--no-show-signature", "--full-history", "--max-count=1", "--format=%H", f"-S{start}")
    return bool(start and git(root, *shown, *others, "--not", start, "--", CONFIG))


def is_starting_point_needed(root: Path, one: TryOut) -> bool:
    """
    A branch besides its own has what it made, however that came there.
    """
    if not one.setup or not find_start(root, one):
        return False
    if find_others(root, one, f"--contains={one.setup}") or is_remembered(root, one):
        return True
    # Went in as one new commit, without a word in the settings. Such a branch still has the settings themselves.
    names = {f"{ref}:{CONFIG}": ref for ref in find_others(root, one)}
    return any(has_all_of_it(root, one, names[name]) for name in read_blobs(root, [*names], ""))


def find_others(root: Path, one: TryOut, *which: str) -> list[str]:
    """
    Every branch that isn't its own, by its whole name.
    """
    shown = ("for-each-ref", "--format=%(refname)", *which, "refs/heads", "refs/remotes")
    refs = git(root, *shown).decode(errors="replace").splitlines()
    return [ref for ref in refs if not ref.endswith((f"/{one.branch}", f"/{one.starting_point}"))]
