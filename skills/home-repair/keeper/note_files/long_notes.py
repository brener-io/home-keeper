"""
Counts the notes that are long enough to look at for a split.
"""

from __future__ import annotations

import posixpath
import re
from pathlib import Path
from typing import Any

from keeper.note_files.rules import notes_on_disk, without_ignored
from keeper.wording import count_note

LONG = 1000  # words, as in the skill home-repair, under "When a note is split"
# What a tool or a reader looks for by name, also as README.de.md, and decision records, which are history
KEPT_NAME = re.compile(
    r"(?:readme|agents|claude|gemini|skill|change-?log|changes|history|notice|contributing|code[-_]of[-_]conduct|security|support"
    r"|governance)\.|(?:licen[cs]e|copying)\b",
    re.IGNORECASE,
)
DECISIONS = {"adr", "adrs", "decisions", "decision-records"}


def count_long_notes(root: Path, config: dict[str, Any]) -> int:
    """
    Only a model can say whether one is about several things, so this is how many there are to look at.
    """
    notes = without_ignored(notes_on_disk(root), config)
    skills = {posixpath.dirname(path) for path in notes if posixpath.basename(path) == "SKILL.md"}
    kept = {*config["root_allow"], *config["working_files"]}
    return sum(
        path not in kept
        and can_be_split(path, skills)
        and count_note(text) >= LONG
        and not (root / path).is_symlink()  # only another name for a note
        for path, text in notes.items()
    )


def can_be_split(path: str, skills: set[str]) -> bool:
    *folders, name = path.split("/")
    above = {"/".join(folders[:depth]) for depth in range(1, len(folders) + 1)}
    is_of_a_tool = any(folder.startswith(".") for folder in folders)  # such as .cursor
    is_decision = DECISIONS & {folder.lower() for folder in folders}
    return not (KEPT_NAME.match(name) or is_of_a_tool or above & skills or is_decision)
