"""
Where open work goes.
"""

from __future__ import annotations

import posixpath
import re
from pathlib import Path
from typing import Any

from keeper.files import read_if_there
from keeper.git import SERVER, read_setting
from keeper.settings import LOADED_WITHOUT_A_LINK

NOT_FOR_OPEN_WORK = ("README.md", *LOADED_WITHOUT_A_LINK)


def find_agreed_lists(config: dict[str, Any]) -> list[str]:
    named = [path for path in config["limits"] if not re.search(r"[*?[]", path)]
    lists = [path for path in named if posixpath.basename(path) not in NOT_FOR_OPEN_WORK]
    return lists + config["working_files"] + config["setup"]["kept_lists"]


TRACKER = "docs/agents/issue-tracker.md"  # says where tickets are, if the project has it
IDEAS = "docs/ideas.md"
RULE_ABOUT_IDEAS = re.compile(r"Ideas and work to do go in `([^`\n]+)`")  # as home-setup writes it
LIST_OF_IDEAS = re.compile(r"idea|to-?do|task|backlog", re.IGNORECASE)
# What a skill set keeps on purpose, and what shows that it is here.
KEPT_BY_SKILL_SETS = {"specs/": ".specify", ".specify/": ".specify", ".scratch/": ".scratch"}


def is_from_a_skill_set(root: Path, path: str) -> bool:
    return any(path.startswith(folder) and (root / sign).is_dir() for folder, sign in KEPT_BY_SKILL_SETS.items())


def find_tracker(root: Path) -> str:
    """
    How to find the project's tickets, or empty when it has none. An address isn't named: it can hold a password.
    """
    if (root / TRACKER).is_file():
        return f"as {TRACKER} says"
    remotes = read_setting(root, "--get-regexp", r"^remote\..*\.url$").splitlines()
    addresses = [line.partition(" ")[2] for line in remotes]
    if any(SERVER.match(address) and not re.match(r"file:|[A-Za-z]:", address) for address in addresses):
        return "on the Git server that it is pushed to"
    return ""


def find_ideas(root: Path, config: dict[str, Any]) -> str:
    """
    The one list of ideas and open work that a project without a tracker has, or could have.
    """
    for name in LOADED_WITHOUT_A_LINK:
        said = RULE_ABOUT_IDEAS.search(read_if_there(root / name) or "") if (root / name).is_file() else None
        if said:
            return posixpath.normpath(said[1])
    lists = [path for path in find_agreed_lists(config) if LIST_OF_IDEAS.search(posixpath.basename(path))]
    return next((path for path in lists if (root / path).is_file()), IDEAS)


def explain_open_work(root: Path, config: dict[str, Any]) -> str:
    """
    What to do with a stray list of open work.
    """
    tracker = find_tracker(root)
    if tracker:
        return (
            f"Open work and ideas belong in this project's tickets, {tracker}. So your line about such a list asks"
            " the person, also if they wanted the list: shall I make a ticket for each point that still counts, and can"
            " the file go then? Make no ticket and remove nothing before their yes."
        )
    ideas = find_ideas(root, config)
    is_new = "" if (root / ideas).is_file() else " That is a new kind of file here, so your question says so."
    return (
        f"This project has no issue tracker, so open work and ideas go in one short list, {ideas}.{is_new} Your line"
        " about such a list anywhere else asks the person, also if they wanted the list: shall I move what"
        f" still counts to {ideas}, and can the file go then? Add, move and remove nothing before their yes."
    )
