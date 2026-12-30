"""
Takes one part of home-keeper out of a project, or a file of its own.
"""

from __future__ import annotations

from collections.abc import Callable, Iterable
from pathlib import Path

from keeper.files import insist, open_work_folder, take_turn
from keeper.git import git
from keeper.settings import HOME, MODULES, STARTER


def read(file: Path) -> str:
    """
    With its own line ends, and with letters that aren't UTF-8 as they are.
    """
    return file.read_bytes().decode(errors="surrogateescape")


def rewrite(file: Path, take_out: Callable[[str], str]) -> None:
    """
    From how it is at this moment, because the person can have saved it since the plan was made.
    """
    before = read(file)
    text = take_out(before)
    if not text:
        file.unlink()
    elif text != before:
        file.write_bytes(text.encode(errors="surrogateescape"))


def forget_setting(root: Path, name: str) -> None:
    git(root, "config", "--local", "--unset-all", name)


def remove_file(file: Path) -> None:
    file.unlink()
    remove_if_empty(file.parent)


def remove_if_empty(folder: Path) -> None:
    if folder.is_dir() and not any(folder.iterdir()):
        folder.rmdir()


def clear(root: Path, part: str, but: Iterable[Path]) -> None:
    """
    In its turn, because a newer copy can be on its way in. That one looks again after it waited, and stays out.
    """
    turn = open_work_folder(root) / "renewing"
    with take_turn(turn, wait=True):
        remove_all(root / part, {*but, turn})
    remove_all(root / part, set(but))
    remove_if_empty(root / HOME)


def remove_all(folder: Path, but: set[Path]) -> None:
    """
    All but these files and folders. The script goes last, so that it can be run again after a stop.
    """
    last = (MODULES.name, STARTER.name)
    for path in sorted(folder.iterdir(), key=lambda path: last.index(path.name) if path.name in last else -1):
        if path in but:
            continue
        if path.is_dir() and not path.is_symlink():
            remove_all(path, but)
        elif path.name != ".gitignore" or not any(folder in one.parents for one in but):
            insist(path.unlink)
    remove_if_empty(folder)
