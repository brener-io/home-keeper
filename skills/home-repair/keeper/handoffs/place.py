"""
The file in which an agent writes the text of a handoff.
"""

from __future__ import annotations

import os
from pathlib import Path
from typing import NamedTuple

from keeper.errors import SetupError
from keeper.files import TEXTS, insist, open_work_folder, remove_old_files
from keeper.settings import WORK

DAYS_LEFT = 1  # before a text that nobody saved goes. Its session can still be waiting for the person until then


class Place(NamedTuple):
    file: Path
    had_text: bool  # that was never saved, and is gone now


def open_place(root: Path, session: str) -> Place:
    """
    The session's own file, in the folder that the agent works in, because a sandbox can keep it out of the main folder.
    It isn't there yet, because a tool that writes files can refuse one that it never read.
    """
    try:
        place = name_place(root, session)
        had_text = close_place(root, session)
        remove_old_texts(root)
        return Place(place, had_text)
    except OSError as reason:
        raise SetupError(
            f"There is no place for the text: {reason}. Give it to handoff save on its standard input."
        ) from None


def read_place(root: Path, session: str) -> str:
    """
    A new text, or an error that says why there is none.
    """
    try:
        place = name_place(root, session)
        was_there = os.path.lexists(place)
        remove_old_texts(root)
        if was_there and not os.path.lexists(place):
            raise SetupError(f"The text in {place} was more than a day old, so it is deleted. Nothing was saved.")
        return read_text(place)
    except OSError as reason:
        raise SetupError(f"The text can't be read: {reason}. Nothing was saved.") from None


def remove_old_texts(root: Path) -> None:
    remove_old_files(open_work_folder(root) / TEXTS, DAYS_LEFT)


def read_text(place: Path) -> str:
    if place.is_symlink() or (place.is_file() and place.stat().st_nlink > 1):
        raise SetupError(f"{place} is a link to another file, so it isn't read. Nothing was saved.")
    if not place.is_file():  # a pipe would be waited for
        raise SetupError(f"There is no text in {place}. Write it there first. Nothing was saved.")
    try:
        text = place.read_text(encoding="utf-8-sig")
    except UnicodeDecodeError:
        text = "\0"
    if "\0" in text:
        raise SetupError(f"{place} holds no UTF-8 text. Write it there again. Nothing was saved.")
    return text


def close_place(root: Path, session: str) -> bool:
    """
    Returns whether something was in it. Of a link, only the link itself goes.
    """
    place = name_place(root, session)
    had_text = os.path.lexists(place)
    insist(lambda: place.unlink(missing_ok=True))
    return had_text


def name_place(root: Path, session: str) -> Path:
    folder = root.resolve() / WORK / TEXTS
    if folder.resolve() != folder:
        raise SetupError(f"{folder} is reached through a link, so no text is read there. Nothing was saved.")
    return folder / f"{session}.txt"
