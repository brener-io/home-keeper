"""
Puts one note back as it was at the starting point, and takes away what the clean-up made of it.
"""

from __future__ import annotations

import os
from pathlib import Path

from keeper.errors import SetupError
from keeper.files import insist
from keeper.git import A_LINK, read_setting
from keeper.old_note_places import NOTHING, has_this_name
from keeper.old_notes import OldNote

A_PROGRAM = "100755"  # how Git marks a file that can be started


def bring_back(root: Path, note: OldNote) -> None:
    """
    The old one is there before the new one goes, unless both can't be there together.
    """
    goes = note.now if note.now != note.path else ""
    if goes and note.is_in_its_own_way:
        take_away(root, goes)
    if note.path:
        put(root, note)
    if goes and not note.is_in_its_own_way:
        take_away(root, goes)


def put(root: Path, note: OldNote) -> None:
    """
    In the place of a link too, never through it to the file that it leads to.
    """
    file = root / note.path
    file.parent.mkdir(parents=True, exist_ok=True)
    part = file.with_name(f"{file.name}.{os.getpid()}.part")
    try:
        if note.mode == A_LINK and read_setting(root, "core.symlinks") != "false":
            part.symlink_to(os.fsdecode(note.content))
        else:
            part.write_bytes(note.content)
        if note.mode == A_PROGRAM:
            part.chmod(part.stat().st_mode | 0o111)
        if note.there.kind == NOTHING and os.path.lexists(file):
            raise SetupError(f"there is a {note.path} by now, and it was left as it is")
        if note.there.kind != NOTHING and not has_this_name(root, note.path):
            insist(file.unlink)  # or the old one would get the capitals of what is there
        insist(lambda: part.replace(file))
    finally:
        part.unlink(missing_ok=True)


def take_away(root: Path, path: str) -> None:
    """
    With the folders that are empty then, which Git doesn't keep either.
    """
    file = root / path
    if os.path.lexists(file):
        insist(file.unlink)
    for folder in file.parents:
        if folder == root or not folder.is_dir() or any(folder.iterdir()):
            break
        folder.rmdir()
