"""
Which agent runs this, its session, its folders and skills.
"""

from __future__ import annotations

import json
import os
import re
from collections.abc import Mapping
from functools import cache
from pathlib import Path
from typing import Any

from keeper.programs import NO_LIST_OF_PROGRAMS, Program, list_programs
from keeper.records import pick

AGENTS = ("claude", "codex")
# What those two put in the environment: of every command that they run, and of such a command but not of a hook.
RUN_BY_AN_AGENT = ("CLAUDECODE", "CODEX_THREAD_ID")
RUN_AS_A_COMMAND = ("CLAUDE_CODE_EXECPATH", "CODEX_THREAD_ID")
# Where each tool puts the session's number for the commands that its agent runs. Codex comes first, because one that
# Claude Code started has both.
SESSION_OF_A_COMMAND = {"codex": "CODEX_THREAD_ID", "claude": "CLAUDE_CODE_SESSION_ID"}
TOOLS = {"codex": "Codex", "claude": "Claude Code"}
SKILLS_IN_A_PROJECT = (".agents/skills", ".claude/skills")
IN_A_PLUGIN = "plugins/cache/*/home-keeper/*/skills"  # below the folder of Claude Code or Codex


@cache
def find_agents() -> list[Program]:
    """
    The agents among the programs that started this one, nearest first. One that is made of two programs is there once.
    """
    programs = list_programs()
    found = []
    at, name = str(os.getpid()), ""
    while at in programs:
        child = name
        at, program = programs.pop(at)
        name = program.name
        if name in AGENTS and name != child:
            found.append(program)
    return found


def find_nearest_agent() -> Program | None:
    """
    The one that this runs for, or nothing when nobody can tell. Codex's sandbox refuses the look.
    """
    try:
        return next(iter(find_agents()), None)
    except NO_LIST_OF_PROGRAMS:
        return None


def count_agents() -> int:
    """
    How many agents are among the programs that started this one. They count as one where they can't be seen.
    """
    try:
        return len(find_agents())
    except FileNotFoundError:  # a small Linux without ps
        return 0
    except NO_LIST_OF_PROGRAMS:  # Codex's sandbox refuses it, and a person's terminal doesn't
        return 1


def is_run_by_an_agent(environment: Mapping[str, str]) -> bool:
    return any(mark in environment for mark in RUN_BY_AN_AGENT) or count_agents() > 0


def is_typed_by_an_agent(environment: Mapping[str, str]) -> bool:
    """
    An agent typed the message to another one, started that one from a command, or fed the hook itself.
    """
    return any(mark in environment for mark in RUN_AS_A_COMMAND) or count_agents() > 1


def find_session_file(folder: Path, event: dict[str, Any], suffix: str) -> Path:
    return folder / "sessions" / f"{name_session(event)}.{suffix}"


def name_session(event: dict[str, Any]) -> str:
    """
    The session's number, fit for the name of a file.
    """
    return re.sub(r"[^A-Za-z0-9-]", "-", str(event.get("session_id")))


def find_own_session(environment: Mapping[str, str]) -> str:
    """
    Of the agent that runs this command, or empty.
    """
    return find_own_tool(environment)[1]


def find_own_tool(environment: Mapping[str, str]) -> tuple[str, str]:
    """
    The agent that runs this command, and its session. Both are empty when nobody can tell.
    """
    nearest = find_nearest_agent()
    tools = [nearest.name] if nearest else SESSION_OF_A_COMMAND
    numbers = {tool: environment.get(SESSION_OF_A_COMMAND[tool]) for tool in tools}
    return next(((tool, name_session({"session_id": number})) for tool, number in numbers.items() if number), ("", ""))


def find_skill(root: Path, environment: Mapping[str, str], skill: str) -> str:
    """
    Where a skill is, for an agent that works in this folder.
    """
    claude, codex = find_settings_folders(environment)
    for folder in SKILLS_IN_A_PROJECT:
        if (root / folder / skill).is_file():
            return f"{folder}/{skill}"
    for folder in find_own_skill_folders(environment):
        if (folder / skill).is_file():
            return str(folder / skill)
    # An older version of a plugin can still be there.
    kept = [file for place in (claude, codex) for file in place.glob(f"{IN_A_PLUGIN}/{skill}")]
    return str(max(kept, key=lambda file: file.stat().st_mtime)) if kept else ""


def is_codex_at_work(environment: Mapping[str, str]) -> bool:
    nearest = find_nearest_agent()
    return nearest.name == "codex" if nearest else SESSION_OF_A_COMMAND["codex"] in environment


def name_command(root: Path, in_codex: bool, environment: Mapping[str, str], skill: str) -> str:
    """
    What the person types to start one of home-keeper's skills. Claude Code puts the plugin's name before it.
    """
    if in_codex:
        return f"${skill}"
    claude, _ = find_settings_folders(environment)
    is_copied = any((folder / skill / "SKILL.md").is_file() for folder in (root / ".claude/skills", claude / "skills"))
    is_in_a_plugin = any(claude.glob(f"{IN_A_PLUGIN}/{skill}/SKILL.md"))
    return f"/{skill}" if is_copied or not is_in_a_plugin else f"/home-keeper:{skill}"


def find_own_skill_folders(environment: Mapping[str, str]) -> list[Path]:
    """
    Where the person's own skills are, for every project. No plugin brought those.
    """
    claude, codex = find_settings_folders(environment)
    return [claude / "skills", Path.home() / ".agents/skills", codex / "skills"]


def find_settings_folders(environment: Mapping[str, str]) -> tuple[Path, Path]:
    """
    Where Claude Code and Codex keep what belongs to the person.
    """
    claude, codex = environment.get("CLAUDE_CONFIG_DIR"), environment.get("CODEX_HOME")
    return Path(claude or Path.home() / ".claude"), Path(codex or Path.home() / ".codex")


def read_claude_settings(root: Path, environment: Mapping[str, str]) -> list[dict[str, Any]]:
    """
    What was set in Claude Code's own files. The first one that has a setting decides.
    """
    files = name_claude_settings(root, environment)
    return [pick(json.loads(file.read_text(encoding="utf-8")), dict) for file in files if file.is_file()]


def name_claude_settings(root: Path, environment: Mapping[str, str]) -> tuple[Path, ...]:
    project = Path(environment.get("CLAUDE_PROJECT_DIR") or root) / ".claude"
    person, _ = find_settings_folders(environment)
    return project / "settings.local.json", project / "settings.json", person / "settings.json"
