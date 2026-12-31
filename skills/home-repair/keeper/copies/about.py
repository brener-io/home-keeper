"""
The answer of `version`: which one this is, how the copy in a project compares, and how newer ones get here.
"""

from __future__ import annotations

from collections.abc import Mapping
from pathlib import Path

from keeper.copies.state import Copy, State, look_at_copy
from keeper.copies.updates import explain_arrival
from keeper.copies.version import name_version, read_own_version
from keeper.errors import SetupError
from keeper.git import find_root
from keeper.settings import HOME, load_config_or_defaults
from keeper.wording import name_files


def explain(root: Path, copy: Copy) -> str:
    """
    One line for the person. Empty when there is no copy.
    """
    home = root / HOME
    said = {
        State.NONE: "",
        State.LINK: f"{copy.link}, so it is no copy.",
        State.OWN: f"The copy in {home} is the one that was started.",
        State.NEWER: f"The copy in {home} is newer: {name_version(copy.version)}.",
        State.CHANGED: f"The copy in {home} is {name_version(copy.version)}.",
        State.OLDER: f"The copy in {home} is older: {name_version(copy.version)}.",
        State.DAMAGED: f"The copy in {home} has the same version, but some of its files are gone.",
        State.SAME: f"The copy in {home} has the same version.",
    }[copy.state]
    if copy.changed:
        said += f" Somebody changed it since it was put there: {name_files(copy.changed)}."
    return said


def show_version(folder: str, environment: Mapping[str, str]) -> int:
    """
    Also reads the settings, because this is what a new copy is tried with before it takes the place of an old one.
    """
    print(f"home-keeper, version {read_own_version()}")
    try:
        root = find_root(folder)
    except SetupError:
        return 0  # not in a project
    said = explain(root, look_at_copy(root))
    for line in filter(None, (said, *explain_arrival(root, environment))):
        print(line)
    load_config_or_defaults(root)
    return 0
