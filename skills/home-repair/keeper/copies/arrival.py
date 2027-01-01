"""
Finds the versions of home-keeper among the skills on this computer.
"""

from __future__ import annotations

from collections.abc import Mapping
from contextlib import suppress
from pathlib import Path
from typing import NamedTuple

from keeper.agent import SKILLS_IN_A_PROJECT, find_own_skill_folders, find_settings_folders
from keeper.copies.own_plugin import find_in_claude, find_in_codex
from keeper.copies.version import read_version
from keeper.settings import STARTER

SKILL = f"home-repair/{STARTER.name}"  # in every folder with skills


class Arrived(NamedTuple):
    version: int
    start_file: Path


def find_arrived(root: Path, environment: Mapping[str, str]) -> list[Arrived]:
    """
    One of each version, the highest first.
    """
    in_claude = [folder for folders in find_in_claude(root, environment).values() for folder in folders]
    found: dict[int, Arrived] = {}
    for place in [*find_by_hand(root, environment), *find_in_codex(root, environment), *in_claude]:
        with suppress(OSError):  # a folder that is closed
            version = read_version(place / SKILL)
            if version is not None:
                found.setdefault(version, Arrived(version, place / SKILL))
    return sorted(found.values(), reverse=True)


def find_started_version(root: Path, in_codex: bool, environment: Mapping[str, str], skill: str) -> int:
    """
    Of the skill that starts when the person types the command from agent.name_command, or 0 when it isn't here. Of
    several that can start, the oldest counts.
    """
    for folders in rank_folders(root, in_codex, environment):
        versions = []
        for folder in folders:
            with suppress(OSError):  # closed to this user, so no skill starts from there
                if (folder / skill / "SKILL.md").is_file():
                    versions.append(read_version(folder / SKILL) or 0)
        if versions:
            return min(versions)
    return 0


def rank_folders(root: Path, in_codex: bool, environment: Mapping[str, str]) -> list[list[Path]]:
    """
    Where this agent looks for a skill by its name alone. The first of these that has it is the one it takes: Claude
    Code prefers the person's own to the project's, and Codex offers both.
    """
    claude, codex = find_settings_folders(environment)
    if in_codex:
        own = [root / ".agents/skills", Path.home() / ".agents/skills", codex / "skills"]
        return [own, find_in_codex(root, environment)]
    in_plugins = [folder for folders in find_in_claude(root, environment).values() for folder in folders]
    return [[claude / "skills"], [root / ".claude/skills"], in_plugins]


def find_by_hand(root: Path, environment: Mapping[str, str]) -> list[Path]:
    """
    Where skills are that no plugin brought.
    """
    return [*(root / folder for folder in SKILLS_IN_A_PROJECT), *find_own_skill_folders(environment)]
