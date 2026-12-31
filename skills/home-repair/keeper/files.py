"""
Files in the shared work folder: written whole, locked, taken in turns and cleared up.
"""

from __future__ import annotations

import json
import os
import time
from collections.abc import Callable, Generator
from contextlib import contextmanager, suppress
from fnmatch import fnmatchcase
from pathlib import Path
from typing import Any

from keeper.git import find_main_folder
from keeper.settings import WORK

try:
    import fcntl
except ImportError:  # Windows
    fcntl: Any = None

MOST_REMEMBERED = 5_000_000  # letters in files that aren't committed yet, read at each message
KEPT_DAYS = 30  # for what is known about a session, and about text that was read
DAY = 24 * 3600  # seconds
TEXTS = "texts"  # the folder for texts of handoffs that aren't saved yet
# The parts of the work folder. What is in the second row can't be made again: each yes, files that were taken away,
# handoffs, and the text of one that isn't saved yet. So whoever deletes a work folder names those first.
PASSING_PARTS = ("sessions", "waiting", "private", "read", "programs", "try-out")
KEPT_PARTS = ("fine", "cleaned", "handoffs", TEXTS)
# Every file that home-keeper writes there, or did in an older version, by its part. So another one is somebody else's.
OWN_FILES = {
    ".": (
        ".gitignore",
        "abilities.json",
        "ahead",
        "handing-over",
        "models.json",
        "put-in.json",
        "renewal.json",
        "renewing",
        "renewing-by-itself",
        "running",
        "runs.jsonl",
        "skills.json",
        "tool",
        "*.lock",
    ),
    **dict.fromkeys(("fine", "handoffs", "private", "programs", "read", "reviews", "stopped", "waiting"), ("*.json",)),
    "cleaned": ("*.copy", "*.json"),
    "sessions": (
        "*.asked",
        "*.asked-again",
        "*.expected",
        "*.files",
        "*.json",
        "*.missed",
        "*.record",
        "*.reminded",
        "*.saved",
        "*.seen",
        "*.worn",
        "*.wrote",
    ),
    TEXTS: ("*",),  # an agent writes there
    "try-out": ("facts.md", "plan.json"),
}
ANYWHERE = ("*.part", ".DS_Store")  # half a file after a stop, and what macOS puts in any folder


def read_as_git_does(path: Path) -> str:
    """
    For a symbolic link, git holds only the name of the file it points to.
    """
    if path.is_symlink():
        return os.readlink(path)
    return path.read_text(encoding="utf-8", errors="replace")


GONE = (FileNotFoundError, NotADirectoryError)  # the file, or a folder that it was in


def read_if_there(path: Path) -> str | None:
    """
    Nothing for a file that went after it was found. One that is there and can't be read is still an error.
    """
    try:
        return read_as_git_does(path)
    except GONE:
        return None


def open_work_folder(root: Path) -> Path:
    folder = root / WORK
    for part in (*PASSING_PARTS, *KEPT_PARTS):
        (folder / part).mkdir(parents=True, exist_ok=True)
    if not (folder / ".gitignore").exists():
        (folder / ".gitignore").write_text("*\n", encoding="utf-8")
    return folder


def find_files_of_others(root: Path) -> list[Path]:
    """
    What is in the work folder and isn't home-keeper's. A folder counts as one.
    """
    found = []
    for part, names in OWN_FILES.items():
        for path in sorted((root / WORK / part).glob("*")):
            is_part = part == "." and path.name in OWN_FILES and path.is_dir() and not path.is_symlink()
            if not is_part and not any(fnmatchcase(path.name, name) for name in (*names, *ANYWHERE)):
                found.append(path)
    return found


def insist(step: Callable[[], object]) -> None:
    """
    Windows doesn't replace or delete a file while another program reads it, and that is over in a moment.
    """
    until = time.monotonic() + 1
    while os.name == "nt" and time.monotonic() < until:
        try:
            step()
            return
        except PermissionError:
            time.sleep(0.02)
    step()


def write_whole(path: Path, content: object) -> None:
    """
    Another hook never sees half a file.
    """
    part = path.with_name(f"{path.name}.{os.getpid()}.part")
    part.write_text(json.dumps(content), encoding="utf-8")
    insist(lambda: part.replace(path))


def read_stamp(path: Path) -> list[int] | None:
    if path.is_symlink() or not path.is_file():
        return None
    try:
        found = path.stat()
    except GONE:  # since the line above
        return None
    return [found.st_size, found.st_mtime_ns]


def find_place(path: str | Path) -> Path:
    """
    The same for a file however it is reached. A link stays the link that it is.
    """
    return Path(path).parent.resolve() / Path(path).name


def is_no_text(path: Path) -> bool:
    with path.open("rb") as file:
        return holds_no_text(file.read(FIRST_BYTES))


FIRST_BYTES = 8000  # that Git looks at


def holds_no_text(content: bytes) -> bool:
    """
    A picture, for example. Git looks for the same sign in the same place.
    """
    return b"\0" in content[:FIRST_BYTES] or content.startswith(b"%PDF-")


@contextmanager
def take_turn(path: Path, wait: bool) -> Generator[Path | None]:
    """
    One hook at a time. The system gives the turn back when a hook is killed. When the folder was made again while this
    one waited, others wait at another file by now, so it waits there too.
    """
    while True:
        with path.open("a") as file:
            has_turn = lock(file.fileno(), wait)
            if has_turn and path.exists() and not os.path.samestat(os.fstat(file.fileno()), path.stat()):
                continue
            yield path if has_turn else None
            return


FAR = 1 << 30  # Windows closes a locked byte to everybody else, so this is one that no file here has


def lock(file: int, wait: bool) -> bool:
    if fcntl:
        try:
            fcntl.flock(file, fcntl.LOCK_EX if wait else fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            return False
        return True
    import msvcrt  # noqa: PLC0415 - only Windows has it

    windows: Any = msvcrt
    while True:
        os.lseek(file, FAR, os.SEEK_SET)
        try:
            windows.locking(file, windows.LK_NBLCK, 1)
            return True
        except PermissionError:  # another one has it
            if not wait:
                return False
        time.sleep(0.02)


def remove_old_files(folder: Path, days: int = KEPT_DAYS, but: str = "") -> None:
    """
    Except those that have the text in `but`.
    """
    for file in folder.iterdir():
        with suppress(FileNotFoundError, PermissionError):  # another hook was, or is, at work with it
            is_old = file.stat().st_mtime < time.time() - days * DAY
            if is_old and not (but and but in file.read_text(encoding="utf-8", errors="replace")):
                file.unlink()


def find_shared_folder(root: Path) -> Path:
    """
    The same for every worktree, because a text can be written in one and committed from another.
    """
    return open_work_folder(find_main_folder(root))
