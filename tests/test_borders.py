"""
The borders between the modules, which no command can show. They are read from the code, without running it.
"""

from __future__ import annotations

import ast
from collections.abc import Callable, Container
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
    "copies.version",
    "copies.state",
    "note_files.code_blocks",
    "named_file",
    "letters",
}
# What a command is about to do. These know no settings and no other job, so what is shared is no exception for them:
# they import only what is beside them here.
READ_COMMANDS = {"shell": {"paths"}, "reviews.pushes": {"shell", "paths", "git"}}
# Which modules start a program, and which one, as the code has it. Only model_use.ask leaves that open.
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
    "keeper.model_use.ask": {"[program, *command[1:]]", "['taskkill', '/T', '/F', '/PID', str(process.pid)]"},
    # home-keeper itself, which then asks through privacy.sweep
    "keeper.privacy.background": {"[sys.executable, str(STARTER), 'read']"},
    "keeper.copies.trial": {"[sys.executable, '-B', str(starter), command]"},  # a new copy of it
    # The newer one that came with the skills
    "keeper.copies.renew_at_start": {"[sys.executable, '-B', str(newer.start_file), 'renew', str(root)]"},
}
# Who else may use what starts a model: the one way to ask, and what is for model alone.
MAY_USE = {"ask_model": {"privacy.sweep"}, "run_and_wait": set(), "stop_with_children": set()}
# What each job may import besides what is shared. So the models, the cost, the review and the handoff know nothing
# about private names, a yes or the sweep. And a job that needs a session, a settings folder or the agent's own tool
# finds it in what is shared, not in the handoff or its reminder. A new module has to come on this list.
MAY_ALSO_IMPORT = {
    # A folder itself, which runs before any module in it
    "": set(),
    "note_files": set(),
    "model_use": set(),
    "handoffs": set(),
    "privacy": set(),
    "reviews": set(),
    "agent_hooks": set(),
    "copies": set(),
    "older_notes": set(),
    "removal": set(),
    "try_outs": set(),
    "abilities": set(),
    **READ_COMMANDS,
    "privacy.yes": set(),  # private names and the sweep ask it whether something is agreed, and it asks them nothing
    "note_files.rules": set(),
    "note_files.long_notes": {"note_files.rules"},
    "note_files.reading_map": {"note_files.rules"},
    "note_files.commit_files": {"note_files.reading_map", "note_files.rules"},
    "note_files.moves": {"note_files.commit_files"},
    "note_files.splits": {"note_files.commit_files", "note_files.moves"},
    "note_files.changes": {"note_files.commit_files", "note_files.splits"},
    "note_files.compare": {
        "note_files.changes",
        "note_files.commit_files",
        "note_files.moves",
        "note_files.reading_map",
        "note_files.rules",
        "note_files.splits",
    },
    "note_files.cleanup": set(),
    "model_use.ask": set(),
    "model_use.yes": {"model_use.ask"},
    "window": set(),
    "model_use.cost": {"model_use.ask", "window"},
    "privacy.names": {"privacy.yes"},
    "privacy.commit_names": {"privacy.names"},
    "privacy.clues": set(),
    "privacy.findings": {"model_use.ask"},
    "privacy.whose": {"privacy.findings"},
    "note_files.open_work": set(),
    "privacy.written": {"note_files.rules", "privacy.yes", "privacy.findings", "privacy.whose"},
    "privacy.outside": {"privacy.names", "privacy.whose"},
    "privacy.undecided": {
        "privacy.yes",
        "privacy.names",
        "privacy.clues",
        "model_use.ask",
        "privacy.findings",
        "privacy.whose",
    },
    "privacy.sweep": {
        "model_use.ask",
        "model_use.yes",
        "model_use.cost",
        "note_files.rules",
        "note_files.cleanup",
        "privacy.yes",
        "privacy.names",
        "privacy.clues",
        "privacy.findings",
        "privacy.whose",
        "note_files.open_work",
        "privacy.written",
        "privacy.outside",
        "privacy.undecided",
    },
    "privacy.background": {"model_use.ask", "privacy.findings", "privacy.sweep", "privacy.written"},
    "privacy.outgoing": {
        "privacy.background",
        "shell",
        "model_use.cost",
        "privacy.yes",
        "privacy.names",
        "privacy.findings",
        "note_files.open_work",
        "privacy.undecided",
    },
    # Carries out a yes, so it is above undecided and never below
    "privacy.answers": {"change_settings", "privacy.names", "privacy.undecided", "privacy.yes"},
    "reviews.known": set(),
    "reviews.unreviewed": {"reviews.known", "shell"},
    "reviews.before_push": {"shell", "reviews.pushes", "model_use.cost", "reviews.known", "reviews.unreviewed"},
    "handoffs.place": set(),
    "handoffs.kept": set(),
    "handoffs.old": {"handoffs.kept"},
    "handoffs.session_record": {"window"},
    "handoffs.earlier_shortening": {"handoffs.session_record"},
    "handoffs.save_and_give": {
        "handoffs.earlier_shortening",
        "handoffs.kept",
        "handoffs.missed",
        "handoffs.old",
        "handoffs.place",
    },
    "handoffs.fullness": {"handoffs.session_record", "window"},
    "handoffs.reminder": {"handoffs.fullness"},
    "handoffs.missed": {"handoffs.fullness", "handoffs.kept"},
    "handoffs.worn_out": {"handoffs.fullness", "handoffs.kept"},
    "handoffs.automatic": {"handoffs.fullness", "handoffs.kept", "handoffs.missed", "handoffs.worn_out"},
    "copies.trial": set(),
    "copies.own_plugin": {"agent_hooks.read"},
    "copies.arrival": {"copies.own_plugin"},
    "copies.updates": {"copies.arrival", "copies.own_plugin"},
    "copies.about": {"copies.updates"},
    "copies.in_git": set(),
    "copies.renew_at_start": {"copies.arrival", "copies.in_git"},
    "copies.changes": {"note_files.cleanup"},
    "copies.renew": {"copies.about", "copies.changes", "copies.in_git", "copies.trial"},
    "agent_hooks.git_hooks": set(),
    "agent_hooks.line_in_hook": {"agent_hooks.git_hooks"},
    "own_project": set(),
    "copies.install": {
        "agent_hooks.git_hooks",
        "agent_hooks.line_in_hook",
        "agent_hooks.own_file",
        "copies.in_git",
        "copies.renew",
        "own_project",
        "try_out_place",
    },
    "try_out_place": set(),
    "try_outs.loss": {"try_out_place", "try_outs.kept"},
    "try_outs.view": {
        "try_out_place",
        "try_outs.kept",
        "try_outs.loss",
        "try_outs.progress",
        "try_outs.stage",
    },
    "try_outs.numbers": {"note_files.rules", "try_out_place"},
    "try_outs.kept": {"try_out_place", "try_outs.new_commit"},
    "try_outs.new_commit": {"try_out_place"},
    "try_outs.lost_branch": {"try_out_place", "try_outs.kept"},
    "try_outs.record": {
        "note_files.commit_files",
        "note_files.moves",
        "note_files.splits",
        "try_outs.splits",
        "try_out_place",
        "try_outs.kept",
        "try_outs.numbers",
    },
    "try_outs.newest": {
        "note_files.changes",
        "note_files.commit_files",
        "note_files.moves",
        "try_out_place",
        "try_outs.kept",
    },
    "try_outs.progress": {
        "note_files.clean_up_plan",
        "try_out_place",
        "try_outs.numbers",
        "try_outs.splits",
    },
    "try_outs.splits": {"note_files.clean_up_plan", "try_out_place", "try_outs.numbers"},
    "try_outs.stage": {
        "try_out_place",
        "try_outs.kept",
        "try_outs.lost_branch",
        "try_outs.newest",
        "try_outs.progress",
        "try_outs.record",
    },
    "try_outs.keep": {
        "note_files.clean_up_plan",
        "note_files.commit_files",
        "note_files.rules",
        "try_out_place",
        "try_outs.kept",
        "try_outs.loss",
        "try_outs.make",
        "try_outs.newest",
        "try_outs.numbers",
        "try_outs.progress",
        "try_outs.record",
        "try_outs.splits",
        "try_outs.stage",
        "try_outs.view",
        "try_outs.way_in",
    },
    "try_outs.way_in": {
        "note_files.commit_files",
        "try_out_place",
        "try_outs.kept",
        "try_outs.loss",
        "try_outs.newest",
        "try_outs.view",
    },
    "try_outs.compare": {
        "note_files.changes",
        "note_files.compare",
        "note_files.reading_map",
        "try_out_place",
        "try_outs.splits",
        "try_outs.view",
    },
    "try_outs.send": {"privacy.commit_names", "privacy.names", "try_out_place", "try_outs.view"},
    "try_outs.make": {
        "copies.install",
        "note_files.clean_up_plan",
        "note_files.commit_files",
        "own_project",
        "try_out_place",
        "try_outs.kept",
        "try_outs.loss",
        "try_outs.stage",
        "try_outs.view",
    },
    "removal.loss": {"copies.changes", "handoffs.kept", "note_files.cleanup"},
    "removal.plan": {
        "agent_hooks.git_hooks",
        "agent_hooks.line_in_hook",
        "agent_hooks.write",
        "copies.install",
        "model_use.yes",
        "privacy.names",
        "removal.loss",
        "removal.steps",
        "skills",
        "try_out_place",
    },
    "removal.steps": set(),
    "removal.take_out": {
        "older_notes.back",
        "older_notes.choose",
        "older_notes.view",
        "own_project",
        "removal.loss",
        "removal.plan",
    },
    "older_notes.record": set(),
    "older_notes.places": {"copies.install"},
    "older_notes.names": set(),
    "older_notes.during": {"note_files.commit_files", "note_files.moves", "try_outs.kept"},
    "older_notes.choose": {
        "note_files.commit_files",
        "note_files.moves",
        "note_files.rules",
        "older_notes.during",
        "older_notes.names",
        "older_notes.places",
        "older_notes.record",
    },
    "older_notes.back": {"older_notes.choose", "older_notes.places"},
    "older_notes.view": {"older_notes.choose", "older_notes.during", "older_notes.places"},
    "agent_hooks.read": set(),
    "agent_hooks.write": {"agent_hooks.git_hooks", "agent_hooks.read", "own_project", "try_out_place"},
    "agent_hooks.script_work": {"shell"},
    "agent_hooks.shell_script": {"agent_hooks.script_work", "shell"},
    "agent_hooks.python_script": {"agent_hooks.script_work"},
    "agent_hooks.quiet_lines": {"agent_hooks.python_script"},
    "agent_hooks.own_file": set(),
    "agent_hooks.work": {
        "agent_hooks.python_script",
        "agent_hooks.quiet_lines",
        "agent_hooks.script_work",
        "agent_hooks.shell_script",
        "shell",
    },
    "agent_hooks.old_handoff": {"agent_hooks.read", "agent_hooks.script_work", "agent_hooks.work"},
    "agent_hooks.quiet_script": {
        "agent_hooks.old_handoff",
        "agent_hooks.own_file",
        "agent_hooks.quiet_lines",
        "agent_hooks.work",
        "handoffs.fullness",
    },
    "agent_hooks.handoff": {
        "agent_hooks.old_handoff",
        "agent_hooks.quiet_script",
        "agent_hooks.read",
        "agent_hooks.write",
        "handoffs.old",
    },
    "said": set(),
    "change_settings": set(),
    "turn_down": set(),
    "skills": {"agent_hooks.read", "note_files.open_work", "said", "turn_down"},
    "abilities.new_in": {"note_files.long_notes"},
    "abilities.unasked": {"abilities.new_in", "change_settings", "said", "turn_down"},
    "abilities.unsaid": {"abilities.unasked", "copies.version", "said"},
    "abilities.offers": {"abilities.new_in", "abilities.unasked", "agent_hooks.read", "copies.arrival"},
    "abilities.at_start": {"abilities.new_in", "abilities.offers", "abilities.unasked", "said"},
    "abilities.in_setup": {
        "abilities.new_in",
        "abilities.offers",
        "abilities.unasked",
        "agent_hooks.write",
        "copies.state",
        "said",
    },
    "panel": set(),
    "note_files.tree": set(),
    "note_files.new_places": {"note_files.commit_files"},
    "note_files.clean_up_plan": {"note_files.commit_files", "note_files.new_places", "note_files.rules"},
    "try_outs.plan": {
        "copies.install",
        "note_files.clean_up_plan",
        "note_files.commit_files",
        "note_files.tree",
        "own_project",
        "panel",
        "try_out_place",
        "try_outs.make",
        "try_outs.view",
    },
    "try_outs.result": {
        "note_files.changes",
        "note_files.compare",
        "note_files.tree",
        "panel",
        "try_out_place",
        "try_outs.compare",
        "try_outs.keep",
        "try_outs.make",
        "try_outs.numbers",
        "try_outs.splits",
        "try_outs.stage",
        "try_outs.view",
    },
    "exceptions": {
        "abilities.unsaid",
        "note_files.open_work",
        "note_files.rules",
        "privacy.names",
        "privacy.yes",
    },
    "check": {
        "agent_hooks.write",
        "copies.in_git",
        "exceptions",
        "model_use.cost",
        "note_files.cleanup",
        "note_files.rules",
        "privacy.answers",
        "privacy.names",
        "privacy.outgoing",
        "reviews.before_push",
        "skills",
    },
    # These put the jobs together
    "session_start": {
        "abilities.at_start",
        "copies.renew_at_start",
        "handoffs.missed",
        "handoffs.save_and_give",
        "reviews.before_push",
        "skills",
    },
    "hook": {
        "abilities.unasked",
        "check",
        "handoffs.automatic",
        "handoffs.kept",
        "handoffs.old",
        "handoffs.reminder",
        "handoffs.save_and_give",
        "model_use.ask",
        "model_use.yes",
        "privacy.answers",
        "privacy.outgoing",
        "privacy.sweep",
        "privacy.written",
        "reviews.before_push",
        "session_start",
        "skills",
        "turn_down",
    },
    "commands": {
        "abilities.in_setup",
        "abilities.unasked",
        "agent_hooks.handoff",
        "agent_hooks.quiet_script",
        "agent_hooks.write",
        "check",
        "copies.about",
        "copies.install",
        "copies.renew",
        "handoffs.old",
        "handoffs.reminder",
        "handoffs.save_and_give",
        "hook",
        "model_use.cost",
        "model_use.yes",
        "note_files.cleanup",
        "note_files.reading_map",
        "privacy.answers",
        "privacy.background",
        "privacy.yes",
        "removal.take_out",
        "reviews.before_push",
        "skills",
        "try_outs.compare",
        "try_outs.keep",
        "try_outs.make",
        "try_outs.plan",
        "try_outs.result",
        "try_outs.send",
        "try_outs.view",
        "turn_down",
    },
}
# All that the command line uses of what is shared: where the project is, whether Git looks there too, which tools there
# are, and what goes wrong. Without the settings, Git and the files it can't decide anything itself.
MAY_USE_FOR_A_COMMAND = {
    "keeper.git.find_root",
    "keeper.git.refuse_when_sent_elsewhere",
    "keeper.agent.TOOLS",
    "keeper.errors.SetupError",
}
# What starts programs besides subprocess. The last three would hide an import from these tests, or run a file as a
# program of its own.
STARTERS = {"multiprocessing", "pty", "importlib", "runpy", "__import__"}
NO_START = {"PIPE", "DEVNULL", "CalledProcessError", "TimeoutExpired"}  # what is used of subprocess besides
STARTS_IN_OS = ("os.exec", "os.spawn", "os.posix_spawn", "os.system", "os.popen", "os.fork", "os.startfile")


# Every name that a module right in keeper/ has or ever had. Python takes a folder before a module of the same name, so
# with such a folder left behind an older copy can't start. A new one comes on this list, and none ever goes off it.
OF_MODULES = set(
    """
    about agent answers arrival automatic_handoff background change_settings check clean_up_plan cleanup clues
    code_blocks commands commit_files commit_names compare copy_changes copy_in_git copy_state cost earlier_shortening
    errors event everything exceptions files findings fullness git git_hooks handoff handoff_hooks handoff_place hook
    hook_work hooks install kept_handoffs kinds known_reviews letters marks missed_handoff model model_yes named_file
    names newest note_changes note_moves note_tree notes old_handoff_hooks old_handoffs old_note_names
    old_note_places old_notes old_notes_back old_notes_record old_notes_view open_work outgoing outside own_file
    own_plugin own_project panel paths person private programs pushes python_script quiet_lines quiet_script read_hooks
    reading_map records reminder renew renew_at_start review said script_work session_record session_start settings
    shell shell_script skills sweep trial try_out try_out_compare try_out_keep try_out_kept try_out_loss
    try_out_new_commit try_out_newest try_out_numbers try_out_place try_out_plan try_out_record try_out_result
    try_out_send try_out_stage try_out_view try_out_way_in turn_down uninstall uninstall_loss uninstall_plan
    uninstall_steps unreviewed updates version whose window wording worn_out write_hooks written yes
    """.split()
)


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


def find_folders(home: Path) -> set[str]:
    """
    Each one with a module in it, by its name after "keeper.". The one that holds them all has an empty name.
    """
    return {".".join(file.relative_to(home).parent.parts) for file in home.rglob("*.py")}


def find_folder_of(name: str, folders: set[str]) -> str:
    return name if name in folders else name.rpartition(".")[0]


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


def find_module(imported: str, modules: Container[str]) -> str | None:
    """
    The longest name that is one: keeper.git.git is in keeper.git. None is something from outside.
    """
    first, *rest = imported.split(".")
    if first != "keeper":
        return None
    while rest and ".".join(rest) not in modules:
        rest.pop()
    return ".".join(rest)


def find_neighbours(home: Path) -> dict[str, set[str]]:
    """
    Which modules each module imports.
    """
    modules = read_modules(home)
    found = {name: {find_module(one, modules) for one in read_imports(code)} for name, code in modules.items()}
    return {name: {one for one in those if one is not None} for name, those in found.items()}


def find_ring(home: Path) -> list[str]:
    return find_ring_in(find_neighbours(home))


def find_ring_of_folders(home: Path) -> list[str]:
    """
    Without the modules at the top: every folder may use those, and some of them put the folders together.
    """
    folders = find_folders(home)
    needs: dict[str, set[str]] = {folder: set() for folder in folders if folder}
    for name, neighbours in find_neighbours(home).items():
        folder = find_folder_of(name, folders)
        if folder:
            needs[folder] |= {find_folder_of(one, folders) for one in neighbours} - {folder, ""}
    return find_ring_in(needs)


def find_ring_in(needs: dict[str, set[str]]) -> list[str]:
    try:
        TopologicalSorter(needs).prepare()
    except CycleError as ring:
        return ring.args[1]
    return []


def find_folders_too_deep(home: Path) -> set[str]:
    return {folder for folder in find_folders(home) if "." in folder}


def find_missing_names(home: Path) -> set[str]:
    return {name for name in read_modules(home).keys() - find_folders(home) if "." not in name} - OF_MODULES


def find_folders_named_as_a_module(home: Path) -> set[str]:
    return find_folders(home) & OF_MODULES


def find_what_the_command_line_uses_too_much(home: Path) -> set[str]:
    modules = read_modules(home)
    shared = {name for name in read_imports(modules["commands"]) if find_module(name, modules) in SHARED}
    return shared - MAY_USE_FOR_A_COMMAND


def find_without_one_line_about_their_job(home: Path) -> set[str]:
    """
    A folder says it in its __init__.py, so one without that file says nothing.
    """
    said = dict.fromkeys(find_folders(home), "")
    said |= {name: (ast.get_docstring(code) or "").strip() for name, code in read_modules(home).items()}
    return {name for name, about in said.items() if not about or "\n" in about}


def find_shared_that_use_a_job(home: Path) -> set[str]:
    return {name for name, neighbours in find_neighbours(home).items() if name in SHARED and neighbours - SHARED}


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
    return found | {name for name in used if name.split(".")[0] in STARTERS or name.startswith(STARTS_IN_OS)}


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
    A relative import, or one of a folder as a whole, hides which module is meant.
    """
    relative = {name for name, code in read_modules(home).items() if any(one[0] == "." for one in read_imports(code))}
    folders = find_folders(home)
    return relative | {name for name, neighbours in find_neighbours(home).items() if neighbours & folders}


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
    assert {*SHARED, *MAY_ALSO_IMPORT} == set(read_modules(MODULES))
    neighbours = find_neighbours(MODULES)
    assert SHARED <= set().union(*(neighbours[job] for job in neighbours.keys() - SHARED))


def test_each_module_and_each_folder_says_its_job_in_one_line() -> None:
    assert find_without_one_line_about_their_job(MODULES) == set()


def test_no_modules_import_each_other() -> None:
    assert find_ring(MODULES) == []


def test_no_folders_need_each_other() -> None:
    assert find_ring_of_folders(MODULES) == []


def test_no_folder_is_in_another_one() -> None:
    assert find_folders_too_deep(MODULES) == set()


def test_no_folder_has_a_name_that_a_module_ever_had() -> None:
    assert find_missing_names(MODULES) == set()
    assert find_folders_named_as_a_module(MODULES) == set()


def test_the_command_line_decides_nothing_itself() -> None:
    assert find_what_the_command_line_uses_too_much(MODULES) == set()


def test_what_is_shared_imports_no_job() -> None:
    assert find_shared_that_use_a_job(MODULES) == set()


def test_only_one_module_can_start_a_model() -> None:
    """
    The others start one program each, which their own code names.
    """
    assert find_started(SCRIPT.parent) == STARTED
    assert find_users(MODULES) == MAY_USE


def test_these_jobs_import_no_other_job_than_the_list_says() -> None:
    assert find_jobs_that_import_too_much(MODULES) == set()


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
    assert "note_files.rules" in read_modules(MODULES)
    assert "note_files.rules" not in find_that_print(MODULES)


def test_every_import_can_be_followed() -> None:
    assert find_that_cannot_be_followed(MODULES) == set()


# The checks themselves, on modules that are wrong


@pytest.mark.parametrize(
    ("find", "module", "code"),
    [
        (find_ring, "git", "from keeper.note_files.rules import find"),
        (find_ring, "errors", "from keeper.note_files.rules import find"),
        (find_ring, "errors", "import keeper.git"),
        (find_ring, "errors", "def late():\n    from keeper.note_files import rules"),
        (find_ring_of_folders, "jobs/notes", "from keeper.talks.two import say"),
        (find_ring_of_folders, "jobs/notes", "def late():\n    from keeper.talks import two"),
        (find_folders_too_deep, "jobs/more/one", ""),
        (find_folders_named_as_a_module, "hooks/one", ""),  # a module that is gone since long
        (find_what_the_command_line_uses_too_much, "commands", "from keeper.settings import load_config"),
        (find_what_the_command_line_uses_too_much, "commands", "from keeper.git import git"),
        (find_what_the_command_line_uses_too_much, "commands", "def late():\n    from keeper import files"),
        (find_without_one_line_about_their_job, "late", "from keeper.git import git"),
        (find_without_one_line_about_their_job, "late", '"""\nOne thing.\nAnd another.\n"""'),
        (find_without_one_line_about_their_job, "jobs/__init__", ""),
        (find_without_one_line_about_their_job, "more/one", ""),  # in a folder without that file
        (find_shared_that_use_a_job, "errors", "from keeper.model_use.cost import count"),
        (find_shared_that_use_a_job, "errors", "from keeper.commands import main"),
        (find_jobs_that_import_too_much, "__init__", "from keeper.note_files.rules import find"),
        (find_jobs_that_import_too_much, "note_files/rules", "import keeper.commands as rest"),
        (find_jobs_that_import_too_much, "privacy/yes", "from keeper.note_files.rules import find"),
        (find_jobs_that_import_too_much, "privacy/yes", "def late():\n    from keeper.model_use import cost"),
        (find_jobs_that_import_too_much, "shell", "from keeper.note_files.rules import find"),
        (find_jobs_that_import_too_much, "shell", "from keeper.git import git"),
        (find_jobs_that_import_too_much, "reviews/pushes", "from keeper.settings import load_config"),
        (find_wrong_users, "note_files/rules", "from keeper.model_use.ask import run_and_wait"),
        (find_wrong_users, "note_files/rules", "from keeper.model_use.ask import ask_model"),
        (find_wrong_users, "note_files/rules", "from keeper.model_use.ask import ask_model as ask"),
        (find_wrong_users, "note_files/rules", "from keeper.model_use import ask\nask.ask_model('claude', '', 1)"),
        (find_wrong_users, "commands", "from keeper.model_use.ask import run_and_wait"),
        (find_jobs_that_import_too_much, "model_use/cost", "from keeper.note_files.rules import find"),
        (find_jobs_that_import_too_much, "privacy/undecided", "from keeper.privacy.sweep import sweep"),
        (find_jobs_that_import_too_much, "handoffs/save_and_give", "from keeper.window import find_shortening_point"),
        (find_jobs_that_import_too_much, "handoffs/reminder", "from keeper.handoffs.save_and_give import name_handoff"),
        (find_jobs_that_import_too_much, "reviews/before_push", "from keeper.privacy.yes import explain_yes"),
        (find_jobs_that_import_too_much, "agent_hooks/handoff", "from keeper.copies.install import install"),
        (find_jobs_that_import_too_much, "commands", "from keeper.privacy.names import read_names"),
        (find_that_start_git, "note_files/rules", "run(['git', 'status'])"),
        (find_that_print, "note_files/rules", "print('too long')"),
        (find_that_print, "note_files/rules", "import sys\nsys.stderr.write('too long')"),
        (find_that_print, "note_files/rules", "from sys import stdout"),
        (find_that_cannot_be_followed, "note_files/rules", "from . import git"),
        (find_that_cannot_be_followed, "note_files/rules", "from .git import git"),
        (find_that_cannot_be_followed, "note_files/rules", "import keeper"),
        (find_that_cannot_be_followed, "note_files/rules", "from keeper import jobs"),
    ],
)
def test_a_border_that_is_crossed_is_found(
    tmp_path: Path, find: Callable[[Path], object], module: str, code: str
) -> None:
    """
    In a chain without a ring: check uses note_files.rules, which uses git, which uses errors.
    """
    right = {
        "__init__": "",
        "errors": "import json",
        "files": "",
        "git": "from keeper.errors import SetupError",
        "model_use/cost": "",
        "window": "",
        "handoffs/save_and_give": "from keeper.git import git",
        "handoffs/fullness": "from keeper.window import find_shortening_point",
        "handoffs/reminder": "from keeper.handoffs.fullness import find_full_session",
        "privacy/yes": "from keeper.git import git",
        "settings": "",
        "privacy/undecided": "",
        "privacy/sweep": "from keeper.privacy.undecided import find_unread",
        "paths": "",
        "shell": "from keeper.paths import join_path",
        "reviews/pushes": "from keeper.shell import Shell",
        "reviews/before_push": "from keeper.reviews.pushes import find_pushes",
        "note_files/rules": "from keeper.git import git",
        "check": "from keeper.note_files.rules import find",
        "agent_hooks/handoff": "from keeper.handoffs.old import explain_clearing_up",
        "handoffs/old": "",
        "commands": "from keeper.check import check\nfrom keeper.git import find_root",
        "late": "",
        "note_files/__init__": "",
        "model_use/__init__": "",
        "handoffs/__init__": "",
        "privacy/__init__": "",
        "reviews/__init__": "",
        "agent_hooks/__init__": "",
        "copies/__init__": "",
        "older_notes/__init__": "",
        "removal/__init__": "",
        "jobs/__init__": "",
        "jobs/notes": "from keeper.note_files.rules import find",
        "talks/__init__": "",
        "talks/one": "from keeper.jobs.notes import find",
        "talks/two": "",
    }
    about = '"""\nIts job.\n"""\n'
    for name, text in right.items():
        write_module(tmp_path / f"{name}.py", about + text)
    assert not find(tmp_path)
    about = "" if module in {"late", "jobs/__init__"} else about
    write_module(tmp_path / f"{module}.py", f"{about}{right.get(module, '')}\n{code}\n")
    assert find(tmp_path)


def write_module(file: Path, code: str) -> None:
    file.parent.mkdir(parents=True, exist_ok=True)
    file.write_text(code, encoding="utf-8")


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
        "__import__('keeper.commands')",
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
