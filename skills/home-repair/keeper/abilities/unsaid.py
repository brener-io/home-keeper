"""
Which answers about new abilities a commit brings in that the person didn't give here.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

from keeper.abilities.unasked import TURNED_DOWN_HERE
from keeper.copies.version import read_own_version
from keeper.git import find_parents
from keeper.said import read_said
from keeper.settings import read_committed_config


def find_unsaid_answers(root: Path, configs: list[dict[str, Any]]) -> list[str]:
    """
    In the settings on disk and in the staged ones. What an older commit has was named when that one was made.
    """
    parents = [read_committed_config(root, parent) for parent in find_parents(root)]
    before = [config["setup"] for config in parents if config]
    known = [*read_said(root, TURNED_DOWN_HERE), *(name for setup in before for name in setup["turned_down"])]
    # The first setup writes down the version it ran with. Later nothing raises it.
    asked = max((setup["asked_up_to"] for setup in before if setup["done"]), default=read_own_version())
    now = [config["setup"] for config in configs]
    found = [
        f"{name} is turned down, and the person didn't say so here"
        for setup in now
        for name in setup["turned_down"]
        if name not in known
    ]
    return found + [
        f"what is new up to version {setup['asked_up_to']} is never offered, because of setup.asked_up_to"
        for setup in now
        if setup["asked_up_to"] > asked
    ]
