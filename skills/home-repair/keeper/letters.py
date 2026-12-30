"""
How much room a text takes in a window, and how to make it fit.
"""

from __future__ import annotations

import unicodedata

CUT = "..."
SKIN = range(0x1F3FB, 0x1F400)  # colours the picture before it, and takes no room of its own


def clean(text: str) -> str:
    """
    Only letters of which the room is known. A name can hold a new line, or a code that moves the cursor.
    """
    return "".join(map(clean_letter, unicodedata.normalize("NFC", text)))


def clean_letter(letter: str) -> str:
    kind = unicodedata.category(letter)
    if kind == "Zs":
        return " "
    # What joins, turns or colours other letters. Windows differ in how much room is left after it.
    if kind == "Cf" or ord(letter) in SKIN or unicodedata.name(letter, "").startswith("VARIATION SELECTOR"):
        return ""
    return letter if letter.isprintable() else "?"


def measure(text: str) -> int:
    """
    In places of one ordinary letter. A Chinese one or a picture takes two, and an accent of its own none.
    """
    return sum(map(measure_letter, text))


def measure_letter(letter: str) -> int:
    if unicodedata.category(letter) in ("Mn", "Me"):
        return 0
    return 2 if unicodedata.east_asian_width(letter) in "WF" else 1


def pad(text: str, room: int) -> str:
    return text + " " * (room - measure(text))


def take(text: str, room: int) -> str:
    """
    As much of its start as fits.
    """
    used = 0
    for place, letter in enumerate(text):
        used += measure_letter(letter)
        if used > room:
            return text[:place]
    return text


def shorten_name(name: str, room: int) -> str:
    """
    Without its middle, because a name is known by its start and its end.
    """
    if measure(name) <= room:
        return name
    end = (room - len(CUT)) // 2
    start = take(name, room - len(CUT) - end)
    rest = name[len(start) :]
    while measure(rest) > end:
        rest = rest[1:]
    return f"{start}{CUT}{rest}"


def wrap(text: str, room: int) -> list[str]:
    """
    In lines that fit, at a space where that is possible.
    """
    lines = [""]
    for word in text.split():
        if lines[-1] and measure(f"{lines[-1]} {word}") <= room:
            lines[-1] += f" {word}"
            continue
        if lines[-1]:
            lines.append("")
        while measure(word) > room:
            lines[-1] = take(word, room) or word[0]
            word = word[len(lines[-1]) :]
            lines.append("")
        lines[-1] = word
    return lines
