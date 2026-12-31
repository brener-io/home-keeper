"""
Puts one note back as it was at the starting point, and takes away what the clean-up made of it.
"""

from __future__ import annotations

import os
from pathlib import Path

from keeper.errors import SetupError
from keeper.files import insist
from keeper.git import A_LINK, read_setting
from keeper.older_notes.choose import OldNote
from keeper.older_notes.places import NOTHING, Found, has_new_words, has_this_name, stands_in_its_place

A_PROGRAM = "100755"  # how Git marks a file that can be started


def bring_back(root: Path, note: OldNote) -> None:
    """
    The old one is there before the new one goes. Where both can't be there together, it is ready beside its place by
    then.
    """
    goes = note.now if note.here.kind != NOTHING else ""
    in_the_way = goes if note.is_in_its_own_way else ""
    if not note.path:
        take_away(root, goes, note.here)
        return
    if goes:
        refuse_new_words(root, goes, note.here)
    beside = root / (min(note.path, in_the_way, key=len) if in_the_way else note.path)
    beside.parent.mkdir(parents=True, exist_ok=True)
    part = beside.with_name(f"{beside.name}.{os.getpid()}.part")
    try:
        write_old(root, note, part)
        if in_the_way:
            if not stands_in_its_place(root, note.path, in_the_way):
                raise say_that_it_changed(note.path)
            take_away(root, in_the_way, note.here)
        put(root, note, part)
    finally:
        part.unlink(missing_ok=True)
    if goes and not in_the_way:
        take_away(root, goes, note.here)


def write_old(root: Path, note: OldNote, part: Path) -> None:
    if note.mode == A_LINK and read_setting(root, "core.symlinks") != "false":
        part.symlink_to(os.fsdecode(note.content))
    else:
        part.write_bytes(note.content)
    if note.mode == A_PROGRAM:
        part.chmod(part.stat().st_mode | 0o111)


def put(root: Path, note: OldNote, part: Path) -> None:
    """
    In the place of a link too, never through it to the file that it leads to.
    """
    file = root / note.path
    file.parent.mkdir(parents=True, exist_ok=True)
    refuse_new_words(root, note.path, note.there)
    if os.path.lexists(file) and not has_this_name(root, note.path):
        insist(file.unlink)  # or the old one would get the capitals of what is there
    insist(lambda: part.replace(file))


def take_away(root: Path, path: str, seen: Found) -> None:
    """
    With the folders that are empty then, which Git doesn't keep either.
    """
    file = root / path
    refuse_new_words(root, path, seen)
    if os.path.lexists(file):
        insist(file.unlink)
    for folder in file.parents:
        if folder == root or not folder.is_dir() or any(folder.iterdir()):
            break
        folder.rmdir()


def refuse_new_words(root: Path, path: str, seen: Found) -> None:
    """
    Right before each write and each delete, because the person can save a note while this runs.
    """
    if has_new_words(root, path, seen):
        raise say_that_it_changed(path)


def say_that_it_changed(path: str) -> SetupError:
    return SetupError(f"{path} was changed meanwhile, and was left as it is")
