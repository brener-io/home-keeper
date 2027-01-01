"""
Reads what the settings remember of a try-out that was kept, and refuses it when it can't be trusted.
"""

from __future__ import annotations

import json
import os
import re
from pathlib import Path
from typing import NamedTuple

from keeper.errors import SetupError
from keeper.git import find_commit, read_blobs
from keeper.paths import is_note
from keeper.settings import CONFIG, GIT_ID, HOME, read_group

HAS_A_COMMIT = re.compile(r'"starting_commit"\s*:\s*(?!"")')


class Record(NamedTuple):
    commit: str  # that the try-out began from
    left: dict[str, str]  # Git's id of each note as the clean-up left it, and "" where it left none
    moved: dict[str, str]  # the path that a note had before, by the one that it got
    split: dict[str, list[str]]  # the new notes of each one that was split. An older version knew of none


def read_record(root: Path) -> Record | None:
    """
    None without a kept try-out. Once home-keeper is taken out, the last commit still has the settings until the person
    commits that.
    """
    texts = [text for text in (read_settings(root), read_blobs(root, [CONFIG], "HEAD:").get(CONFIG)) if text]
    for text in texts:
        try:
            settings = json.loads(text)
        except ValueError:
            continue  # broken by hand, so the ones of the last commit count
        return check_record(root, settings.get("try_out")) if isinstance(settings, dict) else None
    if any(HAS_A_COMMIT.search(text) for text in texts):
        raise SetupError(f"{CONFIG}, which remembers them, is damaged")
    return None


def read_settings(root: Path) -> str:
    try:
        return (root / CONFIG).read_bytes().decode(errors="replace")
    except OSError:
        return ""


def check_record(root: Path, given: object) -> Record | None:
    """
    Anybody can edit the settings, so nothing in them may lead to a file that isn't a note of this project.
    """
    if given is None:
        return None
    damaged = SetupError(f"what {CONFIG} remembers of the try-out is damaged")
    try:
        commit, left, moved, split = read_group("try_out", given).values()
    except SetupError:
        raise damaged from None
    if not commit:
        return None
    ids = [commit, *(blob for blob in left.values() if blob != "")]
    if not all(isinstance(text, str) and GIT_ID.fullmatch(text) for text in ids):
        raise damaged
    if not all(isinstance(first, str) and left.get(path) for path, first in moved.items()):
        raise damaged
    if not all(isinstance(to, list) and to for to in split.values()):
        raise damaged
    parts = [path for to in split.values() for path in to]
    if not all(isinstance(path, str) and left.get(path) for path in parts):
        raise damaged
    if len({*parts}) < len(parts) or {*parts} & {*moved}:
        raise damaged
    if len({*moved.values()}) < len(moved) or not all(map(is_own_note, {*left, *moved.values(), *split})):
        raise damaged
    if not find_commit(root, commit):
        raise SetupError(
            f"Git doesn't have the commit with them here, {commit[:12]}. Another computer or the Git server can still"
            " have it, for example in a branch that starts with before-home-keeper-"
        )
    return Record(commit, left, moved, split)


def is_own_note(path: str) -> bool:
    steps = path.lower().split("/")
    is_plain = not {"", ".", "..", ".git"} & set(steps) and "\0" not in path
    is_odd_on_windows = os.name == "nt" and bool({"\\", ":"} & set(path))
    return is_note(path) and is_plain and steps[0] != HOME and not is_odd_on_windows
