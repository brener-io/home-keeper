"""
Dates that a command says, right also when the day or the year changes while a test runs.
"""

from __future__ import annotations

import time

DAY = 24 * 3600


def dates_since(start: float, days: float = 0, end: float | None = None) -> set[str]:
    """
    The date so many days later, counted from the start of the test and from its end, which is now if it isn't
    given. The command ran somewhere in between.
    """
    moments = (start, time.time() if end is None else end)
    return {time.strftime("%Y-%m-%d", time.localtime(moment + days * DAY)) for moment in moments}
