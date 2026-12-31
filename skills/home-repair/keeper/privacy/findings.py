"""
What a model found, and what waits to be told.
"""

from __future__ import annotations

import json
import re
import time
from collections.abc import Iterable
from pathlib import Path
from typing import NamedTuple

from keeper.files import read_if_there, write_whole
from keeper.git import Notes
from keeper.model_use.ask import KINDS, Finding
from keeper.wording import count_as

MEANS = {
    "private": "may hold something private, such as details of a real person, a password or a key",
    "other-project": "may tell about another project, client or employer",
    "task-list": "reads like a list of open work or ideas",
    "copy": "may say again what is written elsewhere",
    "not-needed": "may be a leftover that nobody needs",
    "wrong-place": "may be in the wrong folder",
}
PRIVATE = ("private", "other-project")
ON_A_LINE = (*PRIVATE, "copy")  # the others are about a whole file
MOST_FINDINGS = 10  # in one message. Codex cuts a long one short.

# How the person says that they aren't asked again
KEEP_A_FILE = (
    'To keep a file and not be asked again, the person can type "fine file" and its path as their whole message.'
)


class Fresh(NamedTuple):
    """
    What an agent just wrote, and what the project held before.
    """

    texts: Notes
    unread: list[str]  # too much for one sweep
    project: Notes
    ignored: Iterable[str]  # by Git
    session: str = ""  # that has it read, or empty when nobody can tell


class Point(NamedTuple):
    """
    What is kept of a finding until the next message.

    None of what the model said about it, because any kind of finding can repeat private words.
    """

    file: str
    kind: str
    line: int  # 0 when it is about the whole file, or the line wasn't found
    elsewhere: str  # the file that says the same already, if the model named one


class Waiting(NamedTuple):
    """
    What the next message brings along.
    """

    points: list[Point]
    notes: list[str]


class Reading(NamedTuple):
    """
    What came of asking a model. What may be private isn't in it, because that is kept until the person answers.
    """

    points: list[Point]
    failed: str


def say_are_new(words: int) -> str:
    return f"{count_as(words, 'word')} {'is' if words == 1 else 'are'} new"


def match_path(path: str) -> re.Pattern[str]:
    """
    Finds it as a whole path, and not as a part of another one.
    """
    return re.compile(rf"(?<![\w./-])(?:\./)?{re.escape(path)}(?![\w/-]|\.\w)")


def find_point(root: Path, finding: Finding, paths: Iterable[str]) -> Point:
    line, elsewhere = 0, ""
    if finding.kind in ON_A_LINE and finding.words.strip():
        first = finding.words.strip().split("\n")[0]
        lines = (read_if_there(root / finding.file) or "").splitlines()
        line = next((number for number, line in enumerate(lines, 1) if first in line), 0)
    if finding.kind == "copy":
        why = match_path(finding.file).sub(" ", finding.why)  # its own path may have that of another file in it
        elsewhere = max((path for path in paths if match_path(path).search(why)), key=len, default="")
    return Point(finding.file, finding.kind, line, elsewhere)


def describe_point(point: Point) -> str:
    where = f"{point.file}, line {point.line}," if point.line else point.file
    means = f"may say again what {point.elsewhere} says" if point.elsewhere else MEANS[point.kind]
    return f"{where} {means}"


def keep_for_next_message(folder: Path, waiting: Waiting, session: str = "") -> None:
    """
    The name of the file says which session it waits for, if one is known.
    """
    if waiting.points or waiting.notes:
        name = f"{time.time_ns()}.{session}" if session else str(time.time_ns())
        write_whole(folder / "waiting" / f"{name}.json", waiting)


def read_waiting(files: list[Path]) -> Waiting:
    """
    What two sessions found in the same file is there twice, and is said once.
    """
    points: dict[tuple[str, str, int], Point] = {}
    notes: dict[str, None] = {}
    for file in files:
        try:
            kept = json.loads(file.read_text(encoding="utf-8"))
            if not (isinstance(kept, list) and len(kept) == 2 and all(isinstance(part, list) for part in kept)):
                raise ValueError("not what the sweep keeps")
            found = [read_point(one) for one in kept[0]]
        except ValueError:
            notes["Something the sweep had kept for this message was damaged and couldn't be read."] = None
            continue
        for point in found:
            points.setdefault((point.file, point.kind, point.line), point)
        notes.update(dict.fromkeys(map(str, kept[1])))
    return Waiting(list(points.values()), list(notes))


def read_point(kept: object) -> Point:
    if not (isinstance(kept, list) and len(kept) == len(Point._fields)):
        raise ValueError("not a finding")
    file, kind, line, elsewhere = kept
    if not (isinstance(file, str) and isinstance(kind, str) and kind in KINDS):
        raise ValueError("not a finding")
    if not (isinstance(line, int) and isinstance(elsewhere, str)):
        return Point(file, kind, 0, "")  # from an older home-keeper, which kept words of the model too
    return Point(file, kind, line, elsewhere)
