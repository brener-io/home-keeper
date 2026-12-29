"""
The borders between the modules, which no command can show. They are read from the code, without running it.
"""

from __future__ import annotations

import ast
from collections.abc import Callable
from graphlib import CycleError, TopologicalSorter
from pathlib import Path

import pytest
from conftest import MODULES, SCRIPT

BIG = "everything"  # what is left of the single file
# What every job uses. These import each other, and never a job.
SHARED = {
    "errors",
    "git",
    "settings",
    "wording",
    "records",
    "files",
    "kinds",
    "marks",
    "person",
    "agent",
    "event",
    "paths",
}
# What a command is about to do. These import only what is beside them here, so no settings and no other job.
READ_COMMANDS = {"shell": {"paths"}, "pushes": {"shell", "paths", "git"}}
MAY_START_PROGRAMS = {"git", "agent", BIG}
# The last three would hide an import from these tests, or run a file as a program of its own.
STARTERS = {"subprocess", "multiprocessing", "pty", "importlib", "runpy", "__import__"}
STARTS_IN_OS = ("os.exec", "os.spawn", "os.posix_spawn", "os.system", "os.popen", "os.fork", "os.startfile")


def read_modules(home: Path) -> dict[str, ast.Module]:
    """
    The code of each module, by its name after "keeper.". The folder itself has an empty name.
    """
    found = {}
    for file in home.rglob("*.py"):
        parts = file.relative_to(home).with_suffix("").parts
        name = ".".join(parts[:-1] if parts[-1] == "__init__" else parts)
        found[name] = ast.parse(file.read_text(encoding="utf-8"), str(file))
    return found


def read_imports(code: ast.Module) -> set[str]:
    """
    Everything that it imports, in full. One inside a function, an if or a try counts too.
    """
    found = set()
    for node in ast.walk(code):
        if isinstance(node, ast.Import):
            found |= {one.name for one in node.names}
        elif isinstance(node, ast.ImportFrom):
            found |= {f"{'.' * node.level}{node.module or ''}.{one.name}" for one in node.names}
    return found


def find_neighbours(home: Path) -> dict[str, set[str]]:
    """
    Which modules each module imports, by the longest name that is one: keeper.notes.find is in keeper.notes.
    """
    modules = read_modules(home)
    found: dict[str, set[str]] = {name: set() for name in modules}
    for name, code in modules.items():
        for imported in read_imports(code):
            first, *rest = imported.split(".")
            if first != "keeper":
                continue
            while rest and ".".join(rest) not in modules:
                rest.pop()
            found[name].add(".".join(rest))
    return found


def find_ring(home: Path) -> list[str]:
    try:
        TopologicalSorter(find_neighbours(home)).prepare()
    except CycleError as ring:
        return ring.args[1]
    return []


def find_users_of_the_big_one(home: Path) -> set[str]:
    return {name for name, neighbours in find_neighbours(home).items() if BIG in neighbours}


def find_shared_that_use_a_job(home: Path) -> set[str]:
    return {name for name, neighbours in find_neighbours(home).items() if name in SHARED and neighbours - SHARED}


def find_jobs_that_the_yes_uses(home: Path) -> set[str]:
    return find_neighbours(home)["yes"] - SHARED


def find_command_readers_that_know_more(home: Path) -> set[str]:
    neighbours = find_neighbours(home)
    return {name for name, known in READ_COMMANDS.items() if neighbours[name] - known}


def find_that_start_programs(home: Path) -> set[str]:
    return {name for name, code in read_modules(home).items() if starts_programs(code)}


def starts_programs(code: ast.Module) -> bool:
    used = {ast.unparse(node) for node in ast.walk(code) if isinstance(node, (ast.Attribute, ast.Name))}
    used |= read_imports(code)
    return any(name.split(".")[0] in STARTERS or name.startswith(STARTS_IN_OS) for name in used)


def find_that_start_git(home: Path) -> set[str]:
    """
    By a command that is written down as a list, which is how programs are started here.
    """
    return {
        name
        for name, code in read_modules(home).items()
        for node in ast.walk(code)
        if isinstance(node, ast.List) and node.elts and ast.unparse(node.elts[0]) == "'git'"
    }


def find_that_cannot_be_followed(home: Path) -> set[str]:
    """
    A relative import, or one of the folder as a whole, hides which module is meant.
    """
    relative = {name for name, code in read_modules(home).items() if any(one[0] == "." for one in read_imports(code))}
    return relative | {name for name, neighbours in find_neighbours(home).items() if "" in neighbours}


def find_that_print(home: Path) -> set[str]:
    return {name for name, code in read_modules(home).items() if prints(code)}


def prints(code: ast.Module) -> bool:
    used = {ast.unparse(node) for node in ast.walk(code) if isinstance(node, (ast.Attribute, ast.Name))}
    return bool((used | read_imports(code)) & {"print", "sys.stdout", "sys.stderr"})


# The modules as they are


def test_the_modules_are_found() -> None:
    """
    Or everything below would pass on nothing.
    """
    assert {"", BIG, *SHARED, *READ_COMMANDS} <= set(read_modules(MODULES))
    assert SHARED <= find_neighbours(MODULES)[BIG]


def test_no_modules_import_each_other() -> None:
    assert find_ring(MODULES) == []


def test_no_module_imports_the_big_one() -> None:
    assert find_users_of_the_big_one(MODULES) == set()


def test_what_is_shared_imports_no_job() -> None:
    assert find_shared_that_use_a_job(MODULES) == set()


def test_the_yes_imports_no_job() -> None:
    """
    Private names, the sweep and the handoff ask it whether something is agreed, and it asks them nothing.
    """
    assert find_jobs_that_the_yes_uses(MODULES) == set()


def test_what_reads_a_command_knows_no_settings_and_no_other_job() -> None:
    assert find_command_readers_that_know_more(MODULES) == set()


def test_only_these_modules_start_programs() -> None:
    assert find_that_start_programs(MODULES) == MAY_START_PROGRAMS


def test_only_one_module_starts_git() -> None:
    """
    The start file asks Git one thing by itself, for when the modules are missing or broken.
    """
    assert find_that_start_git(MODULES) == {"git"}
    assert find_that_start_git(SCRIPT.parent) == {"home_keeper", "keeper.git"}


def test_the_rules_about_notes_print_nothing() -> None:
    """
    They give back what is wrong, and whoever asked says it.
    """
    assert "notes" in read_modules(MODULES)
    assert "notes" not in find_that_print(MODULES)


def test_every_import_can_be_followed() -> None:
    assert find_that_cannot_be_followed(MODULES) == set()


# The checks themselves, on modules that are wrong


@pytest.mark.parametrize(
    ("find", "module", "code"),
    [
        (find_ring, "git", "from keeper.notes import find"),
        (find_ring, "errors", "from keeper.notes import find"),
        (find_ring, "errors", "import keeper.git"),
        (find_ring, "errors", "def late():\n    from keeper import notes"),
        (find_users_of_the_big_one, "notes", "from keeper.everything import main"),
        (find_users_of_the_big_one, "notes", "from keeper import everything"),
        (find_users_of_the_big_one, "jobs/notes", "import keeper.everything as rest"),
        (find_shared_that_use_a_job, "errors", "from keeper.cost import count"),
        (find_shared_that_use_a_job, "errors", "from keeper.everything import main"),
        (find_jobs_that_the_yes_uses, "yes", "from keeper.notes import find"),
        (find_jobs_that_the_yes_uses, "yes", "def late():\n    from keeper import cost"),
        (find_command_readers_that_know_more, "shell", "from keeper.notes import find"),
        (find_command_readers_that_know_more, "shell", "from keeper.git import git"),
        (find_command_readers_that_know_more, "pushes", "from keeper.settings import load_config"),
        (find_that_start_programs, "notes", "import subprocess"),
        (find_that_start_programs, "notes", "from subprocess import run"),
        (find_that_start_programs, "notes", "import os\nos.execvp('git', ['git'])"),
        (find_that_start_programs, "notes", "from os import system"),
        (find_that_start_programs, "notes", "__import__('keeper.everything')"),
        (find_that_start_programs, "notes", "from importlib import import_module"),
        (find_that_start_git, "notes", "run(['git', 'status'])"),
        (find_that_print, "notes", "print('too long')"),
        (find_that_print, "notes", "import sys\nsys.stderr.write('too long')"),
        (find_that_print, "notes", "from sys import stdout"),
        (find_that_cannot_be_followed, "notes", "from . import git"),
        (find_that_cannot_be_followed, "notes", "from .git import git"),
        (find_that_cannot_be_followed, "notes", "import keeper"),
    ],
)
def test_a_border_that_is_crossed_is_found(
    tmp_path: Path, find: Callable[[Path], object], module: str, code: str
) -> None:
    """
    In a chain without a ring: everything uses notes, which uses git, which uses errors.
    """
    right = {
        "__init__": "",
        "errors": "import json",
        "git": "from keeper.errors import SetupError",
        "cost": "",
        "yes": "from keeper.git import git",
        "settings": "",
        "paths": "",
        "shell": "from keeper.paths import join_path",
        "pushes": "from keeper.shell import Shell",
        "notes": "from keeper.git import git",
        BIG: "from keeper.notes import find",
        "jobs/__init__": "",
        "jobs/notes": "from keeper.notes import find",
    }
    (tmp_path / "jobs").mkdir()
    for name, text in right.items():
        (tmp_path / f"{name}.py").write_text(text, encoding="utf-8")
    assert not find(tmp_path)
    (tmp_path / f"{module}.py").write_text(f"{right[module]}\n{code}\n", encoding="utf-8")
    assert find(tmp_path)
