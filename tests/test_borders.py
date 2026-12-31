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
    "programs",
    "agent",
    "event",
    "paths",
    "version",
    "copy_state",
    "code_blocks",
    "named_file",
    "letters",
}
# What a command is about to do. These know no settings and no other job, so what is shared is no exception for them:
# they import only what is beside them here.
READ_COMMANDS = {"shell": {"paths"}, "pushes": {"shell", "paths", "git"}}
MAY_START_PROGRAMS = {"git", "programs", "model", "background", "trial", "renew_at_start"}
# What each of them starts, as the code has it. Only model leaves open which program it is.
STARTED = {
    # Git, and the modules themselves
    "home_keeper": {
        "asked",
        "importlib.import_module",
        "importlib.machinery.FileFinder",
        "importlib.machinery.SourceFileLoader",
    },
    "keeper.git": {"['git', '-C', str(root), *args]"},
    "keeper.programs": {"['ps', '-axo', 'pid=,ppid=,lstart=,comm=']"},
    "keeper.model": {"[program, *command[1:]]", "['taskkill', '/T', '/F', '/PID', str(process.pid)]"},
    "keeper.background": {
        "[sys.executable, str(STARTER), 'read']"
    },  # home-keeper itself, which then asks through sweep
    "keeper.trial": {"[sys.executable, '-B', str(starter), command]"},  # a new copy of it
    # The newer one that came with the skills
    "keeper.renew_at_start": {"[sys.executable, '-B', str(newer.start_file), 'renew', str(root)]"},
}
# Who else may use what starts a model: the one way to ask, and what is for model alone.
MAY_USE = {"ask_model": {"sweep"}, "run_and_wait": set(), "stop_with_children": set()}
# What each job may import besides what is shared. So the models, the cost, the review and the handoff know nothing
# about private names, a yes or the sweep. A new module has to come on this list.
MAY_ALSO_IMPORT = {
    **READ_COMMANDS,
    "yes": set(),  # private names and the sweep ask it whether something is agreed, and it asks them nothing
    "notes": set(),
    "reading_map": {"notes"},
    "commit_files": {"notes", "reading_map"},
    "note_moves": {"commit_files"},
    "note_changes": {"commit_files"},
    "compare": {"commit_files", "note_changes", "note_moves", "notes", "reading_map"},
    "cleanup": set(),
    "model": set(),
    "model_yes": {"model"},
    "window": set(),
    "cost": {"model", "window"},
    "names": {"yes"},
    "commit_names": {"names"},
    "clues": set(),
    "findings": {"model"},
    "whose": {"findings"},
    "open_work": set(),
    "written": {"notes", "yes", "findings", "whose"},
    "outside": {"names", "whose"},
    "private": {"yes", "names", "clues", "model", "findings", "whose"},
    "sweep": {
        "model",
        "model_yes",
        "cost",
        "notes",
        "cleanup",
        "yes",
        "names",
        "clues",
        "findings",
        "whose",
        "open_work",
        "written",
        "outside",
        "private",
    },
    "background": {"model", "findings", "sweep", "written"},
    "outgoing": {
        "background",
        "shell",
        "cost",
        "yes",
        "names",
        "findings",
        "open_work",
        "private",
    },
    "answers": {"yes", "names", "private"},  # carries out a yes, so it is above private and never below
    "known_reviews": set(),
    "unreviewed": {"known_reviews", "shell"},
    "review": {"shell", "pushes", "cost", "known_reviews", "unreviewed"},
    "handoff_place": set(),
    "kept_handoffs": set(),
    "old_handoffs": {"kept_handoffs"},
    "session_record": {"window"},
    "earlier_shortening": {"session_record"},
    "handoff": {"earlier_shortening", "handoff_place", "kept_handoffs", "missed_handoff", "old_handoffs"},
    "fullness": {"session_record", "window"},
    "reminder": {"fullness"},
    "missed_handoff": {"fullness", "kept_handoffs"},
    "worn_out": {"fullness", "kept_handoffs"},
    "automatic_handoff": {"fullness", "kept_handoffs", "missed_handoff", "worn_out"},
    "trial": set(),
    "own_plugin": {"read_hooks"},
    "arrival": {"own_plugin"},
    "updates": {"arrival", "own_plugin"},
    "about": {"updates"},
    "copy_in_git": set(),
    "renew_at_start": {"arrival", "copy_in_git"},
    "copy_changes": {"cleanup"},
    "renew": {"about", "copy_changes", "trial"},
    "git_hooks": set(),
    "own_project": set(),
    "install": {"git_hooks", "own_project", "renew", "try_out_place"},
    "try_out_place": set(),
    "try_out_loss": {"try_out_kept", "try_out_place"},
    "try_out_view": {"try_out_kept", "try_out_loss", "try_out_place", "try_out_stage"},
    "try_out_numbers": {"notes", "try_out_place"},
    "try_out_kept": {"try_out_new_commit", "try_out_place"},
    "try_out_new_commit": {"try_out_place"},
    "try_out_record": {"commit_files", "note_moves", "try_out_kept", "try_out_numbers", "try_out_place"},
    "try_out_newest": {"commit_files", "note_changes", "note_moves", "try_out_kept", "try_out_place"},
    "try_out_stage": {"try_out_kept", "try_out_newest", "try_out_numbers", "try_out_place", "try_out_record"},
    "try_out_keep": {
        "commit_files",
        "notes",
        "try_out",
        "try_out_kept",
        "try_out_loss",
        "try_out_newest",
        "try_out_numbers",
        "try_out_place",
        "try_out_record",
        "try_out_stage",
        "try_out_view",
        "try_out_way_in",
    },
    "try_out_way_in": {
        "commit_files",
        "try_out_kept",
        "try_out_loss",
        "try_out_newest",
        "try_out_place",
        "try_out_view",
    },
    "try_out_compare": {"compare", "note_changes", "reading_map", "try_out_place", "try_out_view"},
    "try_out_send": {"commit_names", "names", "try_out_place", "try_out_view"},
    "try_out": {
        "clean_up_plan",
        "commit_files",
        "install",
        "own_project",
        "try_out_kept",
        "try_out_loss",
        "try_out_place",
        "try_out_stage",
        "try_out_view",
    },
    "uninstall_loss": {"cleanup", "copy_changes", "kept_handoffs"},
    "uninstall_plan": {
        "git_hooks",
        "install",
        "model_yes",
        "names",
        "skills",
        "try_out_place",
        "uninstall_loss",
        "uninstall_steps",
        "write_hooks",
    },
    "uninstall_steps": set(),
    "uninstall": {"old_notes", "old_notes_back", "old_notes_view", "own_project", "uninstall_loss", "uninstall_plan"},
    "old_notes_record": set(),
    "old_note_places": {"install"},
    "old_note_names": set(),
    "old_notes": {"commit_files", "notes", "old_note_names", "old_note_places", "old_notes_record"},
    "old_notes_back": {"old_note_places", "old_notes"},
    "old_notes_view": {"old_note_places", "old_notes"},
    "read_hooks": set(),
    "write_hooks": {"git_hooks", "own_project", "read_hooks", "try_out_place"},
    "script_work": {"shell"},
    "shell_script": {"script_work", "shell"},
    "python_script": {"script_work"},
    "quiet_lines": {"python_script"},
    "own_file": set(),
    "hook_work": {"python_script", "quiet_lines", "script_work", "shell", "shell_script"},
    "old_handoff_hooks": {"hook_work", "read_hooks", "script_work"},
    "quiet_script": {"fullness", "hook_work", "old_handoff_hooks", "own_file", "quiet_lines"},
    "handoff_hooks": {"old_handoff_hooks", "old_handoffs", "quiet_script", "read_hooks", "write_hooks"},
    "skills": {"open_work", "read_hooks"},
    "panel": set(),
    "note_tree": set(),
    "clean_up_plan": {"commit_files", "notes"},
    "try_out_plan": {
        "clean_up_plan",
        "commit_files",
        "install",
        "note_tree",
        "own_project",
        "panel",
        "try_out",
        "try_out_place",
        "try_out_view",
    },
    "try_out_result": {
        "compare",
        "note_changes",
        "note_tree",
        "panel",
        "try_out",
        "try_out_compare",
        "try_out_keep",
        "try_out_numbers",
        "try_out_place",
        "try_out_stage",
        "try_out_view",
    },
    "exceptions": {"names", "notes", "open_work", "yes"},
    "check": {
        "answers",
        "cleanup",
        "cost",
        "exceptions",
        "names",
        "notes",
        "outgoing",
        "review",
        "skills",
        "write_hooks",
    },
    # These put the jobs together
    "session_start": {"handoff", "missed_handoff", "renew_at_start", "review", "skills"},
    "hook": {
        "answers",
        "automatic_handoff",
        "check",
        "handoff",
        "kept_handoffs",
        "model",
        "model_yes",
        "old_handoffs",
        "outgoing",
        "reminder",
        "review",
        "session_start",
        "skills",
        "sweep",
        "written",
    },
    "commands": {
        "about",
        "answers",
        "background",
        "check",
        "cleanup",
        "cost",
        "handoff",
        "handoff_hooks",
        "hook",
        "install",
        "model_yes",
        "old_handoffs",
        "quiet_script",
        "reading_map",
        "reminder",
        "renew",
        "review",
        "skills",
        "try_out",
        "try_out_compare",
        "try_out_keep",
        "try_out_plan",
        "try_out_result",
        "try_out_send",
        "try_out_view",
        "uninstall",
        "write_hooks",
        "yes",
    },
}
# The handoff and its reminder. Only what puts the jobs together imports them, and handoff_hooks, which also says how
# long an old handoff is kept, and uninstall_loss, which names those that would be gone. So another job that needs a
# session, a settings folder or the agent's own tool finds it in what is shared.
MAY_IMPORT_A_HANDOFF = {
    "handoff": {"hook", "session_start", "commands"},
    "kept_handoffs": {
        "handoff",
        "old_handoffs",
        "automatic_handoff",
        "missed_handoff",
        "worn_out",
        "hook",
        "uninstall_loss",
    },
    "old_handoffs": {"handoff", "hook", "handoff_hooks", "commands"},
    "reminder": {"hook", "commands"},
    "missed_handoff": {"automatic_handoff", "handoff", "session_start"},
    "automatic_handoff": {"hook"},
}
# All that the command line uses of what is shared: where the project is, whether Git looks there too, which tools there
# are, and what goes wrong. Without the settings, Git and the files it can't decide anything itself.
MAY_USE_FOR_A_COMMAND = {
    "keeper.git.find_root",
    "keeper.git.refuse_when_sent_elsewhere",
    "keeper.agent.TOOLS",
    "keeper.errors.SetupError",
}
# The last three would hide an import from these tests, or run a file as a program of its own.
STARTERS = {"subprocess", "multiprocessing", "pty", "importlib", "runpy", "__import__"}
NO_START = {"PIPE", "DEVNULL", "CalledProcessError", "TimeoutExpired"}  # what is used of subprocess besides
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


def find_users_of_the_command_line(home: Path) -> set[str]:
    return {name for name, neighbours in find_neighbours(home).items() if "commands" in neighbours}


def find_what_the_command_line_uses_too_much(home: Path) -> set[str]:
    used = read_imports(read_modules(home)["commands"])
    shared = {name for name in used if name.startswith("keeper.") and name.split(".")[1] in SHARED}
    return shared - MAY_USE_FOR_A_COMMAND


def find_without_one_line_about_their_job(home: Path) -> set[str]:
    said = {name: (ast.get_docstring(code) or "").strip() for name, code in read_modules(home).items()}
    return {name for name, about in said.items() if not about or "\n" in about}


def find_shared_that_use_a_job(home: Path) -> set[str]:
    return {name for name, neighbours in find_neighbours(home).items() if name in SHARED and neighbours - SHARED}


def find_that_start_programs(home: Path) -> set[str]:
    return {name for name, code in read_modules(home).items() if starts_programs(code)}


def starts_programs(code: ast.Module) -> bool:
    used = {ast.unparse(node) for node in ast.walk(code) if isinstance(node, (ast.Attribute, ast.Name))}
    used |= read_imports(code)
    return any(name.split(".")[0] in STARTERS or name.startswith(STARTS_IN_OS) for name in used)


def find_started(home: Path) -> dict[str, set[str]]:
    """
    The command of each program that a module starts. A start that hides its command is there as a whole, so that it is
    on no list.
    """
    found = {name: read_commands(code) for name, code in read_modules(home).items()}
    return {name: commands for name, commands in found.items() if commands}


def read_commands(code: ast.Module) -> set[str]:
    nodes = list(ast.walk(code))
    calls = {node.func: node for node in nodes if isinstance(node, ast.Call)}
    types = {node.value for node in nodes if isinstance(node, ast.Subscript)}  # such as subprocess.Popen[bytes]
    parts = {node.value: node for node in nodes if isinstance(node, ast.Attribute)}
    found = set()
    for node in nodes:
        if isinstance(node, (ast.Import, ast.ImportFrom)):
            line = ast.unparse(node)
            if "subprocess" in line and line != "import subprocess":  # under another name
                found.add(line)
        elif isinstance(node, ast.Name) and node.id == "subprocess":
            part = parts.get(node)
            if part in calls:
                found.add(read_command(calls[part]))
            elif not part or (part not in types and part.attr not in NO_START):
                found.add(ast.unparse(part or node))
    used = {ast.unparse(node) for node in nodes if isinstance(node, (ast.Attribute, ast.Name))} | read_imports(code)
    others = STARTERS - {"subprocess"}
    return found | {name for name in used if name.split(".")[0] in others or name.startswith(STARTS_IN_OS)}


def read_command(call: ast.Call) -> str:
    """
    The whole call, when something else in it can say which program it is.
    """
    is_plain = call.args and not any(more.arg in {None, "executable", "shell"} for more in call.keywords)
    return ast.unparse(call.args[0] if is_plain else call)


def find_users(home: Path) -> dict[str, set[str]]:
    """
    Which other modules use what starts a model, by its own name or through the module.
    """
    found: dict[str, set[str]] = {name: set() for name in MAY_USE}
    for module, code in read_modules(home).items():
        used = {node.attr for node in ast.walk(code) if isinstance(node, ast.Attribute)}
        used |= {name.split(".")[-1] for name in read_imports(code)}
        for name in found.keys() & used:
            found[name].add(module)
    return found


def find_wrong_users(home: Path) -> bool:
    return any(users - MAY_USE[name] for name, users in find_users(home).items())


def find_jobs_that_import_too_much(home: Path) -> set[str]:
    neighbours = find_neighbours(home)
    may = {name: more if name in READ_COMMANDS else SHARED | more for name, more in MAY_ALSO_IMPORT.items()}
    return {name for name, those in may.items() if neighbours.get(name, set()) - those}


def find_wrong_users_of_a_handoff(home: Path) -> set[str]:
    neighbours = find_neighbours(home)
    users = {part: {name for name, used in neighbours.items() if part in used} for part in MAY_IMPORT_A_HANDOFF}
    return set().union(*(users[part] - may for part, may in MAY_IMPORT_A_HANDOFF.items()))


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
    Or everything below would pass on nothing. Each of them is shared or a job, so none is without a border.
    """
    assert {"", *SHARED, *MAY_ALSO_IMPORT} == set(read_modules(MODULES))
    neighbours = find_neighbours(MODULES)
    assert SHARED <= set().union(*(neighbours[job] for job in neighbours.keys() - SHARED))


def test_each_module_says_its_job_in_one_line() -> None:
    assert find_without_one_line_about_their_job(MODULES) == set()


def test_no_modules_import_each_other() -> None:
    assert find_ring(MODULES) == []


def test_no_module_imports_the_command_line() -> None:
    assert find_users_of_the_command_line(MODULES) == set()


def test_the_command_line_decides_nothing_itself() -> None:
    assert find_what_the_command_line_uses_too_much(MODULES) == set()


def test_what_is_shared_imports_no_job() -> None:
    assert find_shared_that_use_a_job(MODULES) == set()


def test_only_these_modules_start_programs() -> None:
    assert find_that_start_programs(MODULES) == MAY_START_PROGRAMS


def test_only_one_module_can_start_a_model() -> None:
    """
    The others start one program each, which their own code names.
    """
    assert find_started(SCRIPT.parent) == STARTED
    assert find_users(MODULES) == MAY_USE


def test_these_jobs_import_no_other_job_than_the_list_says() -> None:
    assert find_jobs_that_import_too_much(MODULES) == set()


def test_no_other_job_imports_the_handoff() -> None:
    neighbours = find_neighbours(MODULES)
    assert MAY_IMPORT_A_HANDOFF.keys() <= neighbours["hook"] | neighbours["session_start"]
    assert find_wrong_users_of_a_handoff(MODULES) == set()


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
        (find_users_of_the_command_line, "notes", "from keeper.commands import main"),
        (find_users_of_the_command_line, "notes", "from keeper import commands"),
        (find_users_of_the_command_line, "jobs/notes", "import keeper.commands as rest"),
        (find_what_the_command_line_uses_too_much, "commands", "from keeper.settings import load_config"),
        (find_what_the_command_line_uses_too_much, "commands", "from keeper.git import git"),
        (find_what_the_command_line_uses_too_much, "commands", "def late():\n    from keeper import files"),
        (find_without_one_line_about_their_job, "late", "from keeper.git import git"),
        (find_without_one_line_about_their_job, "late", '"""\nOne thing.\nAnd another.\n"""'),
        (find_shared_that_use_a_job, "errors", "from keeper.cost import count"),
        (find_shared_that_use_a_job, "errors", "from keeper.commands import main"),
        (find_jobs_that_import_too_much, "yes", "from keeper.notes import find"),
        (find_jobs_that_import_too_much, "yes", "def late():\n    from keeper import cost"),
        (find_jobs_that_import_too_much, "shell", "from keeper.notes import find"),
        (find_jobs_that_import_too_much, "shell", "from keeper.git import git"),
        (find_jobs_that_import_too_much, "pushes", "from keeper.settings import load_config"),
        (find_that_start_programs, "notes", "import subprocess"),
        (find_that_start_programs, "notes", "from subprocess import run"),
        (find_that_start_programs, "notes", "import os\nos.execvp('git', ['git'])"),
        (find_that_start_programs, "notes", "from os import system"),
        (find_that_start_programs, "notes", "__import__('keeper.commands')"),
        (find_that_start_programs, "notes", "from importlib import import_module"),
        (find_wrong_users, "notes", "from keeper.model import run_and_wait"),
        (find_wrong_users, "notes", "from keeper.model import ask_model"),
        (find_wrong_users, "notes", "from keeper.model import ask_model as ask"),
        (find_wrong_users, "notes", "from keeper import model\nmodel.ask_model('claude', '', 1)"),
        (find_wrong_users, "commands", "from keeper.model import run_and_wait"),
        (find_jobs_that_import_too_much, "cost", "from keeper.notes import find"),
        (find_jobs_that_import_too_much, "private", "from keeper.sweep import sweep"),
        (find_jobs_that_import_too_much, "handoff", "from keeper.window import find_shortening_point"),
        (find_jobs_that_import_too_much, "reminder", "from keeper.handoff import name_handoff"),
        (find_wrong_users_of_a_handoff, "notes", "from keeper.handoff import find_own_session"),
        (find_wrong_users_of_a_handoff, "notes", "from keeper import reminder"),
        (find_wrong_users_of_a_handoff, "reminder", "def late():\n    from keeper import handoff"),
        (find_wrong_users_of_a_handoff, "handoff_hooks", "from keeper.reminder import remind"),
        (find_jobs_that_import_too_much, "review", "from keeper.yes import explain_yes"),
        (find_jobs_that_import_too_much, "handoff_hooks", "from keeper.install import install"),
        (find_jobs_that_import_too_much, "commands", "from keeper.names import read_names"),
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
    In a chain without a ring: check uses notes, which uses git, which uses errors.
    """
    right = {
        "__init__": "",
        "errors": "import json",
        "git": "from keeper.errors import SetupError",
        "cost": "",
        "window": "",
        "handoff": "from keeper.git import git",
        "fullness": "from keeper.window import find_shortening_point",
        "reminder": "from keeper.fullness import find_full_session",
        "yes": "from keeper.git import git",
        "settings": "",
        "private": "",
        "sweep": "from keeper.private import find_unread",
        "paths": "",
        "shell": "from keeper.paths import join_path",
        "pushes": "from keeper.shell import Shell",
        "review": "from keeper.pushes import find_pushes",
        "notes": "from keeper.git import git",
        "check": "from keeper.notes import find",
        "handoff_hooks": "from keeper.old_handoffs import explain_clearing_up",
        "old_handoffs": "",
        "commands": "from keeper.check import check\nfrom keeper.git import find_root",
        "late": "",
        "jobs/__init__": "",
        "jobs/notes": "from keeper.notes import find",
    }
    (tmp_path / "jobs").mkdir()
    about = '"""\nIts job.\n"""\n'
    for name, text in right.items():
        (tmp_path / f"{name}.py").write_text(about + text, encoding="utf-8")
    assert not find(tmp_path)
    about = "" if module == "late" else about
    (tmp_path / f"{module}.py").write_text(f"{about}{right[module]}\n{code}\n", encoding="utf-8")
    assert find(tmp_path)


@pytest.mark.parametrize(
    "start",
    [
        "subprocess.run(['claude', '-p'])",
        "subprocess.Popen(['codex', 'exec'])",
        "subprocess.run([tool, *args])",
        "subprocess.run(command)",
        "subprocess.run(args=['claude'])",
        "subprocess.run(['git', 'status'], executable='claude')",
        "subprocess.run(['git', 'status'], shell=True)",
        "subprocess.run(['git', 'status'], **more)",
        "subprocess.check_output(['claude'])",
        "start = subprocess.run",
        "start = subprocess",
        "import subprocess as programs",
        "from subprocess import run",
        "os.system('claude -p')",
        "from os import execvp",
        "import runpy",
    ],
)
def test_a_module_that_may_start_one_program_cannot_start_another(tmp_path: Path, start: str) -> None:
    right = """
import subprocess

def git(process: subprocess.Popen[bytes]) -> None:
    try:
        subprocess.run(['git', 'status'], stdout=subprocess.PIPE, check=True)
    except subprocess.CalledProcessError:
        pass
"""
    (tmp_path / "git.py").write_text(right, encoding="utf-8")
    assert find_started(tmp_path) == {"git": {"['git', 'status']"}}
    (tmp_path / "git.py").write_text(f"{right}\n{start}\n", encoding="utf-8")
    assert find_started(tmp_path) != {"git": {"['git', 'status']"}}
