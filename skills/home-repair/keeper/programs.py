"""
Which programs run on this computer.
"""

from __future__ import annotations

import os
import posixpath
import re
import subprocess
from typing import Any, NamedTuple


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


def name_program(program: Program) -> str:
    return f"{program.pid} {program.start}"
