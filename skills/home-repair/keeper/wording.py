"""
Short texts and counts, for every message.
"""

from __future__ import annotations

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
MOST_LETTERS = 200  # of an error, or of what a model says about one finding


def count_as(number: float, what: str) -> str:
    shown = f"{number:g}" if isinstance(number, float) else number
    return f"{shown} {what}{'s' * (number != 1)}"


def say_words(number: int) -> str:
    return f"{number:,} word{'s' * (number != 1)}"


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


def put_in_one_line(text: str) -> str:
    """
    Without its own full stop, because most of what it goes in has one.
    """
    return " ".join(text.split()).rstrip(".")


def shorten_line(text: str) -> str:
    line = put_in_one_line(text)
    return line if len(line) <= MOST_LETTERS else f"{line[:MOST_LETTERS]}..."


def show(title: str, messages: list[str]) -> None:
    if messages:
        print(f"home-keeper: {title}")
        for message in messages:
            print(f"  - {message}")
