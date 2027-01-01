"""
Reads the plan of a clean-up that an agent wrote, and refuses one that doesn't fit the notes.
"""

from __future__ import annotations

import json
import posixpath
import unicodedata
from collections.abc import Collection
from enum import Enum
from pathlib import Path
from typing import Any, NamedTuple

from keeper.errors import SetupError
from keeper.note_files.commit_files import CommitFiles, is_inside
from keeper.note_files.new_places import find_wrong_places
from keeper.note_files.rules import Problems, find_problems
from keeper.paths import ON_A_DRIVE, is_note
from keeper.settings import parse_config
from keeper.wording import count_note, say_words, shorten_line

MOST_SAID = 20  # reasons in one refusal
FRONT_PAGE = "readme.md"  # in any case
NEEDS_A_FRONT_PAGE = 5  # new notes of one split, the front page too


class Do(Enum):
    SHORTEN = "shorten"
    MOVE = "move"
    JOIN = "join"
    SPLIT = "split"
    REMOVE = "remove"
    FIX = "fix"
    ADD = "add"
    LEAVE = "leave"  # although it breaks a rule. It isn't a change, so it gets no number


# What else each of them has. There is no place for words of the agent's own, because those can hold something private.
MAY_HAVE = {
    Do.SHORTEN: {"words", "to"},
    Do.MOVE: {"words", "to"},
    Do.JOIN: {"to"},
    Do.SPLIT: {"to"},
    Do.REMOVE: {"why"},
    Do.ADD: {"why"},
}
MUST_HAVE = {Do.SHORTEN: {"words"}, Do.MOVE: {"to"}, Do.JOIN: {"to"}, Do.SPLIT: {"to"}}
MAKES = (Do.MOVE, Do.SPLIT)  # the notes in its "to". For the others those have to be there
WHY = {
    Do.REMOVE: {"finished": "it's finished", "untrue": "it's no longer true", "copy": "it's written elsewhere"},
    Do.ADD: {
        "ideas": "for new ideas",
        "tasks": "for open work",
        "rules": "with rules for agents",
        "parts": "with parts of other notes",
    },
}


class Step(NamedTuple):
    number: int  # as the person names it. 0 for a note that is left alone
    note: str
    do: Do
    words: int | None  # about how long it gets
    to: list[str]
    why: str  # as the person reads it


class Plan(NamedTuple):
    steps: list[Step]
    notes: dict[str, int | None]  # the words of each one now
    problems: Problems


def read_plan(file: Path, files: CommitFiles) -> Plan:
    """
    Against the notes of a commit, because a try-out starts from there. The rules are those of the settings in the plan,
    which the setup would write, or else the usual ones.
    """
    said = read_json(file)
    if not isinstance(said, dict) or not isinstance(said.get("notes"), list) or said.keys() - {"notes", "settings"}:
        raise SetupError('the plan must be one JSON object with a list "notes", and "settings" if it changes any')
    try:
        config = parse_config(json.dumps(said.get("settings", {})))
    except SetupError as wrong:
        raise SetupError(f"{wrong}, in the plan") from None
    reader = Reader(files)
    steps = [step for place, one in enumerate(said["notes"], 1) if (step := reader.read_step(place, one))]
    reader.compare_steps(steps)
    problems = find_problems(files.notes, config)
    named = {step.note for step in steps}
    left_out = [message for (_, path), (_, message) in sorted(problems.items()) if path not in named]
    advice = []
    if left_out and not reader.wrong:
        reader.wrong += [f"left out: {message}" for message in left_out]
        advice = [f'Each of those needs a step. With "do": "{Do.LEAVE.value}" it stays as it is.']
    if reader.wrong:
        more = [f"and {len(reader.wrong) - MOST_SAID} more"] if len(reader.wrong) > MOST_SAID else []
        said = ["this plan doesn't fit the notes, so nothing was drawn:", *reader.wrong[:MOST_SAID], *more, *advice]
        raise SetupError("\n  - ".join(said))
    return Plan(steps, files.count_notes(config), problems)


def read_numbered_notes(file: Path) -> list[str]:
    """
    The note of each step that has a number, in a plan that the person said yes to.
    """
    return [shorten_line(f"{one.get('note')}") for one in read_numbered_steps(file)]


def read_agreed_splits(file: Path) -> dict[int, tuple[str, list[str]]]:
    """
    Each note that such a plan splits, with the paths of its new notes, by its number.
    """
    return {
        number: (f"{one.get('note')}", [f"{path}" for path in one["to"]])
        for number, one in enumerate(read_numbered_steps(file), 1)
        if one["do"] == Do.SPLIT.value and isinstance(one.get("to"), list)
    }


def read_planned_places(file: Path, numbers: Collection[int]) -> set[str]:
    """
    Where these numbers of the plan would put a note. Empty when the plan can't be read, which is said elsewhere.
    """
    try:
        steps = read_numbered_steps(file)
    except SetupError:
        return set()
    going = [step for number, step in enumerate(steps, 1) if number in numbers]
    places = [step.get("note") if step["do"] == Do.ADD.value else step.get("to") for step in going]
    return {
        place for some in places for place in (some if isinstance(some, list) else [some]) if isinstance(place, str)
    }


def read_numbered_steps(file: Path) -> list[dict[str, Any]]:
    """
    It isn't compared with the notes again, because those have changed since, and another version can have other rules.
    """
    said = read_json(file)
    steps = said.get("notes") if isinstance(said, dict) else None
    if not isinstance(steps, list) or not all(isinstance(one, dict) for one in steps):
        raise SetupError("the plan has no list of steps that can be read")
    unknown = [f"{one.get('do')}" for one in steps if one.get("do") not in [do.value for do in Do]]
    if unknown:
        raise SetupError(f"the plan has a step that this version doesn't know: {shorten_line(unknown[0])}")
    return [one for one in steps if one["do"] != Do.LEAVE.value]


def read_json(file: Path) -> object:
    try:
        return json.loads(file.read_text(encoding="utf-8-sig"))
    except OSError as problem:
        raise SetupError(f"the plan can't be read: {problem}") from None
    except ValueError as problem:
        raise SetupError(f"the plan is not valid JSON: {problem}") from None


class Reader:
    """
    Gathers all that is wrong, so that an agent can put it right in one go.
    """

    def __init__(self, files: CommitFiles) -> None:
        self.files = files
        self.wrong: list[str] = []
        self.number = 0
        # An agent can write an accent in another way than Git has it.
        self.known = {unicodedata.normalize("NFC", path): path for path in files.notes}

    def find(self, path: str) -> str:
        return self.known.get(unicodedata.normalize("NFC", path), path)

    def read_step(self, place: int, said: object) -> Step | None:
        """
        Also one that is wrong, as far as it can be understood, so that it can still be compared with the others.
        """
        step = self.understand(f"step {place}", said)
        if not step or step.do is Do.LEAVE:
            return step
        self.number += 1
        return step._replace(number=self.number)

    def understand(self, where: str, said: object) -> Step | None:
        if not isinstance(said, dict) or not isinstance(said.get("note"), str):
            self.wrong.append(f'{where} must be an object with the path of a "note"')
            return None
        note = self.find(said["note"])
        where = f"{where}, {note},"
        if said.get("do") not in [do.value for do in Do]:
            self.wrong.append(f'{where} must have a "do" that is one of {", ".join(do.value for do in Do)}')
            return None
        do = Do(said["do"])
        more = said.keys() - {"note", "do"}
        if more - MAY_HAVE.get(do, set()) or MUST_HAVE.get(do, set()) - more:
            may, must = (", ".join(sorted(those.get(do, ()))) or "nothing" for those in (MAY_HAVE, MUST_HAVE))
            self.wrong.append(f'{where} is to "{do.value}": beside that it needs {must}, and can have {may}')
            return None
        self.look_at_note(where, note, do)
        return Step(
            0,
            note,
            do,
            self.read_words(where, note, said["words"]) if "words" in more else None,
            self.read_places(where, do, said["to"]) if "to" in more else [],
            self.read_why(where, do, said["why"]) if "why" in more else "",
        )

    def look_at_note(self, where: str, note: str, do: Do) -> None:
        is_there = note in self.files.notes
        if do is Do.ADD:
            if is_there:
                self.wrong.append(f"{where} is there already, so it can't be added")
            elif not is_place(note):
                self.wrong.append(f"{where} is no path of a note in this project")
        elif not is_there:
            is_loose = is_place(note) and (self.files.root / note).is_file()
            why = "isn't committed, so it is no part of a try-out" if is_loose else "isn't there"
            self.wrong.append(f"{where} {why}")
        elif do is Do.SPLIT and note in self.files.links:
            self.wrong.append(f"{where} is only a link to another note, so it can't be split")

    def read_words(self, where: str, note: str, words: object) -> int | None:
        now = count_note(self.files.notes.get(note, ""))
        if type(words) is not int or words < 1:
            self.wrong.append(f"{where} must have a whole number of words")
            return None
        if note in self.files.links:
            self.wrong.append(f"{where} is only a link to another note, so it can't be shortened")
        elif note in self.files.notes and words >= now:
            self.wrong.append(f"{where} has {say_words(now)}, so {words:,} isn't shorter")
        return words

    def read_places(self, where: str, do: Do, to: object) -> list[str]:
        places = [to] if isinstance(to, str) else to if isinstance(to, list) and do is not Do.MOVE else []
        fitting = [self.find(place) for place in places if isinstance(place, str) and is_place(place)]
        if not places or len(fitting) < len(places):
            self.wrong.append(f'{where} must have in "to" the whole path of a note, from the root of this project')
        if do is Do.SPLIT and len(places) == 1:
            self.wrong.append(f"{where} is split into 1 note, and that takes two or more")
        return fitting

    def read_why(self, where: str, do: Do, why: object) -> str:
        known = WHY[do]
        if not isinstance(why, str) or why not in known:
            self.wrong.append(f'{where} can only have as "why" one of {", ".join(known)}')
            return ""
        return known[why]

    def compare_steps(self, steps: list[Step]) -> None:
        """
        What only shows when all of them are read.
        """
        named = [step.note for step in steps]
        self.wrong += [f"{note} has more than one step" for note in sorted(set(named)) if named.count(note) > 1]
        gone = {step.note for step in steps if step.do in (Do.MOVE, Do.JOIN, Do.SPLIT, Do.REMOVE)}
        made = [place for step in steps for place in (step.to if step.do in MAKES else [step.note] * self.is_new(step))]
        for place in sorted(set(made)):
            if made.count(place) > 1 or (place in self.files.notes and place not in gone):
                self.wrong.append(f"{place} would be there twice")
        after = {*self.files.notes} - gone | {*made}
        self.wrong += find_wrong_places({*filter(is_place, made)}, after, gone, self.files)
        self.look_at_folders([step for step in steps if step.do is Do.SPLIT], after)
        for step in steps:
            if step.do not in MAKES:
                self.wrong += [
                    f"{step.note} goes into {place}, which isn't there after this plan"
                    for place in step.to
                    if place not in after or place == step.note
                ]

    def look_at_folders(self, splits: list[Step], after: set[str]) -> None:
        """
        A front page that is there already, and stays, is as good as a new one.
        """
        with_front_page = {posixpath.dirname(path) for path in after if posixpath.basename(path).lower() == FRONT_PAGE}
        for step in splits:
            folders = {*map(posixpath.dirname, step.to)}
            if len(folders) > 1:
                self.wrong.append(f"{step.note} is split into notes that aren't all in one folder")
            if len(step.to) >= NEEDS_A_FRONT_PAGE and folders.isdisjoint(with_front_page):
                self.wrong.append(f"{step.note} is split into five notes or more, without a README.md among them")

    def is_new(self, step: Step) -> bool:
        """
        One that is there already has its reason by now.
        """
        return step.do is Do.ADD and step.note not in self.files.notes


def is_place(path: str) -> bool:
    """
    A path of a note as Git writes it, from the root of the project.
    """
    is_plain = posixpath.normpath(path) == path and "\\" not in path and not ON_A_DRIVE.match(path)
    return is_note(path) and is_plain and is_inside(path)
