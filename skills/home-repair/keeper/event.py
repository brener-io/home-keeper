"""
What a hook is told, for which project, and what it may answer.
"""

from __future__ import annotations

import json
import os
import re
import sys
from collections.abc import Callable
from pathlib import Path
from typing import Any, NamedTuple

from keeper.errors import SetupError
from keeper.git import find_root
from keeper.settings import CONFIG, is_sweep_on, load_config_or_defaults

MOST_BYTES = 10_000  # that both tools give to an agent whole
MOST_WAITING = 10  # to name in one line
# Both tools give the line as it was typed. In VS Code, Claude Code puts what is open or selected there before it.
ASKS_FOR_A_HANDOFF = re.compile(
    r"\s*(?:<(ide_\w+)[^>]*>.*?</\1>\s*)*[/$](?:home-keeper:)?home-handoff(?![\w/-])", re.DOTALL
)


def is_powershell(event: dict[str, Any]) -> bool:
    """
    Claude Code has a tool of its own for it. Codex calls every shell Bash, and uses PowerShell on Windows.
    """
    return event.get("tool_name") == "PowerShell" or (name_tool(event) == "codex" and sys.platform == "win32")


def find_project(event: dict[str, Any], find: Callable[[str], Path] = find_root) -> Path | None:
    """
    The project the agent works in, also when the command runs somewhere else.
    """
    for folder in (event.get("cwd"), os.environ.get("CLAUDE_PROJECT_DIR")):
        try:
            root = find(folder) if folder else None
        except SetupError:
            continue  # not in a git repo
        if root and (root / CONFIG).is_file():
            return root
    return None


class Verdict(NamedTuple):
    """
    On a command that an agent is about to run.
    """

    held: str = ""  # why it isn't run
    said: str = ""  # when it is


def find_swept_project(event: dict[str, Any]) -> tuple[Path, dict[str, Any]] | None:
    root = find_project(event)
    config = load_config_or_defaults(root)
    return (root, config) if root and is_sweep_on(config) else None


def name_tool(event: dict[str, Any]) -> str:
    return "codex" if "turn_id" in event else "claude"


def is_asking_for_handoff(event: dict[str, Any]) -> bool:
    """
    The person's message starts the skill itself. One that only names it is about something else.
    """
    return bool(ASKS_FOR_A_HANDOFF.match(str(event.get("prompt"))))


class Told(NamedTuple):
    """
    What a hook says at the start of a session.
    """

    agent: str = ""
    person: str = ""


NOTHING = Told()


class Project(NamedTuple):
    """
    The project that a hook is about.
    """

    root: Path
    config: dict[str, Any]


def find_switched_on(
    event: dict[str, Any],
    is_switched_on: Callable[[dict[str, Any]], bool],
    find: Callable[[str], Path] = find_root,
) -> Project | None:
    """
    Nothing for a helper that the agent started, because the person talks with the agent itself.
    """
    root = None if event.get("agent_id") else find_project(event, find)
    config = load_config_or_defaults(root)
    return Project(root, config) if root and is_switched_on(config) else None


def print_at_start(agent: str, person: str = "") -> None:
    output: dict[str, Any] = {}
    if agent:
        output["hookSpecificOutput"] = {"hookEventName": "SessionStart", "additionalContext": agent}
    if person:
        output["systemMessage"] = person
    print(json.dumps(output), flush=True)
