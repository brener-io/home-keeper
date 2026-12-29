"""
The blocks of code in a note, which are examples and no text of its own.
"""

from __future__ import annotations

import re

BEFORE_A_BLOCK = r"(?:\s|>|[-*+]\s|\d+[.)]\s)*"  # it can be in a list or a quote
START_OF_CODE = re.compile(rf"{BEFORE_A_BLOCK}(`{{3,}}(?=[^`]*$)|~{{3,}})")


def without_blocks_of_code(text: str) -> str:
    """
    A block ends at a line with only its own sign, at least as long as the one it began with, or else with the text.
    """
    kept = []
    sign = ""
    for line in text.splitlines():
        start = START_OF_CODE.match(line)
        if sign:
            end = line.strip().lstrip("> \t")
            if end.startswith(sign) and not end.strip(sign[0]):
                sign = ""
        elif start:
            sign = start[1]
        else:
            kept.append(line)
    return "\n".join(kept)
