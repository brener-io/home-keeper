"""
Whether what a try-out made is in a branch of the person.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any, NamedTuple

from keeper.errors import SetupError
from keeper.git import find_commit, find_main_on_server, git, read_blobs, read_setting, split_names
from keeper.settings import CONFIG, parse_config
from keeper.try_out_place import HEADS, TryOut, find_their_folder

LITERALLY = "--literal-pathspecs"  # a name with a star in it is that one file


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
    places = find_first_places(root, one)
    return next(
        (
            name_branch(place)
            for place in places
            if is_their_own(one, place) and has_all_up_to(root, one, one.branch_ref, place)
        ),
        "",
    )


def find_first_places(root: Path, one: TryOut) -> list[str]:
    """
    Where it goes: the branch that the person is on, and the main one of the Git server.
    """
    return [place or "" for place in (find_own_branch(find_their_folder(root, one)), find_main_on_server(root))]


class Part(NamedTuple):
    """
    What the try-out made up to one of its commits, in a branch that has that.
    """

    commit: str
    place: str  # by its name


def find_where_a_part_is(root: Path, one: TryOut) -> str:
    """
    A branch that has a part, by its name. So it is still found when more was committed in the try-out since, and in a
    branch that nobody is on.
    """
    first = find_first_places(root, one)
    merged = {*find_others(root, one, f"--contains={one.setup}")}
    if merged:
        return name_branch(min(merged, key=lambda ref: (ref not in first, ref)))
    part = find_part_as_new_commit(root, one)
    return part.place if part else ""


def find_part_as_new_commit(root: Path, one: TryOut) -> Part | None:
    """
    One that went in without the commits of the try-out itself, and the largest in the first branch that has any.
    """
    if not find_commit(root, one.branch_ref):
        return None
    first = find_first_places(root, one)
    others = sorted(find_others(root, one), key=lambda ref: (ref not in first, ref))
    # Such a branch has settings too, and most have none, so the rest isn't asked for those.
    settings = read_blobs(root, [f"{ref}:{CONFIG}" for ref in others], "")
    places = [ref for ref in others if f"{ref}:{CONFIG}" in settings]
    commits = git(root, "rev-list", "--first-parent", f"{one.setup}^..{one.branch_ref}").decode().split()
    parts = (
        Part(commit, name_branch(ref)) for ref in places for commit in commits if has_all_up_to(root, one, commit, ref)
    )
    return next(parts, None)


def has_all_up_to(root: Path, one: TryOut, commit: str, place: str) -> bool:
    """
    Also when it went in as one new commit, and somebody edited the same lines since. An older Git than 2.38 can't say
    so, and a way of merging that the person made up could leave work out without a word.
    """
    if not find_commit(root, commit) or not find_commit(root, place):
        return False
    if is_part_of(root, commit, place):
        return True
    if read_setting(root, "--get-regexp", r"^merge\..*\.driver$"):
        return False
    if f"{place}:{CONFIG}" not in read_blobs(root, [f"{place}:{CONFIG}"], ""):
        return False  # never in, or taken out again
    last = find_last_changed(root, one, commit)
    if not last:
        return False
    since = ("rev-list", "--full-history", "--no-merges", place, "--not", commit, "--", *last)
    return any(is_all_in(root, commit, last, at) for at in (place, *git(root, LITERALLY, *since).decode().split()))


def find_last_changed(root: Path, one: TryOut, commit: str) -> list[str]:
    """
    The files of the last work in the try-out up to here.
    """
    shown = ("log", "--no-show-signature", "--first-parent", "--no-merges", "--max-count=1", "--format=")
    names = ("--name-only", "--no-renames", "-z", f"{one.setup}^..{commit}", "--", ":/")  # never an empty commit
    return split_names(git(root, *shown, *names))


def is_all_in(root: Path, commit: str, last: list[str], at: str) -> bool:
    """
    Merging it into that commit once more would change nothing. That is also so when the last work in the try-out only
    took something back, which didn't go in. So the files of that have to be the same there.
    """
    if git(root, LITERALLY, "diff-tree", "-r", "--name-only", at, commit, "--", *last):
        return False
    try:
        merged = git(root, "-c", "merge.renames=true", "merge-tree", "--write-tree", at, commit)
    except SetupError:
        return False
    return merged.split()[:1] == git(root, "rev-parse", f"{at}^{{tree}}").split()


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
    A branch besides its own has what it made, or a part of that, however it came there.
    """
    if not one.setup or not find_start(root, one):
        return False
    return bool(find_where_a_part_is(root, one)) or is_remembered(root, one)


def find_others(root: Path, one: TryOut, *which: str) -> list[str]:
    """
    Every branch that isn't its own, by its whole name.
    """
    shown = ("for-each-ref", "--format=%(refname)", *which, "refs/heads", "refs/remotes")
    refs = git(root, *shown).decode(errors="replace").splitlines()
    return [ref for ref in refs if not ref.endswith((f"/{one.branch}", f"/{one.starting_point}"))]
