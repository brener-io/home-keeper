"""
Short texts and counts, for every message.
"""

from __future__ import annotations

import re
import unicodedata
from collections.abc import Iterable
from functools import cache


@cache
def tidy(text: str) -> str:
    """
    One way to write each accent and apostrophe, because two that look the same can differ.
    """
    return unicodedata.normalize("NFC", text).replace("\u2019", "'").replace("\u2018", "'")


QUOTES = " \t\r\n\"'`“”‘’"
AROUND_A_YES = f"{QUOTES}.!"
MOST_SHOWN = 20  # of each list, so that a long one never hides another
MOST_LETTERS = 200  # of an error, or of what a model says about one finding


def count_as(number: float, what: str) -> str:
    shown = f"{number:g}" if isinstance(number, float) else number
    return f"{shown} {fit_to(number, what)}"


def say_words(number: int) -> str:
    return f"{number:,} {fit_to(number, 'word')}"


def fit_to(number: float, what: str) -> str:
    """
    One copy and two copies, one day and two days.
    """
    if number == 1:
        return what
    return f"{what[:-1]}ies" if re.search("[^aeiou]y$", what) else f"{what}s"


def join_words(words: Iterable[str]) -> str:
    *others, last = [*words] or [""]
    return f"{', '.join(others)} and {last}" if others else last


def count_note(text: str) -> int:
    """
    As the limit of a note counts it.
    """
    return len(text.split())


def count_words(text: str) -> int:
    """
    Settings and data can be long without a single space.
    """
    return max(count_note(text), len(text) // 8)


def name_files(paths: Iterable[str]) -> str:
    return ", ".join(paths)


def start_sentence(text: str) -> str:
    return f"{text[:1].upper()}{text[1:]}"


def put_in_one_line(text: str) -> str:
    """
    Without its own full stop, because most of what it goes in has one.
    """
    return " ".join(text.split()).rstrip(".")


def shorten_line(text: str) -> str:
    line = put_in_one_line(text)
    return line if len(line) <= MOST_LETTERS else f"{line[:MOST_LETTERS]}..."


def print_some(names: list[str], how: str) -> None:
    """
    All of them, or the first ones and the command that shows the rest.
    """
    most = MOST_SHOWN if how else len(names)
    for name in names[:most]:
        print(f"  - {name}")
    if len(names) > most:
        print(f"  - and {len(names) - most} more. To see all of them: {how}")


def show(title: str, messages: list[str]) -> None:
    if messages:
        print(f"home-keeper: {title}")
        for message in messages:
            print(f"  - {message}")
