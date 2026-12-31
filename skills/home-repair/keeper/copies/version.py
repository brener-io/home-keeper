"""
Which version of home-keeper a folder has, and the list of the files that belong to it.
"""

from __future__ import annotations

import hashlib
import json
import re
from contextlib import suppress
from pathlib import Path
from typing import NamedTuple

from keeper.records import pick
from keeper.settings import MODULES, STARTER

# In the folder of modules, so it comes and goes with them: the version, and a hash of each file that came with it.
LIST = "copied.json"
LINE = re.compile(r"^VERSION = (\d+)\s*$", re.MULTILINE)

Files = dict[str, bytes]  # path from the folder of the start file -> what is in it


class FileList(NamedTuple):
    version: int
    files: dict[str, str]


def read_version(start_file: Path) -> int | None:
    """
    Without running it. A copy has the version of its modules, because one that is renewed gets its start file first.
    """
    listed = read_list(start_file.parent / MODULES.name / LIST)
    if listed:
        return listed.version
    return find_version("", start_file.read_text(encoding="utf-8", errors="replace")) if start_file.is_file() else None


def find_version(listed: str, start_file: str) -> int | None:
    """
    In the text of its list of files, or else in that of its start file.
    """
    files = understand_list(listed)
    if files:
        return files.version
    found = LINE.search(start_file)
    return int(found[1]) if found else None


def read_list(file: Path) -> FileList | None:
    try:
        text = file.read_text(encoding="utf-8")
    except (OSError, ValueError):  # gone, or no text
        return None
    return understand_list(text)


def understand_list(text: str) -> FileList | None:
    with suppress(ValueError):  # damaged
        said = json.loads(text)
        files = pick(said, dict, "files")
        return FileList(pick(said, int, "version"), {path: pick(files, str, path) for path in files})
    return None


def write_list(files: Files) -> bytes:
    version = find_version("", files[STARTER.name].decode(errors="replace")) or 0
    said = {"version": version, "files": {path: hash_text(content) for path, content in sorted(files.items())}}
    return f"{json.dumps(said, indent=1)}\n".encode()


def hash_text(content: bytes) -> str:
    """
    The same for each kind of line end, because Git can change those at a checkout.
    """
    return hashlib.sha256(content.replace(b"\r\n", b"\n")).hexdigest()


def find_own_files() -> dict[str, Path]:
    """
    What a copy of this version has.
    """
    return {path.relative_to(STARTER.parent).as_posix(): path for path in [STARTER, *sorted(MODULES.rglob("*.py"))]}


def read_own_files() -> Files:
    return {path: file.read_bytes() for path, file in find_own_files().items()}


def read_own_version() -> int:
    return read_version(STARTER) or 0


def name_version(version: int) -> str:
    return f"version {version}" if version else "from before there were versions"
