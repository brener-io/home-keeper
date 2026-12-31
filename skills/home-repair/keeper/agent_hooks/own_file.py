"""
Changes a file that belongs to the person and stands outside the project: a copy first, and then all of it at once.
"""

from __future__ import annotations

import os
import shutil
import stat
import tempfile
from contextlib import suppress
from pathlib import Path

from keeper.errors import SetupError
from keeper.files import insist

COPY = "before-home-keeper"


def explain_not_changeable(file: Path) -> str:
    """
    Why this file is better left alone, or nothing. It has to be the real file, and no link to it.
    """
    try:
        found = file.lstat()
        if not stat.S_ISREG(found.st_mode):
            return "it is no ordinary file"
        if hasattr(os, "getuid") and found.st_uid != os.getuid():
            return "it belongs to somebody else on this computer"
        if found.st_nlink > 1:  # the other name would keep the old text
            return "it has a second name somewhere, and only one of the two would change"
        with file.open("r+b"):
            return ""
    except OSError as problem:
        return f"it can't be changed ({problem.strerror})"


def keep_copy(file: Path, content: bytes) -> Path:
    """
    Beside the file, so that it is still there when home-keeper is gone. It never takes the place of an older copy.
    """
    number = 1
    while True:
        copy = file.with_name(f"{file.name}.{COPY}{f'-{number}' if number > 1 else ''}")
        try:
            new = os.open(copy, os.O_WRONLY | os.O_CREAT | os.O_EXCL | getattr(os, "O_BINARY", 0), 0o600)
        except FileExistsError:
            if copy.is_file() and not copy.is_symlink() and copy.read_bytes() == content:
                return copy
            number += 1
            continue
        try:
            write_out(new, content)
            shutil.copystat(file, copy)
        except OSError:
            copy.unlink()
            raise
        return copy


def replace_whole(file: Path, before: bytes, after: bytes) -> None:
    """
    It is the old text or the new one at any moment, with the same rights. A script that runs meanwhile goes on with the
    old one.
    """
    found = file.stat()
    new, name = tempfile.mkstemp(prefix=f".{file.name}.", suffix=".part", dir=file.parent)
    part = Path(name)
    try:
        write_out(new, after)
        if hasattr(os, "chown"):
            with suppress(OSError):  # a group that this person isn't in
                os.chown(part, -1, found.st_gid)
        shutil.copystat(file, part)
        os.utime(part)
        if file.read_bytes() != before:
            raise SetupError(f"nothing was changed in {file}, because somebody else changed it just now.")
        insist(lambda: part.replace(file))
    finally:
        part.unlink(missing_ok=True)


def write_out(file: int, content: bytes) -> None:
    with os.fdopen(file, "wb") as target:
        target.write(content)
        target.flush()
        os.fsync(target.fileno())
