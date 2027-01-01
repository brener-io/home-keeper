"""
Adds to the project's settings, and leaves all the rest of them as the person laid it out.
"""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any

from keeper.errors import SetupError
from keeper.settings import CONFIG, parse_config

BETWEEN = re.compile(r"[\s,:]*")  # what stands between two names or values
READER = json.JSONDecoder()


def add_to_settings(root: Path, added: dict[str, Any]) -> None:
    """
    As in {"setup": {"turned_down": ["paint"]}}: what an object or a list has already stays in it.
    """
    path = root / CONFIG
    try:
        text = path.read_bytes().decode()
        parse_config(text)  # so that each object and list is one
        path.write_bytes(add_at(text, text.index("{"), added).encode())
    except (OSError, ValueError, SetupError) as problem:
        raise SetupError(f"{CONFIG} can't be changed: {problem}") from None


def add_at(text: str, at: int, added: object) -> str:
    """
    Add to the value that begins here.
    """
    now, end = READER.raw_decode(text, at)
    if isinstance(added, dict):
        for name, value in added.items():
            if name not in find_values(text, at):
                empty = type(value)() if isinstance(value, (dict, list)) else value
                text = put_last(text, at, f"{write(name)}: {write(empty)}")
            text = add_at(text, find_values(text, at)[name], value)
        return text
    if isinstance(added, list):
        for value in added:
            text = text if value in now else put_last(text, at, write(value))
        return text
    return f"{text[:at]}{write(added)}{text[end:]}"


def find_values(text: str, at: int) -> dict[str, int]:
    """
    Where the value of each name begins, in the object that begins here.
    """
    found = {}
    at = pass_over(text, at + 1)
    while text[at] != "}":
        name, at = READER.raw_decode(text, at)
        found[name] = pass_over(text, at)
        _, at = READER.raw_decode(text, found[name])
        at = pass_over(text, at)
    return found


def pass_over(text: str, at: int) -> int:
    between = BETWEEN.match(text, at)
    return between.end() if between else at


def put_last(text: str, at: int, entry: str) -> str:
    """
    In the object or the list that begins here, set apart as its first entry is. An empty object gets a line for each
    one, so that two people who add to it seldom get in each other's way.
    """
    _, end = READER.raw_decode(text, at)
    inside = text[at + 1 : end - 1]
    kept = inside.rstrip()
    if kept:
        before = inside[: len(inside) - len(inside.lstrip())] or " "
        new = f"{kept},{before}{entry}{inside[len(kept) :]}"
    elif text[at] == "{":
        line = text[text.rfind("\n", 0, at) + 1 : at]
        start = ("\r\n" if "\r\n" in text else "\n") + line[: len(line) - len(line.lstrip())]
        new = f"{start}  {entry}{start}"
    else:
        new = entry
    return f"{text[: at + 1]}{new}{text[end - 1 :]}"


def write(value: object) -> str:
    return json.dumps(value, ensure_ascii=False)
