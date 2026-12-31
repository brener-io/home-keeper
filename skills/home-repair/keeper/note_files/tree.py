"""
Puts notes in a tree, below the folder that each of them is in.
"""

from __future__ import annotations

import posixpath
from collections.abc import Callable, Iterable
from typing import NamedTuple


class Branch(NamedTuple):
    path: str  # of a note, or of a folder with a / at its end. That of the project itself is empty
    start: str
    name: str
    under: str  # what goes on below it


def grow_tree(
    project: str, notes: Iterable[str], folders: Iterable[str] = (), order: Callable[[str], int] = lambda path: 0
) -> list[Branch]:
    """
    Every folder with a note is one branch with its whole path, so that a deep one leaves as much room for names. In
    folders are those that are there without one. What has the lowest order comes first, and then by name.
    """
    found: dict[str, list[str]] = {folder: [] for folder in folders}
    for path in notes:
        found.setdefault(name_folder(path), []).append(path)
    top = sort(found.pop("", []), order)
    grown = [Branch("", "", f"{project}/", "│   " if top or found else "")]
    first = {folder: min(map(order, [folder, *inside])) for folder, inside in found.items()}
    branches = [*top, *sort(found, lambda folder: first[folder])]
    for path in branches:
        start, under = ("└── ", "    ") if path == branches[-1] else ("├── ", "│   ")
        inside = sort(found.get(path, []), order)
        grown.append(Branch(path, start, path, f"{under}│   " if inside else under))
        for note in inside:
            is_last = note == inside[-1]
            deeper = (f"{under}└── ", f"{under}    ") if is_last else (f"{under}├── ", f"{under}│   ")
            grown.append(Branch(note, deeper[0], posixpath.basename(note), deeper[1]))
    return grown


def name_folder(path: str) -> str:
    folder = posixpath.dirname(path)
    return f"{folder}/" if folder else ""


def sort(paths: Iterable[str], order: Callable[[str], int]) -> list[str]:
    return sorted(paths, key=lambda path: (order(path), path.lower(), path))
