"""
Which new abilities nobody answered yet on this project, and the person's no to one.
"""

from __future__ import annotations

from collections.abc import Mapping
from contextlib import suppress
from pathlib import Path
from typing import Any

from keeper.abilities.new_in import NEW_IN, Ability
from keeper.change_settings import add_to_settings
from keeper.event import Project
from keeper.git import is_try_out
from keeper.said import keep_said, read_said
from keeper.settings import CONFIG, find_unwritten, is_switch
from keeper.turn_down import Subject

# In the work folder
SAID_ABOUT_ABILITIES = "abilities.json"
TURNED_DOWN_HERE = "turned-down.json"  # by the person, so that a commit can tell it from what an agent wrote


def find_unasked(root: Path, config: dict[str, Any]) -> list[tuple[int, Ability]]:
    """
    Each with the version that brought it. In a try-out nobody is asked.
    """
    setup = config["setup"]
    new = [
        (version, one)
        for version, some in sorted(NEW_IN.items())
        for one in some
        if setup["done"] and version > setup["asked_up_to"] and one.name not in setup["turned_down"]
    ]
    if not new or is_try_out(root):
        return []
    switches = [one.name for _, one in new if is_switch(one.name)]
    open_switches = find_unwritten(root, switches) if switches else []
    return [(version, one) for version, one in new if one.name not in switches or one.name in open_switches]


def find_waiting(project: Project, _: Mapping[str, str]) -> dict[int, str]:
    """
    What was said, by its number. It can get a no also when it doesn't fit the project any more.
    """
    said = read_said(project.root, SAID_ABOUT_ABILITIES)
    unasked = [ability.name for _, ability in find_unasked(*project)]
    return {said[name]: name for name in unasked if name in said}


def leave_alone(root: Path, names: list[str]) -> str:
    """
    A switch is switched off, which is how setup writes down a no to one.
    """
    no: dict[str, Any] = {}
    for name in names:
        if is_switch(name):
            group, _, setting = name.partition(".")
            no.setdefault(group, {})[setting] = False
        else:
            no.setdefault("setup", {}).setdefault("turned_down", []).append(name)
    add_to_settings(root, no)
    with suppress(OSError):  # then a commit names it, and the no counts all the same
        keep_said(root, TURNED_DOWN_HERE, names)
    return (
        f"nobody on this project is asked about it again, as the person said: {', '.join(names)}. This is in {CONFIG}"
        " now, to commit with the rest."
    )


NEW_ABILITIES = Subject("skip new", "new skip", "new", find_waiting, leave_alone)
