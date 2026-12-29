"""
Shows a person what a try-out made of their notes, in numbers.
"""

from __future__ import annotations

from collections import Counter
from collections.abc import Mapping
from pathlib import Path

from keeper.compare import KINDS, Change, Comparison, Side, compare
from keeper.errors import SetupError
from keeper.git import find_commit
from keeper.reading_map import count
from keeper.try_out_place import TryOut, find_try_out, refuse_when_sent_elsewhere
from keeper.try_out_view import COMMAND, print_some, tell_there_is_none
from keeper.wording import count_as

MOST_ROWS = 5  # so that all of it fits on one screen, a long line included


def compare_try_out(root: Path, shows_all: bool, env: Mapping[str, str]) -> int:
    refuse_when_sent_elsewhere(env)
    one = find_try_out(root)
    if not one:
        tell_there_is_none()
        return 0
    insist_both_are_there(root, one)
    found = compare(root, one.starting_ref, one.branch_ref)
    for line in say_first(found):
        print(line)
    tell_figures(found.before, found.after)
    tell_changes(found.changes, shows_all)
    if shows_all:
        tell_which(found)
    else:
        print(f"\nTo see every note, and what is wrong with one: {COMMAND} compare --all")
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


def say_first(found: Comparison) -> list[str]:
    """
    What a person would want to know before any number, the bad news first.
    """
    before, after = found.before, found.after
    is_bad = after.sent > before.sent or is_little(before, after)
    sizes = f"{after.sent:,} words, and it was {before.sent:,}."
    if not before.reached and not after.reached:
        start = "Little changed: before" if is_little(before, after) else "Before"
        said = [f"{start} and after, there are no rules for agents, so they are sent to nothing."]
    elif after.sent > before.sent:
        start = "Little changed, and agents" if is_little(before, after) else "Agents"
        said = [f"{start} are sent to read more than before: {sizes}"]
    elif is_little(before, after):
        said = [f"Little changed: agents are sent to read {sizes} No more notes follow the rules than before."]
    else:
        said = [f"Agents are sent to read {sizes}"]
    if not before.reached and after.reached:
        said.append("Before, there were no rules for agents, so they were sent to nothing.")
    if after.wrong > before.wrong:
        worse = f"More notes break a rule than before: {after.wrong}, and it was {before.wrong}."
        said.insert(1 if is_bad else 0, worse)
    if found.found:
        was, them = ("note was", "it") if len(found.found) == 1 else ("notes were", "them")
        words = count(found.found)
        said.append(
            f"{len(found.found)} {was} there already, but agents weren't sent to {them} before: {words:,} words."
        )
    if found.lost:
        are, them = ("note is", "it") if len(found.lost) == 1 else ("notes are", "them")
        words = count(found.lost)
        said.append(f"{len(found.lost)} {are} still there, but agents are no longer sent to {them}: {words:,} words.")
    return said


def is_little(before: Side, after: Side) -> bool:
    """
    The owner's line: less than 10% less to read, and no more notes that follow the rules. Far more to read isn't
    little either.
    """
    is_close = after.sent == before.sent or abs(after.sent - before.sent) * 10 < before.sent
    return is_close and after.right <= before.right


def tell_figures(before: Side, after: Side) -> None:
    print("\n| | Before | After |\n| --- | --- | --- |")
    print(f"| Words that load by themselves | {before.loaded:,} | {after.loaded:,} |")
    print(f"| Words that agents are sent to read | {before.sent:,} | {after.sent:,} |")
    print(f"| Words in all notes | {before.written:,} | {after.written:,} |")
    print(f"| Notes that follow the rules | {before.right} of {before.notes} | {after.right} of {after.notes} |")


def tell_changes(changes: list[Change], shows_all: bool) -> None:
    if not changes:
        print("\nNo note changed.")
        return
    number = Counter(change.kind for change in changes)
    kinds = ", ".join(f"{number[kind]} {kind}" for kind in KINDS if number[kind])
    is_cut = len(changes) > MOST_ROWS and not shows_all
    print(f"\n{count_as(len(changes), 'note')} changed: {kinds}.{' The biggest changes:' if is_cut else ''}\n")
    print("| Note | What happened | Before | After |\n| --- | --- | --- | --- |")
    for change in changes[:MOST_ROWS] if is_cut else changes:
        what = f"moved from {change.old_path}" if shows_all and change.kind == "moved" else change.kind
        before, after = ("" if words is None else f"{words:,}" for words in (change.before, change.after))
        print(f"| {change.path} | {what} | {before} | {after} |")


def tell_which(found: Comparison) -> None:
    """
    The notes behind the numbers.
    """
    for title, names in (
        ("There already, but agents weren't sent to it before:", sorted(note.path for note in found.found)),
        ("Still there, but agents are no longer sent to it:", sorted(note.path for note in found.lost)),
        ("Breaks a rule now:", [message for _, (_, message) in sorted(found.after.problems.items())]),
    ):
        if names:
            print(f"\n{title}")
            print_some(names, "")
