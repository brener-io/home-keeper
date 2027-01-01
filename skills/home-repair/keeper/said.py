"""
Remembers what was said to the person once, in any worktree of a project, and the number that it had.
"""

from __future__ import annotations

import json
from collections.abc import Iterable
from pathlib import Path

from keeper.files import open_work_folder, write_whole
from keeper.git import find_main_folder
from keeper.settings import WORK


def read_said(root: Path, memory: str) -> dict[str, int]:
    """
    From the file with this name in the work folder. A damaged one counts as empty.
    """
    try:
        return load_said(find_main_folder(root) / WORK / memory)
    except (OSError, ValueError):
        return {}


def load_said(file: Path) -> dict[str, int]:
    said = json.loads(file.read_text(encoding="utf-8"))
    if not isinstance(said, dict) or not all(type(number) is int for number in said.values()):
        raise ValueError(f"{file.name} is damaged")
    return said


def forget_damaged(root: Path, memory: str) -> bool:
    """
    Delete the file if it can't be understood, and say whether that was so.
    """
    file = find_main_folder(root) / WORK / memory
    try:
        load_said(file)
    except FileNotFoundError:
        return False
    except ValueError:
        file.unlink()
        return True
    return False


def keep_said(root: Path, memory: str, found: Iterable[str]) -> dict[str, int]:
    said = read_said(root, memory)
    new = [about for about in found if about not in said]
    said.update({about: number for number, about in enumerate(new, len(said) + 1)})
    write_whole(open_work_folder(find_main_folder(root)) / memory, said)
    return said
