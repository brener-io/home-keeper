"""
How a path is written, on Windows and in its shells too.
"""

from __future__ import annotations

import os
import posixpath
import re


def is_note(path: str) -> bool:
    return path.lower().endswith((".md", ".mdx"))


ON_A_DRIVE = re.compile(r"[A-Za-z]:(?:[\\/]|$)")
DRIVE_IN_GIT_BASH = re.compile(r"^/([A-Za-z])(?:/|$)")
WHOLE_PATH = re.compile(r"[/~]|[A-Za-z]:[\\/]|\\\\")
SLASH = r"[\\/]+"  # any number, because JSON doubles a "\"


def straighten(path: str) -> str:
    """
    One way to write a path on a drive, because Windows takes / as well. Any other path stays as it is.
    """
    return f"{path[0].upper()}{path[1:]}".replace("\\", "/") if ON_A_DRIVE.match(path) else path


def join_path(folder: str, path: str) -> str:
    """
    The whole path of a file that a command names, from the folder that the command runs in.
    """
    if ON_A_DRIVE.match(folder):
        path = DRIVE_IN_GIT_BASH.sub(r"\1:/", path.replace("\\", "/"))
    path = straighten(find_home(path))
    return posixpath.normpath(path if ON_A_DRIVE.match(path) else posixpath.join(folder, path))


def spell_path(path: str) -> str:
    """
    A pattern that finds the path however it is written.
    """
    drive, rest = (path[0], path[2:]) if ON_A_DRIVE.match(path) else ("", path)
    start = rf"(?:{drive}:|/(?:mnt/|cygdrive/)?{drive})" if drive else ""
    return start + SLASH.join(r"(?:\\? |%20)".join(map(re.escape, step.split(" "))) for step in rest.split("/"))


def find_home(path: str) -> str:
    """
    Put the home folder in place of a ~.
    """
    try:
        return os.path.expanduser(path)
    except ValueError:  # no name that a person could have
        return path
