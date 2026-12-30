"""
Draws a screen that looks like a control panel, with lines that are all equally long.
"""

from __future__ import annotations

from collections.abc import Sequence
from typing import NamedTuple

from keeper.letters import clean, measure, pad, shorten_name, wrap

NAME = "HOMEKEEPER"
WIDE = 72  # letters, for two halves beside each other
LEAST = 40  # of a window, however narrow it is
LEFT = 32  # in the first half
RIGHT = 33
BAR = 24
BESIDE_A_BAR = 15  # letters for what it says
LEAST_FOR_TEXT = 24  # or else it goes below what it starts with
BETWEEN = "    "  # two choices


class Line(NamedTuple):
    """
    It becomes more lines when it doesn't fit.
    """

    start: str = ""  # never cut
    text: str = ""
    end: str = ""  # at the right side, or on a line of its own
    under: str = ""  # stands below start on every further line
    is_name: bool = False  # loses its middle when it is too long, and is never broken in two


class Bar(NamedTuple):
    start: str
    part: float  # how much of it is full, from 0 to 1
    text: str


class Row(NamedTuple):
    """
    What stands beside each other. Without a left side, it belongs to the row above.
    """

    left: Line | None
    right: Line | None
    about: str = ""  # what the right side is about, for when it can't stand beside it


class Halves(NamedTuple):
    left_title: str
    right_title: str
    rows: list[Row]


class Section(NamedTuple):
    title: str  # can be empty
    lines: Sequence[Line | Bar]


def draw_panel(page: str, parts: Sequence[Halves | Section], choices: list[str], columns: int) -> str:
    """
    In a window of so many columns. Any text can go in: what a window can't show is taken out here.
    """
    is_wide = columns >= WIDE
    room = max(LEAST, min(columns, WIDE)) - 4  # for the border and a space at both sides
    if not is_wide:
        parts = [section for part in parts for section in put_below_each_other(part)]
    lines = [draw_border("╔", "═", "╗", room), frame(f"{NAME}{page.rjust(room - len(NAME))}", room)]
    above = " "  # the letter that a border needs where the line between two halves ends
    for number, part in enumerate([*parts, Section("", [Line(line) for line in pack(choices, room)])]):
        is_double = number in (0, len(parts))
        ends = ("╠", "═", "╣") if is_double else ("╟", "─", "╢")
        if isinstance(part, Halves):
            lines.append(draw_border(*ends, room, "╤" if is_double else "┬"))
            lines += draw_halves(part)
        else:
            lines.append(draw_border(*ends, room, "" if above == " " else "╧" if is_double else "┴"))
            lines += [frame(line, room) for line in draw_section(part, room)]
        above = "│" if isinstance(part, Halves) else " "
    return "\n".join([*lines, draw_border("╚", "═", "╝", room)])


def draw_border(start: str, line: str, end: str, room: int, cross: str = "") -> str:
    drawn = line * (room + 2)
    return f"{start}{f'{drawn[: LEFT + 2]}{cross}{drawn[LEFT + 3 :]}' if cross else drawn}{end}"


def frame(line: str, room: int) -> str:
    return f"║ {pad(line, room)} ║"


def draw_halves(part: Halves) -> list[str]:
    room = LEFT + RIGHT + 3
    lines = [
        frame(f"{pad(part.left_title, LEFT)} │ {part.right_title}", room),
        draw_border("╟", "─", "╢", room, "┼"),
    ]
    under = ""
    for row in part.rows:
        left = fit(row.left, LEFT) if row.left else []
        under = row.left.under if row.left else under
        right = fit(row.right, RIGHT) if row.right else []
        for number in range(max(len(left), len(right))):
            one = left[number] if number < len(left) else under
            other = right[number] if number < len(right) else row.right.under if row.right else ""
            lines.append(frame(f"{pad(one, LEFT)} │ {other}", room))
    return lines


def put_below_each_other(part: Halves | Section) -> list[Section]:
    if isinstance(part, Section):
        return [part]
    left = [row.left for row in part.rows if row.left]
    right = [
        row.right._replace(text=f"{row.about}: {row.right.text}") if row.about else row.right
        for row in part.rows
        if row.right
    ]
    return [Section(part.left_title, left), Section(part.right_title, right)]


def draw_section(part: Section, room: int) -> list[str]:
    title = [part.title, ""] if part.title else []
    return [*title, *(line for one in part.lines for line in fit(one, room))]


def fit(one: Line | Bar, room: int) -> list[str]:
    start, text = clean(one.start), clean(one.text)
    if isinstance(one, Bar):
        size = min(BAR, room - measure(start) - BESIDE_A_BAR - 2)
        full = max(round(one.part * size), one.part > 0)
        return [f"{start}{'█' * full}{'░' * (size - full)}  {text}"]
    if one.is_name:
        beside = room - measure(start) - len(one.end) - 2
        if measure(text) <= beside:
            return [f"{start}{pad(text, beside)}  {one.end}" if one.end else f"{start}{text}"]
        name = f"{start}{shorten_name(text, room - measure(start))}"
        return [name, f"{one.under}{one.end.rjust(room - len(one.under))}"] if one.end else [name]
    if text and room - measure(start) < LEAST_FOR_TEXT:
        return [start.rstrip(), *(f"{one.under}  {line}" for line in wrap(text, room - measure(one.under) - 2))]
    first, *more = wrap(text, room - measure(start))
    return [f"{start}{first}".rstrip(), *(f"{pad(one.under, measure(start))}{line}" for line in more)]


def pack(choices: list[str], room: int) -> list[str]:
    """
    With their numbers, as many on a line as fit.
    """
    lines = [""]
    for number, choice in enumerate(choices, 1):
        shown = f"[{number}] {choice}"
        beside = f"{lines[-1]}{BETWEEN}{shown}" if lines[-1] else shown
        if measure(beside) <= room:
            lines[-1] = beside
        else:
            lines.append(shown)
    return lines
