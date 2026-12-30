"""
Shows a person what a try-out made of their notes, in numbers.
"""

from __future__ import annotations

from collections import Counter
from collections.abc import Mapping
from pathlib import Path

from keeper.compare import Comparison, Side, compare
from keeper.errors import SetupError
from keeper.git import find_commit
from keeper.note_changes import Kind, NoteChange
from keeper.reading_map import Note, count
from keeper.try_out_place import TryOut, find_try_out, refuse_when_sent_elsewhere
from keeper.try_out_view import COMMAND, print_some, tell_there_is_none
from keeper.wording import count_as

# So that all of it fits on one screen, a long line included
MOST_ROWS = 5
MOST_NAMED = 2
MOST_LETTERS = 36  # of a path


OUTSIDE = "Outside the project or in a submodule, so their words aren't counted:"


def compare_try_out(root: Path, shows_all: bool, env: Mapping[str, str]) -> int:
    refuse_when_sent_elsewhere(env)
    one = find_try_out(root)
    if not one:
        tell_there_is_none()
        return 0
    insist_both_are_there(root, one)
    comparison = compare(root, one.starting_ref, one.branch_ref)
    for line in say_first(comparison):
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
    for branch, ref in ((one.starting_point, one.starting_ref), (one.branch, one.branch_ref)):
        if not find_commit(root, ref):
            raise SetupError(f"the branch {branch} is gone, so there is nothing to compare. What is left: {COMMAND}")


def say_first(comparison: Comparison) -> list[str]:
    """
    What a person would want to know before any number, the bad news first.
    """
    before, after = comparison.before, comparison.after
    said = [say_how_much(before, after, comparison.is_little)]
    if comparison.wrong_gone:
        are = "is" if comparison.wrong_gone == 1 else "are"
        said.append(f"{count_as(comparison.wrong_gone, 'note')} that broke a rule {are} gone.")
    if after.wrong > before.wrong:
        is_good = after.sent <= before.sent and not comparison.is_little
        said.insert(0 if is_good else len(said), say_worse(before, after))
    return [*said, *explain(comparison)]


def warn(comparison: Comparison) -> list[str]:
    """
    Only the bad news, for a screen that shows the figures itself.
    """
    before, after = comparison.before, comparison.after
    is_bad = comparison.is_little or after.sent > before.sent
    said = [say_how_much(before, after, comparison.is_little)] if is_bad else []
    return [*said, say_worse(before, after)] if after.wrong > before.wrong else said


def say_worse(before: Side, after: Side) -> str:
    return f"More notes break a rule than before: {after.wrong}, and it was {before.wrong}."


def explain(comparison: Comparison) -> list[str]:
    """
    What the figures don't show by themselves.
    """
    before, after = comparison.before, comparison.after
    said = []
    outside = name_outside(before, after)
    if outside:
        named = [shorten_path(name) for name in outside[:MOST_NAMED]]
        more = f" and {len(outside) - MOST_NAMED} more" if len(outside) > MOST_NAMED else ""
        said.append(f"{OUTSIDE} {', '.join(named)}{more}.")
    if not before.has_rules_for_agents and after.has_rules_for_agents:
        said.append("Before, there were no rules for agents, so they were sent to nothing.")
    if comparison.now_reached:
        are, them, words = describe(comparison.now_reached, "was", "were")
        said.append(f"{are} there already, but agents weren't sent to {them} before: {words}.")
    if comparison.no_longer_reached:
        are, them, words = describe(comparison.no_longer_reached, "is", "are")
        said.append(f"{are} still there, but agents are no longer sent to {them}: {words}.")
    return said


def say_how_much(before: Side, after: Side, is_little: bool) -> str:
    sizes = f"{after.sent:,} words, and it was {before.sent:,}."
    if not before.has_rules_for_agents and not after.has_rules_for_agents:
        said = "before and after, there are no rules for agents, so they are sent to nothing."
    elif after.sent > before.sent:
        return f"{'Little changed, and agents' if is_little else 'Agents'} are sent to read more than before: {sizes}"
    else:
        said = f"agents are sent to read {sizes}"
        if is_little:
            said += " No more notes follow the rules than before."
    return f"Little changed: {said}" if is_little else f"{said[0].upper()}{said[1:]}"


def describe(notes: list[Note], one: str, more: str) -> tuple[str, str, str]:
    """
    How many there are with their verb, the word for them, and their words.
    """
    is_one = len(notes) == 1
    words = count(notes)
    return (
        f"{count_as(len(notes), 'note')} {one if is_one else more}",
        "it" if is_one else "them",
        f"{words:,} word{'s' * (words != 1)}",
    )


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
