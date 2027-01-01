"""
Finds the places of a plan where no note can be made, or where another one would be written over.
"""

from __future__ import annotations

import posixpath
import unicodedata

from keeper.git import find_ignored
from keeper.note_files.commit_files import CommitFiles, find_starts
from keeper.settings import HOME

NOT_FOR_NOTES = (HOME, ".git")


def find_wrong_places(made: set[str], after: set[str], gone: set[str], files: CommitFiles) -> list[str]:
    """
    For the person's agent, as reasons. What was wrong before the plan is none. These are paths of notes: those that the
    plan makes, all that are there after it, and those that go.
    """
    alike = find_alike(made, after, "file")
    folders = find_folders({*files.ids} - gone | after)
    alike += find_alike(find_folders(made) - find_folders({*files.ids}), folders, "folder")
    return [*alike, *find_impossible(made, files)]


def find_alike(made: set[str], after: set[str], what: str) -> list[str]:
    """
    On a Mac and on Windows the second of those would be written over the first, and its text would be lost.
    """
    groups: dict[str, list[str]] = {}
    for path in sorted(after):
        groups.setdefault(spell_alike(path), []).append(path)
    found = {alike: paths for alike, paths in groups.items() if len(paths) > 1 and not made.isdisjoint(paths)}
    end = "/" * (what == "folder")
    return [
        f"{' and '.join(f'{path}{end}' for path in paths)} differ only in {say_difference(paths)}, and on many "
        f"computers that is one {what}"
        for alike, paths in found.items()
        if what == "file" or posixpath.dirname(alike) not in found  # the folder around them says it already
    ]


def find_impossible(made: set[str], files: CommitFiles) -> list[str]:
    """
    A note that goes still has its place: nobody can make a folder there before that, and its old text has to come back
    there one day.
    """
    there = {spell_alike(path): path for path in (*files.ids, *sorted(made))}
    folders = {spell_alike(path) for path in find_folders({*files.ids})}
    others = {spell_alike(path): path for path in files.submodules}
    wrong, possible = [], []
    for place in sorted(made):
        around = [spell_alike(path) for path in find_starts(place)[:-1]]
        file = next((there[path] for path in around if path in there), "")
        other = next((others[path] for path in [*around, spell_alike(place)] if path in others), "")
        if around and around[0] in NOT_FOR_NOTES:
            wrong.append(f"{place} is in a folder that isn't for notes of this project")
        elif file:
            wrong.append(f"{place} can't be made, because {file} is a file and no folder")
        elif other:
            wrong.append(f"{place} can't be made, because {other} is another project")
        elif spell_alike(place) in folders:
            wrong.append(f"{place} can't be made, because that is a folder")
        else:
            possible.append(place)
    ignored = find_ignored(files.root, possible)
    return wrong + [f"Git ignores {place} in this project, so it would never be committed" for place in ignored]


def find_folders(paths: set[str]) -> set[str]:
    return {folder for path in paths for folder in find_starts(path)[:-1]}


def spell_alike(path: str) -> str:
    """
    The same for two paths that many disks take for one.
    """
    return unicodedata.normalize("NFC", path).lower()


def say_difference(paths: list[str]) -> str:
    is_accent = len({unicodedata.normalize("NFC", path) for path in paths}) == 1
    return "how an accent is written" if is_accent else "capitals"
