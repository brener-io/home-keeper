"""
Dates that a command says, right also when the day or the year changes while a test runs.
"""

from __future__ import annotations

import time

DAY = 24 * 3600


def dates_since(start: float, days: float = 0) -> set[str]:
    """
    The date so many days later, counted from the start of the test and from now. The command ran somewhere in between.
    """
    return {time.strftime("%Y-%m-%d", time.localtime(moment + days * DAY)) for moment in (start, time.time())}


def read_date(said: str, words: str) -> str:
    """
    The date that comes right after these words, or whatever is there.
    """
    return said.partition(words)[2][: len("2026-12-31")]
