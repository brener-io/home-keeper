"""
Shows a person what a try-out made of their notes, on one screen.
"""

from __future__ import annotations

from itertools import zip_longest
from pathlib import Path
from typing import NamedTuple

from keeper.errors import SetupError
from keeper.git import find_changed_files, find_project_folder, find_worktrees
from keeper.note_files.changes import Kind, NoteChange
from keeper.note_files.compare import Comparison, Side, compare
from keeper.note_files.tree import grow_tree
from keeper.panel import Bar, Halves, Line, Row, Section, draw_panel
from keeper.try_out_place import TryOut, find_try_out
from keeper.try_outs.compare import explain, insist_both_are_there, warn
from keeper.try_outs.keep import insist_it_can_be_kept
from keeper.try_outs.make import insist_it_can_go
from keeper.try_outs.splits import find_splits
from keeper.try_outs.stage import FoundStage, Stage, find_stage
from keeper.try_outs.view import MOST_ON_A_SCREEN, SHOW_ALL, say_not_shown, tell_there_is_none
from keeper.wording import say_words

LABEL = 9  # letters for what happened
INDENT = "  "


class Choices(NamedTuple):
    offered: list[str]
    why: str = ""  # one that somebody could expect isn't there


def show_result(root: Path, shows_all: bool, columns: int) -> int:
    one = find_try_out(root)
    if not one:
        tell_there_is_none()
        return 0
    insist_both_are_there(root, one)
    comparison = compare(root, one.starting_ref, one.branch_ref, find_splits(root, one))
    ranked = rank_changes(comparison)
    shown = ranked if shows_all else ranked[:MOST_ON_A_SCREEN]
    parts: list[Halves | Section] = []
    found = find_stage(root, one)
    first = [*filter(None, [found.progress.said]), *warn(comparison)]
    if first:
        parts.append(Section("", [Line(text=text) for text in first]))
    project = find_project_folder(find_worktrees(root)[0]).name
    parts.append(Halves("BEFORE", "AFTER", make_rows(project, comparison, shown)))
    reason = say_why_it_stays(root, one)
    choices = Choices(["Decide later"])
    if not reason:
        choices = find_choices(found, bool(found.progress.done), say_why_not_kept(one, found))
    offered = [*choices.offered]
    if len(shown) < len(ranked):
        changes = sum(bool(change.kinds) for change in ranked[len(shown) :])
        parts.append(Section("", [Line(text=say_not_shown(changes, len(ranked) - len(shown) - changes))]))
        offered.append(SHOW_ALL)
    more = explain(comparison)
    if has_uncommitted(one):
        more.append("There is work in the try-out that isn't committed. It isn't counted here.")
    parts.append(Section("WHAT THE AI HAS TO READ", [*draw_bars(comparison), *map(add_space, more)]))
    parts.append(Section("YOUR WAY BACK", draw_way_back(reason, found)))
    if choices.why:
        parts.append(Section("", [Line(text=choices.why)]))
    title = "THE RESULT SO FAR" if found.progress.open else "THE RESULT"
    print(draw_panel(f"2 of 2 · {title}", parts, offered, columns))
    return 0


def find_choices(found: FoundStage, has_numbers: bool, refusal: str) -> Choices:
    """
    Only what the other commands then do.
    """
    is_in = bool(found.place or found.part_in)
    last = "Remove the separate folder" if is_in else "Keep nothing"
    if found.stage is Stage.IN_PROJECT:
        return Choices([last])
    goes_on = found.progress.open and not found.is_joined
    if refusal:
        return Choices(["Go on" if goes_on else "Decide later", last], f"It can't be kept like this: {refusal}")
    waits = "Your newest work is only half in, and waits for your choice."
    why = waits if found.stage is Stage.WAITS_FOR_CHOICE else ""
    if goes_on:
        can_keep = has_numbers and found.can_leave_out_what_is_open and not why
        return Choices(["Go on", *(["Keep only what is done"] if can_keep else []), last], why)
    if is_in or not has_numbers:
        return Choices(["Finish it" if is_in else "Keep all", last], why)
    if found.can_leave_out:
        return Choices(["Keep all", "Keep all except...", last])
    why = f"{why} So" if why else "Your newest work is in the try-out already, so"
    return Choices(["Keep all", last], f"{why} no number can be left out any more.")


def say_why_not_kept(one: TryOut, found: FoundStage) -> str:
    """
    Nothing, when it can be kept or finished now, or is in the project already.
    """
    if found.stage is Stage.IN_PROJECT:
        return ""
    try:
        insist_it_can_be_kept(one, found)
    except SetupError as reason:
        return f"{reason}"
    return ""


def rank_changes(comparison: Comparison) -> list[NoteChange]:
    """
    Of every note that the settings don't leave alone, the biggest change first. One that didn't change has no kinds.
    """
    before, after = comparison.before.words, comparison.after.words
    changed = [
        change
        for change in comparison.changes
        if change.old_path in before or not after.keys().isdisjoint([change.path, *find_parts(change)])
    ]
    known = {path for change in changed for path in (change.path, *find_parts(change))}
    same = [NoteChange(path, (), words, words, path) for path, words in after.items() if path not in known]
    return [*changed, *sorted(same, key=lambda one: (-(one.after or 0), one.path))]


def find_parts(change: NoteChange) -> list[str]:
    """
    The new notes of one that was split, as far as they are written, and without one that has its own path.
    """
    parts = change.split.parts if change.split else []
    return [part.path for part in parts if part.is_written and part.path != change.path]


def make_rows(project: str, comparison: Comparison, shown: list[NoteChange]) -> list[Row]:
    before = {change.old_path: "" for change in shown}
    after = {change.path: name_kind(change) for change in shown}
    after.update({path: "split off" for change in shown for path in find_parts(change)})
    left, right = grow(project, comparison.before, before), grow(project, comparison.after, after)
    return [Row(*pair) for pair in zip_longest(left, right)]


def grow(project: str, side: Side, labels: dict[str, str]) -> list[Line]:
    """
    One half. When nothing at all happened to a note, its label is empty.
    """
    room = max(map(len, labels.values()), default=0) and LABEL + 2
    lines = []
    for branch in grow_tree(project, labels.keys() & side.words.keys()):
        end = ""
        if branch.path in side.words:
            words = side.words[branch.path]
            size = "a link" if words is None else f"{words:,}"
            end = f"{size}{f'  {labels[branch.path]}'.ljust(room) if room else ''}"
        lines.append(Line(branch.start, branch.name, end, branch.under, is_name=True))
    return lines


def name_kind(change: NoteChange) -> str:
    """
    Only the first one, for there is room for one word. The figures beside it say whether it got shorter as well.
    """
    if not change.kinds:
        return ""
    return "a link" if change.kinds[0] is Kind.LINK else change.kinds[0].value


def draw_bars(comparison: Comparison) -> list[Line | Bar]:
    sizes = {"before ": comparison.before.sent, "after  ": comparison.after.sent}
    most = max(*sizes.values(), 1)
    return [Bar(f"{INDENT}{name}", words / most, say_words(words)) for name, words in sizes.items()]


def add_space(text: str) -> Line:
    return Line(INDENT, text, under=INDENT)


def say_why_it_stays(root: Path, one: TryOut) -> str:
    """
    Nothing, when it can be removed from the person's own folder.
    """
    try:
        insist_it_can_go(find_worktrees(root)[0], one)
    except SetupError as reason:
        return f"{reason}"
    return ""


def has_uncommitted(one: TryOut) -> bool:
    try:
        return bool(find_changed_files(one.folder))
    except (OSError, SetupError):
        return False  # its folder is gone, or no longer one of Git


def draw_way_back(reason: str, found: FoundStage) -> list[Line]:
    now = "remove the try-out, and nothing has changed"
    if found.where:
        then = "so the separate folder can go" if found.place else "and that stays there"
        now = found.where if found.is_unfinished else f"{found.where}, {then}"
    start = f"{INDENT}later    "
    return [
        Line(f"{INDENT}now      ", reason or now, under=" " * len(start)),
        Line(start, "go back to [S], your notes as they were", under=" " * len(start)),
    ]
