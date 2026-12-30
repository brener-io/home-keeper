"""
Finds what would be gone for good with home-keeper: what only this computer has, and Git doesn't.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import NamedTuple

from keeper.cleanup import ANY_COPY, is_in_last_commit
from keeper.copy_changes import find_changes_from_before
from keeper.copy_state import State, look_at_copy
from keeper.files import TEXTS, find_files_of_others
from keeper.git import has_a_commit
from keeper.kept_handoffs import find_handoff_files, name_handoff, read_handoff
from keeper.records import make_record
from keeper.settings import CONFIG, DEFAULTS, WORK
from keeper.wording import count_as


class Kept(NamedTuple):
    what: str
    names: list[str]  # for the person
    files: list[Path]
    needs_key: bool = False  # home-keeper's own key in Git's folder, without which it can't be read


def find_kept(folder: Path) -> list[Kept]:
    """
    In the work folder of this one. What was used, or is only a note of home-keeper to itself, isn't in here.
    """
    work, others = folder / WORK, find_files_of_others(folder)
    what = f"{count_as(len(others), 'path')} that home-keeper didn't put in {WORK}"
    theirs = Kept(what, [path.relative_to(folder).as_posix() for path in others], others)
    return [kept for kept in (theirs, *find_handoffs(folder), find_copies(work), *find_words(work)) if kept.files]


def find_handoffs(folder: Path) -> list[Kept]:
    unused, texts = {}, sorted((folder / WORK / TEXTS).glob("*"))
    for file in find_handoff_files(folder):
        handoff = read_handoff(file)
        if not (handoff and handoff.used):
            unused[file] = name_handoff(handoff) if handoff else f"{file.name}, which can't be read"
    return [
        Kept(f"{count_as(len(unused), 'handoff')} that no session used", list(unused.values()), list(unused)),
        Kept(f"{count_as(len(texts), 'text')} of a handoff that wasn't saved", [file.name for file in texts], texts),
    ]


def find_copies(work: Path) -> Kept:
    copies = sorted((work / "cleaned").glob("*.copy"))
    names = [name_copy(file) for file in copies]
    about = [file.with_suffix(".json") for file in copies]
    return Kept(f"{count_as(len(copies), 'kept copy')} of a file".replace("copys", "copies"), names, [*copies, *about])


def name_copy(file: Path) -> str:
    """
    The file that it is a copy of.
    """
    try:
        return make_record(ANY_COPY, json.loads(file.with_suffix(".json").read_text(encoding="utf-8"))).file
    except (OSError, ValueError, TypeError):  # damaged
        return file.name


def find_words(work: Path) -> list[Kept]:
    """
    What the person said and what they weren't told yet. Only how many, because a private name can be in it.
    """
    fine, waiting = (sorted((work / part).glob("*.json")) for part in ("fine", "waiting"))
    return [
        Kept(f"{count_as(len(fine), 'answer')} of the person that something is fine here", [], fine, needs_key=True),
        Kept(f"{count_as(len(waiting), 'message')} that nobody was told yet", [], waiting, needs_key=True),
    ]


def find_uncommitted(root: Path) -> list[Kept]:
    """
    What somebody wrote in the settings or in the copy itself, when the last commit doesn't have it.
    """
    copy = look_at_copy(root)
    is_from_before = not copy.version and copy.state != State.NONE
    changed = list(find_changes_from_before(root) if is_from_before else copy.changed)
    if (root / CONFIG).is_file() and not are_first_settings(root / CONFIG):
        changed.insert(0, CONFIG)
    has_commit = has_a_commit(root)
    changed = [path for path in changed if (root / path).is_file()]
    changed = [path for path in changed if not (has_commit and is_in_last_commit(root, path))]
    what = f"{count_as(len(changed), 'file')} that somebody changed, which the last commit doesn't have"
    return [Kept(what, changed, [root / path for path in changed])] if changed else []


def are_first_settings(file: Path) -> bool:
    """
    As install writes them, so nobody chose anything yet.
    """
    try:
        return json.loads(file.read_text(encoding="utf-8")) == DEFAULTS
    except (OSError, ValueError):
        return False
