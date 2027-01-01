"""
Which commits each number of a try-out's clean-up has, and which other numbers build on it.
"""

from __future__ import annotations

import re
from pathlib import Path
from typing import NamedTuple

from keeper.git import git, read_blobs, split_names
from keeper.note_files.rules import find_links
from keeper.paths import is_note
from keeper.try_out_place import TryOut

NUMBER = re.compile(r"(\d+(?:(?:, and |, ?| and | ?& ?| ?\+ ?)\d+)*): *(.*)")  # one, or more that it did at once
NAMED = re.compile(r"[^:]*(?=:)|[\d\W]*")  # where a commit can name its number in another way
TAKEN_OUT = re.compile(r"Take out (\d+(?:(?:, | and )\d+)*)")  # the message of the commit that takes numbers back
UNDONE = re.compile(r'(Revert|Reapply) "(.*)"')  # how git revert names a commit, and the one that brings it back
NOTHING = re.compile(r"0+")  # Git's id for a file that isn't there


class Edit(NamedTuple):
    before: str  # Git's id of the text, and empty where there was none
    after: str


class Commit(NamedTuple):
    commit: str
    said: str  # its first line, without the number
    place: int  # among the commits of the try-out
    edits: dict[str, Edit]  # by path. A note that moved is gone in one and came in another


class Numbers(NamedTuple):
    kept: dict[int, list[Commit]]  # what the clean-up still holds, the oldest commit first
    out: dict[int, list[Commit]]  # what was taken back, or left out before it was made, and isn't in it again
    unclear: list[Commit]  # not named as the rules say, so what it did is in none of the two


def read_numbers(root: Path, one: TryOut) -> Numbers:
    """
    From Git alone. What the person did in their own branch isn't among them, also when it was brought in.
    """
    between = f"{one.setup}..{one.branch_ref}"
    shown = ("log", "--first-parent", "--no-merges", "--reverse", "--no-show-signature", "--no-color", "--format=%H %s")
    lines = git(root, *shown, between, "--").decode(errors="replace").splitlines()
    kept: dict[int, list[Commit]] = {}
    out: dict[int, list[Commit]] = {}
    unclear = []
    for place, line in enumerate(lines):
        commit, _, said = line.partition(" ")
        numbered = NUMBER.match(said)
        if numbered:
            one_more = Commit(commit, numbered[2], place, read_edits(root, commit))
            for number in read_list(numbered[1]):
                kept.setdefault(number, []).append(one_more)
            continue
        moved, goes_out = read_taken_out(said)
        if not moved and not UNDONE.fullmatch(said):
            unclear.append(Commit(commit, said, place, {}))
        source, target = (kept, out) if goes_out else (out, kept)
        for number in moved if goes_out else moved & source.keys():
            target[number] = sorted([*target.get(number, []), *source.pop(number, [])], key=lambda one: one.place)
    kept = {number: commits for number, commits in sorted(kept.items()) if commits}
    return Numbers(kept, {number: commits for number, commits in sorted(out.items()) if number not in kept}, unclear)


def find_shared(numbers: Numbers, going: list[int]) -> tuple[Commit | None, list[int]]:
    """
    A commit that can't go with these numbers, and the other numbers that it is for. Those stay empty when its name
    isn't clear.
    """
    for commit in (commit for number in going for commit in numbers.kept.get(number, [])):
        others = [number for number, commits in numbers.kept.items() if number not in going and commit in commits]
        if others:
            return commit, others
    named = (commit for commit in numbers.unclear if {*going} & read_list(NAMED.findall(commit.said)[0]))
    return next(named, None), []


def read_taken_out(said: str) -> tuple[set[int], bool]:
    """
    The numbers that a commit takes out, or puts back when that is False. The last word about a number counts.
    """
    goes_out = True
    while undone := UNDONE.fullmatch(said):
        goes_out ^= undone[1] == "Revert"
        said = undone[2]
    taken = TAKEN_OUT.fullmatch(said)
    return read_list(taken[1]) if taken else set(), goes_out


def read_list(said: str) -> set[int]:
    return {int(number) for number in re.findall(r"\d+", said)}


def read_edits(root: Path, commit: str) -> dict[str, Edit]:
    fields = iter(split_names(git(root, "diff-tree", "-r", "-z", "--no-renames", "--raw", f"{commit}^", commit)))
    edits = {}
    for about in fields:
        _, _, before, after, _ = about.split()
        edits[next(fields)] = Edit(*("" if NOTHING.fullmatch(blob) else blob for blob in (before, after)))
    return edits


def find_builders(root: Path, number: int, numbers: dict[int, list[Commit]]) -> dict[int, str]:
    """
    The numbers that go on with what this one did, each with how it shows. Taking this one back can go well in Git, and
    still leave them with a link to nothing.
    """
    own = numbers[number]
    touched = {path for commit in own for path in commit.edits}
    placed = find_placed(own)
    builders = {}
    for other, commits in numbers.items():
        later = [commit for commit in commits if commit.place > own[0].place]
        if other != number and any(commit in own for commit in commits):
            builders[other] = "one commit did both"
            continue
        if other == number or not later:
            continue
        same = sorted(touched & {path for commit in later for path in commit.edits})
        linked = [found for commit in later for found in find_new_links(root, commit, placed)]
        if same:
            builders[other] = f"it changes {same[0]} too"
        elif linked:
            note, place = linked[0]
            builders[other] = f"{note} links to {place}"
    return builders


def find_placed(commits: list[Commit]) -> set[str]:
    """
    Where they put a note that wasn't there.
    """
    return {path for commit in commits for path, edit in commit.edits.items() if not edit.before and edit.after}


def find_new_links(root: Path, commit: Commit, places: set[str]) -> list[tuple[str, str]]:
    """
    Each note that got a link to one of these places, with that place.
    """
    edits = {path: edit for path, edit in commit.edits.items() if is_note(path)}
    texts = read_blobs(root, sorted({blob for edit in edits.values() for blob in edit if blob}), "")
    before, after = (
        find_links({path: texts[blob] for path, blob in side.items() if blob})
        for side in (
            {path: edit.before for path, edit in edits.items()},
            {path: edit.after for path, edit in edits.items()},
        )
    )
    return [
        (note, place) for place in sorted(places) for note in sorted(after.get(place, set()) - before.get(place, set()))
    ]
