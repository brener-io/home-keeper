"""
Shows a person what a try-out made of their notes, in numbers.
"""

from __future__ import annotations

from collections import Counter
from pathlib import Path

from keeper.errors import SetupError
from keeper.note_files.changes import Kind, NoteChange
from keeper.note_files.compare import Comparison, Side, compare
from keeper.note_files.reading_map import Note, count
from keeper.try_out_place import TryOut, find_gone_branches, find_try_out
from keeper.try_outs.view import COMMAND, tell_there_is_none
from keeper.wording import count_as, join_words, print_some, say_words, start_sentence

# So that all of it fits on one screen, a long line included
MOST_ROWS = 3
MOST_NAMED = 2
MOST_LETTERS = 36  # of a path

NOTHING = "nothing that can be counted."
AT_THE_START = "at the start of every conversation"  # what loads by itself
OUTSIDE = "Outside the project or in a submodule, so their words aren't counted:"


def compare_try_out(root: Path, shows_all: bool) -> int:
    one = find_try_out(root)
    if not one:
        tell_there_is_none()
        return 0
    insist_both_are_there(root, one)
    comparison = compare(root, one.starting_ref, one.branch_ref)
    for line in [*say_first(comparison), *explain(comparison)]:
        print(line)
    tell_figures(comparison.before, comparison.after)
    tell_changes(comparison.changes, shows_all)
    if shows_all:
        tell_which(comparison)
    else:
        print(f"\nEvery note, and what is wrong with one: {COMMAND} compare --all")
    return 0


def insist_both_are_there(root: Path, one: TryOut) -> None:
    if not one.setup:
        raise SetupError(
            "the try-out was stopped while it was being made, so there is nothing to compare. Remove it, and start "
            f"again: {COMMAND} remove"
        )
    gone = find_gone_branches(root, one)
    if gone:
        raise SetupError(f"the branch {gone[0]} is gone, so there is nothing to compare. What is left: {COMMAND}")


def say_first(comparison: Comparison) -> list[str]:
    """
    What a person would want to know before any number. There are always two lines, so that neither is missed.
    """
    groups = (("Better", say_better(comparison)), ("Not better", say_not_better(comparison)))
    return [f"{name}: {' '.join(map(start_sentence, said or [NOTHING]))}" for name, said in groups]


def say_better(comparison: Comparison) -> list[str]:
    before, after = comparison.before, comparison.after
    said = []
    if after.loaded < before.loaded and after.has_rules_for_agents:
        said.append(f"the AI reads less {AT_THE_START}, {say_sizes(before.loaded, after.loaded)}.")
    if after.sent < before.sent and after.has_rules_for_agents and not comparison.is_little:
        said += say_together(comparison, "less to read")
    if after.has_rules_for_agents and not before.has_rules_for_agents:
        said.append("there are rules for agents now.")
    if comparison.now_reached:
        number = count_as(len(comparison.now_reached), "note")
        said.append(f"the AI now finds {number} that it didn't find before, {say_size(comparison.now_reached)}.")
    gone = comparison.wrong_gone
    if gone:
        said.append(f"{count_as(gone, 'note')} that broke a rule {'is' if gone == 1 else 'are'} gone.")
    right = len(comparison.now_right)
    if right:
        breaks, it = ("breaks", "it") if right == 1 else ("break", "they")
        said.append(f"{count_as(right, 'note')} no longer {breaks} a rule that {it} broke before.")
    return said


def say_not_better(comparison: Comparison) -> list[str]:
    before, after = comparison.before, comparison.after
    said = []
    if after.loaded > before.loaded:
        said.append(f"the AI reads more {AT_THE_START}, {say_sizes(before.loaded, after.loaded)}.")
    if not after.has_rules_for_agents:
        still = "no rules for agents any more" if before.has_rules_for_agents else "still no rules for agents"
        said.append(f"there are {still}, so nothing leads the AI to a note.")
    elif comparison.is_little:
        said += say_together(comparison, "about as much to read as before")
    elif after.sent > before.sent:
        said += say_together(comparison, "more to read")
        said[-1] += say_where_it_comes_from(comparison)
    left = comparison.no_longer_reached
    if left:
        are, them = ("is", "it") if len(left) == 1 else ("are", "them")
        number = count_as(len(left), "note")
        said.append(f"{number} {are} still there, but the AI no longer finds {them}, {say_size(left)}.")
    wrong = len(comparison.now_wrong)
    if wrong:
        said.append(f"{count_as(wrong, 'note')} newly {'breaks' if wrong == 1 else 'break'} a rule.")
    return said


def say_together(comparison: Comparison, how_much: str) -> list[str]:
    """
    With the notes that only a link leads to. Without any of those, what is loaded says it all, unless that is the same.
    """
    before, after = comparison.before, comparison.after
    sizes = say_sizes(before.sent, after.sent)
    if before.sent > before.loaded or after.sent > after.loaded:
        return [f"with the notes it opens only when needed, the AI has {how_much}, {sizes}."]
    return [f"the AI has {how_much}, {sizes}."] if before.loaded == after.loaded else []


def say_where_it_comes_from(comparison: Comparison) -> str:
    """
    More to read is no bad news when it is a note that nobody found before. Empty when it is nothing of these.
    """
    found, reached = comparison.now_reached, comparison.after.reached
    kinds = {change.path: change.kinds for change in comparison.changes}
    new = [note for note in reached if Kind.NEW in kinds.get(note.path, ())]
    read_before = {note.path for note in reached} - {note.path for note in found}
    longer = sum(
        (change.after or 0) - (change.before or 0)
        for change in comparison.changes
        if Kind.LONGER in change.kinds and change.path in read_before
    )
    parts = []
    if found:
        parts.append(f"{count_as(len(found), 'note')} found now ({say_size(found)})")
    if new:
        parts.append(f"{count_as(len(new), 'new note')} ({say_size(new)})")
    if longer:
        parts.append(f"longer notes ({say_words(longer)})")
    return f" It comes from {join_words(parts)}." if parts else ""


def say_sizes(before: int, after: int) -> str:
    return f"{say_words(after)} now and {before:,} before"


def say_size(notes: list[Note]) -> str:
    return say_words(count(notes))


def explain(comparison: Comparison) -> list[str]:
    """
    What the figures don't show by themselves.
    """
    outside = name_outside(comparison.before, comparison.after)
    if not outside:
        return []
    named = [shorten_path(name) for name in outside[:MOST_NAMED]]
    more = f" and {len(outside) - MOST_NAMED} more" if len(outside) > MOST_NAMED else ""
    return [f"{OUTSIDE} {', '.join(named)}{more}."]


def name_outside(before: Side, after: Side) -> list[str]:
    names = sorted({*before.outside, *after.outside})
    return [
        f"{name}{' (only before)' * (name not in after.outside)}{' (only now)' * (name not in before.outside)}"
        for name in names
    ]


def tell_figures(before: Side, after: Side) -> None:
    print("\n| | Before | After |\n| --- | --- | --- |")
    print(f"| Words that load by themselves | {before.loaded:,} | {after.loaded:,} |")
    print(f"| Words that agents are sent to read | {before.sent:,} | {after.sent:,} |")
    print(f"| Words in the notes that the rules look at | {before.written:,} | {after.written:,} |")
    print(f"| Notes that follow the rules | {before.right} of {before.notes} | {after.right} of {after.notes} |")


def tell_changes(changes: list[NoteChange], shows_all: bool) -> None:
    if not changes:
        print("\nNo note changed.")
        return
    number = Counter(kind for change in changes for kind in change.kinds)
    kinds = ", ".join(f"{number[kind]} {kind.value}" for kind in Kind if number[kind])
    is_cut = len(changes) > MOST_ROWS and not shows_all
    print(f"\n{count_as(len(changes), 'note')} changed: {kinds}.{' The biggest changes:' if is_cut else ''}\n")
    print("| Note | What happened | Before | After |\n| --- | --- | --- | --- |")
    for change in changes[:MOST_ROWS] if is_cut else changes:
        path = put_in_a_cell(change.path if shows_all else shorten_path(change.path))
        what = ", ".join(kind.value for kind in change.kinds)
        if shows_all and Kind.MOVED in change.kinds:
            what = what.replace(Kind.MOVED.value, f"moved from {put_in_a_cell(change.old_path)}", 1)
        before, after = ("" if words is None else f"{words:,}" for words in (change.before, change.after))
        print(f"| {path} | {what} | {before} | {after} |")


def shorten_path(path: str) -> str:
    """
    Without its middle, because its start and its end say the most.
    """
    if len(path) <= MOST_LETTERS:
        return path
    start = MOST_LETTERS // 3
    return f"{path[:start]}...{path[start + 3 - MOST_LETTERS :]}"


def put_in_a_cell(path: str) -> str:
    """
    A name can hold what would end its cell or its row.
    """
    return " ".join(path.splitlines()).replace("|", "\\|")


def tell_which(comparison: Comparison) -> None:
    """
    The notes behind the numbers.
    """
    before, after = comparison.before, comparison.after
    for title, names in (
        (OUTSIDE, name_outside(before, after)),
        ("There already, but agents weren't sent to it before:", sorted(note.path for note in comparison.now_reached)),
        (
            "Still there, but agents are no longer sent to it:",
            sorted(note.path for note in comparison.no_longer_reached),
        ),
        ("Breaks a rule now:", [message for _, (_, message) in sorted(after.problems.items())]),
    ):
        if names:
            print(f"\n{title}")
            print_some(names, "")
