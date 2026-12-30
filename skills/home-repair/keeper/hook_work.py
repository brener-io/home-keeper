"""
Finds the scripts that a hook runs, and has each one read in its own language.
"""

from __future__ import annotations

import re
from collections.abc import Mapping
from pathlib import Path
from typing import NamedTuple

from keeper.python_script import read_python_script
from keeper.script_work import HANDOFF, PYTHON, SUMMARY, Part, Seen
from keeper.shell import SHELLS
from keeper.shell_script import read_shell_script

ABOUT_A_HANDOFF = re.compile(f"{HANDOFF.pattern}|{SUMMARY}", re.IGNORECASE)
FIRST_LINE = re.compile(r"#!\s*(?:\S*/env\s+(?:-S\s+)?)?(?:\S*/)?([\w.-]+)")
LANGUAGES = {".sh": "sh", ".bash": "sh", ".zsh": "sh", ".py": "python"}
MOST_OF_A_SCRIPT = 1_000_000  # bytes to read
MOST_SCRIPTS = 20
ON_WINDOWS = re.compile(r"\b[A-Za-z]:\\|\$env:")  # a path there, in which a "\" is no sign for the next letter


class Script(NamedTuple):
    file: Path
    language: str  # "sh", "python", or empty for one that isn't known here


class Work(NamedTuple):
    """
    What a hook does, as far as that can be seen without running it. No line of a script is in it.
    """

    is_about: bool | None = None  # about a handoff. None when nothing of it can be seen
    does: frozenset[str] = frozenset()  # of SAVES, GIVES and REMINDS in script_work
    besides: frozenset[str] = frozenset()  # what else it does
    is_all_read: bool = False
    scripts: tuple[Script, ...] = ()  # each file that was read, the one that the hook itself names first


def read_work(command: str, root: Path, variables: Mapping[str, str]) -> Work:
    if not command:
        return Work()
    command = command.replace("\\", "/") if ON_WINDOWS.search(command) else command
    seen = Seen(str(root), variables.values())
    seen.parts.append(Part("sh", text=command))
    scripts: list[Script] = []
    is_about, is_unseen = False, False
    done: set[Part] = set()
    while seen.parts:
        part = seen.parts.pop(0)
        if part in done:
            continue
        done.add(part)
        text = read_script(Path(part.place)) if part.place else part.text
        if not text or len(done) > MOST_SCRIPTS:
            seen.is_all_read = False
            is_unseen = is_unseen or text is None
            continue
        language = part.language or find_language(part.place, text)
        if part.place:
            scripts.append(Script(Path(part.place), language))
            is_about = is_about or bool(ABOUT_A_HANDOFF.search(text))
        if language == "sh":
            read_shell_script(text, part.place, seen, variables)
        elif language == "python":
            read_python_script(text, seen)
        else:
            seen.is_all_read = False
    return Work(
        None if is_unseen and not is_about else is_about,
        frozenset(seen.does),
        frozenset(seen.besides),
        seen.is_all_read,
        tuple(scripts),
    )


def find_language(place: str, text: str) -> str:
    """
    By the first line of the script, as the computer does it, or else by the end of its name.
    """
    first = FIRST_LINE.match(text)
    if not first:
        return LANGUAGES.get(Path(place).suffix.lower(), "")
    return "sh" if first[1] in SHELLS else "python" if PYTHON.fullmatch(first[1]) else ""


def read_script(file: Path) -> str | None:
    """
    Nothing when it isn't there, or when it isn't a text.
    """
    try:
        with file.open("rb") as script:
            content = script.read(MOST_OF_A_SCRIPT)
    except (OSError, ValueError):
        return None
    return None if b"\0" in content else content.decode(errors="replace")
