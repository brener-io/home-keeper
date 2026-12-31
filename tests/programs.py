"""
The programs that the tests start. How that works differs on Windows, and only this file knows.

It can't start a second copy of itself, start a file by its first line, or give a shell another name.
"""

from __future__ import annotations

import json
import os
import shlex
import shutil
import subprocess
import sys
import tempfile
import time
from collections.abc import Callable, Mapping
from functools import lru_cache
from pathlib import Path

import pytest

WINDOWS = os.name == "nt"
ROOT_USER = not WINDOWS and os.geteuid() == 0
LIMIT = 120  # seconds. Far more than any command of a test takes, also on a busy computer
LONGEST = 1200  # seconds. The same for a window, which stays open for a whole test


def can_link() -> bool:
    with tempfile.TemporaryDirectory() as folder:
        try:
            (Path(folder) / "link").symlink_to("there")
        except OSError:
            return False
    return True


def ignores_capitals() -> bool:
    with tempfile.TemporaryDirectory() as folder:
        (Path(folder) / "note").touch()
        return (Path(folder) / "NOTE").exists()


# What can't be had on every system. Each reason says what a test that is skipped leaves open.

NEEDS_PS = pytest.mark.skipif(WINDOWS, reason="No ps here: unproven what happens when the programs can't be listed")
NEEDS_CLOSED_FILES = pytest.mark.skipif(
    WINDOWS or ROOT_USER, reason="Nothing can be closed to this user: unproven what happens when it is"
)
NEEDS_READ_ONLY = pytest.mark.skipif(
    ROOT_USER, reason="Root writes in every file: unproven what happens when one is read-only"
)
NEEDS_LINKS = pytest.mark.skipif(not can_link(), reason="This user can't make links: unproven what happens to one")
NEEDS_ONE_SPELLING = pytest.mark.skipif(
    not ignores_capitals(), reason="Capitals make another file here: unproven what happens where they don't"
)
NEEDS_ANY_NAME = pytest.mark.skipif(WINDOWS, reason="No folder can have this name here, so nothing is left open")
NEEDS_LONG_PATHS = pytest.mark.skipif(WINDOWS, reason="A path can't be this long here, so nothing is left open")


# Starts a command as a program of its own, as in the person's terminal: with no agent among the programs that started
# it, also when an agent runs these tests. The first program ends at once, and the second one waits until it has.
# Nobody else would stop the command, so the second one does, with all it started: when the tests stop waiting and
# remove the folder, when they are stopped themselves, which can't be seen on Windows, and after LONGEST.

APART = """
import subprocess, sys
given = {"stdin": sys.stdin, "stdout": sys.stdout, "stderr": sys.stderr}
subprocess.Popen([sys.executable, "-c", *sys.argv[1:]], start_new_session=True, **given)
"""
ALONE = """
import os, signal, subprocess, sys, threading, time
folder, tests, longest = sys.argv[1], int(sys.argv[2]), time.monotonic() + float(sys.argv[3])
ended = threading.Event()

def is_waited_for():
    try:
        os.name == "nt" or os.kill(tests, 0)  # which only asks if it is there, but on Windows would end it
    except ProcessLookupError:
        return False
    return os.path.isdir(folder) and time.monotonic() < longest

def watch():
    while is_waited_for():
        if ended.wait(0.5):
            return
    if os.name == "nt":
        subprocess.run(["taskkill", "/T", "/F", "/PID", str(os.getpid())], capture_output=True)
    real = {"PATH": "/usr/bin:/bin"}  # a test may have put a ps of its own in the PATH
    listed = subprocess.run(["ps", "-axo", "pid=,ppid="], env=real, capture_output=True, encoding="utf-8").stdout
    started = [os.getpid()]
    pairs = [line.split() for line in listed.splitlines()]
    for parent in started:  # which grows meanwhile
        started += [int(number) for number, by in pairs if int(by) == parent]
    for number in started[1:]:
        try:
            os.kill(number, signal.SIGKILL)
        except ProcessLookupError:
            pass
    os.killpg(0, signal.SIGKILL)  # what is left of this session, and this program too

while not os.path.exists(os.path.join(folder, "go")):
    if not is_waited_for():
        sys.exit(1)
    time.sleep(0.005)
program = subprocess.Popen(sys.argv[4:])
threading.Thread(target=watch, daemon=True).start()
code = program.wait()
ended.set()
with open(os.path.join(folder, "code"), "w", encoding="utf-8") as file:
    file.write(f"{code}\\n")
"""


def open_apart(
    args: list[str], folder: Path, env: Mapping[str, str], kept: Path, output: int | None = None
) -> subprocess.Popen[str]:
    """
    The command's exit code comes in the file "code" in the folder that is kept for it.
    """
    program = subprocess.Popen(
        [sys.executable, "-c", APART, ALONE, str(kept), str(os.getpid()), str(LONGEST), *args],
        cwd=folder,
        env=env,
        stdin=subprocess.PIPE,
        stdout=output,
        stderr=output,
        encoding="utf-8",
    )
    program.wait()
    (kept / "go").touch()
    return program


def read_code(file: Path) -> int:
    """
    The exit code that a program writes just after it has closed its output.
    """
    limit = time.monotonic() + 30
    while not (file.is_file() and file.read_text(encoding="utf-8").endswith("\n")):
        assert time.monotonic() < limit, "the command never ended"
        time.sleep(0.005)
    return int(file.read_text(encoding="utf-8"))


def run_apart(
    args: list[str], folder: Path, env: Mapping[str, str], stdin: str = "", limit: float = LIMIT
) -> subprocess.CompletedProcess[str]:
    with tempfile.TemporaryDirectory() as kept:
        program = open_apart(args, folder, env, Path(kept), subprocess.PIPE)
        said, wrong = program.communicate(stdin, limit)  # which also waits until the command has ended
        return subprocess.CompletedProcess(args, read_code(Path(kept) / "code"), said, wrong)


def wait_for(sign: Path) -> None:
    """
    Until another program has made this file. The limit is only there for one that never does.
    """
    limit = time.monotonic() + LIMIT
    while not sign.exists():
        assert time.monotonic() < limit, f"{sign.name} never came"
        time.sleep(0.01)


# The shell


@lru_cache
def find_sh() -> str:
    """
    On Windows, Git brings one that isn't in the PATH.
    """
    found = shutil.which("sh")
    if not found and WINDOWS:
        place = subprocess.run(["git", "--exec-path"], capture_output=True, encoding="utf-8", check=True).stdout
        found = str(Path(place.strip()).parents[2] / "bin/sh.exe")
    assert found, "these tests need sh"
    return found


# Programs with a name of their own

PASS_ON = {False: '"$@"; exit $?', True: "import subprocess, sys; sys.exit(subprocess.call(sys.argv[1:]))"}

# Runs one command after another, all from the same program.
LOOP = {
    False: 'while read -r file; do sh "$file" <"$file.in" >"$file.out" 2>"$file.err"; echo $? >"$file.code"; done',
    True: """
import json, os, subprocess, sys
for line in iter(sys.stdin.buffer.readline, b""):
    file = line.decode("utf-8").strip()
    with open(file, encoding="utf-8") as given:
        args, env, folder = json.load(given)
    with open(f"{file}.in", "rb") as asked, open(f"{file}.out", "wb") as said, open(f"{file}.err", "wb") as wrong:
        given = {"stdin": asked, "stdout": said, "stderr": wrong}
        code = subprocess.call(args, env={**os.environ, **env}, cwd=folder, **given)
    with open(f"{file}.code", "w", encoding="utf-8") as ended:
        ended.write(f"{code}\\n")
""",
}


def name_program(folder: Path, name: str) -> Path:
    """
    A real program with the name of, say, an agent, because that is how the script knows one. It is a shell, and on
    Windows it is Python.
    """
    if not WINDOWS:
        program = folder / name
        if not program.exists():
            program.symlink_to("/bin/sh")
        return program
    program = folder / f"{name}.exe"
    if not program.exists():
        copy_python(program)
    return program


def copy_python(program: Path) -> None:
    home = Path(sys.base_prefix)
    shutil.copy(home / "python.exe", program)
    for library in (*home.glob("python*.dll"), *home.glob("vcruntime*.dll")):
        shutil.copy(library, program.parent)
    program.with_suffix("._pth").write_text(f"{home / 'Lib'}\n{home / 'DLLs'}\n", encoding="utf-8")


def put_under(folder: Path, names: list[str], *args: str) -> list[str]:
    """
    The command, started by programs with these names, the nearest one last.
    """
    for name in reversed(names):
        own = [] if WINDOWS else [name]
        args = (str(name_program(folder, name)), "-c", PASS_ON[WINDOWS], *own, *args)
    return list(args)


def write_order(file: Path, args: tuple[str, ...], env: Mapping[str, str], folder: Path) -> None:
    """
    A command for the loop above.
    """
    if WINDOWS:
        file.write_text(json.dumps([args, env, str(folder)]), encoding="utf-8")
        return
    marks = "".join(f"{name}={shlex.quote(value)} " for name, value in env.items())
    file.write_text(f"cd {shlex.quote(str(folder))} && {marks}{shlex.join(args)}\n", encoding="utf-8")


# Waiting for a sign

# Runs the script that comes after the first argument, which is a file that it makes when it is about to wait for its
# turn.
SAYS_IT_WAITS = """
import pathlib, runpy, sys
try:
    import fcntl as system
    name = "flock"
except ImportError:
    import msvcrt as system
    name = "locking"
sign, turn = pathlib.Path(sys.argv[1]), getattr(system, name)
sys.argv = sys.argv[2:]

def wait(*given):
    sign.touch()
    return turn(*given)

setattr(system, name, wait)
runpy.run_path(sys.argv[0], run_name="__main__")
"""


def wait_until(is_so: Callable[[], object], otherwise: str) -> None:
    limit = time.monotonic() + LIMIT
    while not is_so():
        assert time.monotonic() < limit, otherwise
        time.sleep(0.02)


# Commands in the PATH


def add_command(folder: Path, name: str, code: str) -> None:
    """
    A command that is this Python code.
    """
    if WINDOWS:
        (folder / f"{name}.py").write_text(code, encoding="utf-8")
        (folder / f"{name}.cmd").write_text(f'@"{sys.executable}" "%~dp0{name}.py" %*\n', encoding="utf-8")
        return
    (folder / name).write_text(f"#!{sys.executable}\n{code}", encoding="utf-8")
    (folder / name).chmod(0o755)


def remove_command(folder: Path, name: str) -> None:
    (folder / (f"{name}.cmd" if WINDOWS else name)).unlink()


def stub_ps(folder: Path, script: str) -> Path:
    """
    A folder with a ps of its own, for what can't be had for real in a test that is marked with NEEDS_PS.
    """
    folder.mkdir(exist_ok=True)
    (folder / "ps").write_text(f"#!/bin/sh\n{script}\n", encoding="utf-8")
    (folder / "ps").chmod(0o755)
    return folder


def find_plain_path() -> str:
    """
    A PATH with git and the system's own programs, and without any agent.
    """
    if not WINDOWS:
        return "/usr/bin:/bin"
    git = shutil.which("git")
    assert git, "these tests need git"
    return os.pathsep.join([str(Path(git).parent), str(Path(os.environ["SYSTEMROOT"]) / "System32")])


def is_running(number: str) -> bool:
    if WINDOWS:
        asked = ["tasklist", "/NH", "/FI", f"PID eq {number}"]
        return number in subprocess.run(asked, capture_output=True, encoding="utf-8", errors="replace").stdout.split()
    return subprocess.run(["ps", "-p", number], capture_output=True, check=False).returncode == 0
