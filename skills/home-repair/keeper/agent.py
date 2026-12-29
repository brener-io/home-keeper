"""
Which agent runs this, its session, its folders and skills.
"""

from __future__ import annotations

import json
import os
import posixpath
import re
import subprocess
from collections.abc import Mapping
from functools import cache
from pathlib import Path
from typing import Any, NamedTuple

from keeper.records import pick

AGENTS = ("claude", "codex")
# What those two put in the environment: of every command that they run, and of such a command but not of a hook.
RUN_BY_AN_AGENT = ("CLAUDECODE", "CODEX_THREAD_ID")
RUN_AS_A_COMMAND = ("CLAUDE_CODE_EXECPATH", "CODEX_THREAD_ID")


class Program(NamedTuple):
    pid: str
    start: str  # when it started, because the system gives a number out again
    name: str


NO_LIST_OF_PROGRAMS = (OSError, subprocess.CalledProcessError)  # what list_programs raises when it can't look


def list_programs() -> dict[str, tuple[str, Program]]:
    """
    All that runs now, by number, with the number of what started it.
    """
    if os.name == "nt":
        return list_programs_on_windows()
    # The same words for a start time, whatever the language and the time zone of who asks.
    fixed = {**os.environ, "LC_ALL": "C", "TZ": "UTC"}
    listed = subprocess.run(["ps", "-axo", "pid=,ppid=,lstart=,comm="], capture_output=True, check=True, env=fixed)
    line = r"^ *(\d+) +(\d+) +(\S+ +\S+ +\S+ +\S+ +\S+) +(.*)$"
    lines = re.findall(line, listed.stdout.decode(errors="replace"), re.MULTILINE)
    return {
        pid: (parent, Program(pid, " ".join(when.split()), posixpath.basename(name)))
        for pid, parent, when, name in lines
    }


def list_programs_on_windows() -> dict[str, tuple[str, Program]]:
    """
    The same from Windows itself, which has no command for it that is quick and there on every computer.
    """
    import ctypes  # noqa: PLC0415 - only needed here, and slow to load
    from ctypes import wintypes  # noqa: PLC0415

    class Entry(ctypes.Structure):
        _fields_ = (
            ("size", wintypes.DWORD),
            ("usage", wintypes.DWORD),
            ("pid", wintypes.DWORD),
            ("heap", ctypes.c_size_t),
            ("module", wintypes.DWORD),
            ("threads", wintypes.DWORD),
            ("parent", wintypes.DWORD),
            ("priority", wintypes.LONG),
            ("flags", wintypes.DWORD),
            ("name", wintypes.WCHAR * 260),
        )

    system: Any = getattr(ctypes, "WinDLL")("kernel32", use_last_error=True)  # noqa: B009 - unknown on other systems
    system.CreateToolhelp32Snapshot.restype = system.OpenProcess.restype = wintypes.HANDLE
    system.CloseHandle.argtypes = (wintypes.HANDLE,)
    system.Process32FirstW.argtypes = system.Process32NextW.argtypes = (wintypes.HANDLE, ctypes.POINTER(Entry))
    system.GetProcessTimes.argtypes = (wintypes.HANDLE, *[ctypes.POINTER(wintypes.FILETIME)] * 4)

    def find_start(pid: int) -> int:
        """
        0 for a program of the system, which nobody else may look into.
        """
        program = system.OpenProcess(0x1000, False, pid)  # PROCESS_QUERY_LIMITED_INFORMATION
        if not program:
            return 0
        times = [wintypes.FILETIME() for _ in range(4)]
        found = system.GetProcessTimes(program, *map(ctypes.byref, times))
        system.CloseHandle(program)
        return times[0].dwHighDateTime << 32 | times[0].dwLowDateTime if found else 0

    entry = Entry(size=ctypes.sizeof(Entry))
    everything = system.CreateToolhelp32Snapshot(2, 0)  # TH32CS_SNAPPROCESS
    if not system.Process32FirstW(everything, ctypes.byref(entry)):
        raise OSError("Windows doesn't say which programs run")
    found = {}
    while True:
        found[entry.pid] = (entry.parent, find_start(entry.pid), entry.name.lower())
        if not system.Process32NextW(everything, ctypes.byref(entry)):
            break
    system.CloseHandle(everything)

    programs = {}
    for pid, (parent, start, name) in found.items():
        # The number of a program that ended can belong to a newer one, which didn't start this one.
        is_parent = parent in found and found[parent][1] <= start
        program = Program(str(pid), str(start), name[: -len(".exe")] if name.endswith(".exe") else name)
        programs[str(pid)] = (str(parent) if is_parent else "", program)
    return programs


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
    except (OSError, subprocess.CalledProcessError):
        return None


def count_agents() -> int:
    """
    How many agents are among the programs that started this one. They count as one where they can't be seen.
    """
    try:
        return len(find_agents())
    except FileNotFoundError:  # a small Linux without ps
        return 0
    except (OSError, subprocess.CalledProcessError):  # Codex's sandbox refuses it, and a person's terminal doesn't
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


def name_program(program: Program) -> str:
    return f"{program.pid} {program.start}"


# Where each tool puts the session's number for the commands that its agent runs. Codex comes first, because one that
# Claude Code started has both.
SESSION_OF_A_COMMAND = {"codex": "CODEX_THREAD_ID", "claude": "CLAUDE_CODE_SESSION_ID"}
TOOLS = {"codex": "Codex", "claude": "Claude Code"}

SKILL = "home-handoff/SKILL.md"
IN_A_PLUGIN = f"plugins/cache/*/home-keeper/*/skills/{SKILL}"  # below the folder of Claude Code or Codex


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


def find_skill(root: Path, environment: Mapping[str, str], skill: str = SKILL) -> str:
    """
    Where a skill is, for an agent that works in this folder: the one that makes a handoff, unless another is named.
    """
    claude, codex = find_settings_folders(environment)
    for folder in (".agents/skills", ".claude/skills"):
        if (root / folder / skill).is_file():
            return f"{folder}/{skill}"
    for folder in (claude / "skills", Path.home() / ".agents/skills", codex / "skills"):
        if (folder / skill).is_file():
            return str(folder / skill)
    # An older version of a plugin can still be there.
    kept = [file for place in (claude, codex) for file in place.glob(IN_A_PLUGIN.replace(SKILL, skill))]
    return str(max(kept, key=lambda file: file.stat().st_mtime)) if kept else ""


def name_command(root: Path, in_codex: bool, environment: Mapping[str, str], skill: str = "home-handoff") -> str:
    """
    What the person types to start one of home-keeper's skills. Claude Code puts the plugin's name before it.
    """
    if in_codex:
        return f"${skill}"
    claude, _ = find_settings_folders(environment)
    is_copied = any((folder / skill / "SKILL.md").is_file() for folder in (root / ".claude/skills", claude / "skills"))
    return f"/{skill}" if is_copied or not any(claude.glob(IN_A_PLUGIN)) else f"/home-keeper:{skill}"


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
