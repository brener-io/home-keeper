"""
Reads what a Python script does with files, programs and its output, without running it.
"""

from __future__ import annotations

import ast
from collections.abc import Iterable, Iterator
from typing import NamedTuple

from keeper.agent_hooks.script_work import HANDOFF, NETWORK, Part, Seen

# What these do is seen where they are used, or it is nothing that matters here.
KNOWN = {
    *("__future__", "argparse", "ast", "base64", "bisect", "calendar", "collections", "contextlib", "copy", "csv"),
    *(
        "dataclasses",
        "datetime",
        "difflib",
        "enum",
        "errno",
        "fcntl",
        "fnmatch",
        "functools",
        "getpass",
        "glob",
        "hashlib",
    ),
    *("heapq", "html", "io", "itertools", "json", "locale", "math", "operator", "os", "pathlib", "platform", "pprint"),
    *("random", "re", "secrets", "select", "shlex", "shutil", "signal", "stat", "statistics", "string", "subprocess"),
    *("sys", "tempfile", "textwrap", "threading", "time", "tomllib", "traceback", "types", "typing", "unicodedata"),
    *("uuid", "warnings", "zoneinfo", "urllib.parse"),
}
ON_THE_INTERNET = {"urllib", "http", "requests", "httpx", "aiohttp", "socket", "smtplib", "ftplib", "websockets"}
RUNS_ANYTHING = {"exec", "eval", "compile", "__import__", "import_module", "run_path", "run_module"}
STARTS = {"run", "call", "Popen", "check_call", "check_output", "getoutput", "getstatusoutput"}  # of subprocess
STARTS_IN_OS = ("system", "popen", "exec", "spawn", "posix_spawn", "startfile")
ADDS_TO = {"append", "extend", "insert", "add", "update", "appendleft"}
ROUNDS = 6  # enough to follow a value through this many names
LONGEST = 5_000  # letters of what a name stands for

Function = (ast.FunctionDef, ast.AsyncFunctionDef)


class Meaning(NamedTuple):
    """
    What is known of a value: the text that is written in the script, and whether it holds what is in a handoff.
    """

    text: str = ""
    holds_a_handoff: bool = False


NOTHING = Meaning()


def read_python_script(text: str, seen: Seen) -> None:
    try:
        code = ast.parse(text)
        PythonScript(code, seen).read()
    except (SyntaxError, ValueError, RecursionError, MemoryError):
        seen.is_all_read = False


def join(meanings: Iterable[Meaning], between: str = "") -> Meaning:
    meanings = list(meanings)
    text = between.join(one.text for one in meanings if one.text or not between)
    return Meaning(text[:LONGEST], any(one.holds_a_handoff for one in meanings))


def name_whole(node: ast.expr) -> str:
    """
    As in os.path.join. Empty for what is no plain name.
    """
    if isinstance(node, ast.Attribute):
        before = name_whole(node.value)
        return f"{before}.{node.attr}" if before else ""
    return node.id if isinstance(node, ast.Name) else ""


def walk(node: ast.AST, scope: str = "") -> Iterator[tuple[str, ast.AST]]:
    """
    Everything in it, with the name of the function that it is in.
    """
    for child in ast.iter_child_nodes(node):
        yield scope, child
        yield from walk(child, child.name if isinstance(child, Function) else scope)


class PythonScript:
    def __init__(self, code: ast.Module, seen: Seen) -> None:
        self.seen = seen
        self.nodes = list(walk(code))
        self.functions = {node.name: node for _, node in self.nodes if isinstance(node, Function)}
        # All that a name gets anywhere, by the function that it is in and the name. What a function returns is there
        # as "name()".
        self.given: dict[tuple[str, str], list[tuple[str, ast.expr]]] = {}
        self.meanings: dict[tuple[str, str], Meaning] = {}

    def read(self) -> None:
        for scope, node in self.nodes:
            self.follow_values(scope, node)
        for _ in range(ROUNDS):
            self.meanings = {
                name: join([self.find_meaning(scope, value) for scope, value in values], "\n")
                for name, values in self.given.items()
            }
        for scope, node in self.nodes:
            if isinstance(node, (ast.Import, ast.ImportFrom)):
                self.look_at_import(node)
            elif isinstance(node, ast.Call):
                self.look_at_call(scope, node)

    # What each name stands for

    def follow_values(self, scope: str, node: ast.AST) -> None:
        if isinstance(node, ast.Assign):
            for target in node.targets:
                self.give(scope, target, node.value)
        elif isinstance(node, (ast.AnnAssign, ast.AugAssign, ast.NamedExpr)) and node.value:
            self.give(scope, node.target, node.value)
        elif isinstance(node, (ast.For, ast.AsyncFor, ast.comprehension)):
            self.give(scope, node.target, node.iter)
        elif isinstance(node, ast.withitem) and node.optional_vars:
            self.give(scope, node.optional_vars, node.context_expr)
        elif isinstance(node, ast.Return) and node.value:
            self.given.setdefault(("", f"{scope}()"), []).append((scope, node.value))
        elif isinstance(node, ast.Call):
            self.follow_arguments(scope, node)

    def give(self, scope: str, target: ast.expr, value: ast.expr) -> None:
        if isinstance(target, (ast.Tuple, ast.List)):
            for part in target.elts:
                self.give(scope, part, value)
        elif isinstance(target, (ast.Subscript, ast.Starred)):
            self.give(scope, target.value, value)
        elif isinstance(target, ast.Attribute):
            self.given.setdefault(("", f".{target.attr}"), []).append((scope, value))
        elif isinstance(target, ast.Name):
            self.given.setdefault((scope, target.id), []).append((scope, value))

    def follow_arguments(self, scope: str, call: ast.Call) -> None:
        name = find_last_name(call.func)
        if name == "add_argument" and call.args and isinstance(call.args[0], ast.Constant):
            option = str(call.args[0].value).lstrip("-").replace("-", "_")
            usual = [(scope, one.value) for one in call.keywords if one.arg == "default"]
            self.given.setdefault(("", f".{option}"), []).extend(usual)
        if isinstance(call.func, ast.Attribute) and name in ADDS_TO:
            for value in call.args:
                self.give(scope, call.func.value, value)
        function = self.functions.get(name)
        if not function:
            return
        names = [one.arg for one in (*function.args.posonlyargs, *function.args.args)]
        names = names[1:] if names[:1] in (["self"], ["cls"]) else names
        keywords = [(one.arg, one.value) for one in call.keywords if one.arg]
        for parameter, value in (*zip(names, call.args), *keywords):
            self.given.setdefault((name, parameter), []).append((scope, value))

    def find_meaning(self, scope: str, node: ast.AST) -> Meaning:
        if isinstance(node, ast.Constant):
            return Meaning(node.value) if isinstance(node.value, str) else NOTHING
        if isinstance(node, ast.Name):
            return self.meanings.get((scope, node.id)) or self.meanings.get(("", node.id)) or NOTHING
        if isinstance(node, ast.Attribute):
            return join([self.find_meaning(scope, node.value), self.meanings.get(("", f".{node.attr}"), NOTHING)], "\n")
        if isinstance(node, ast.Subscript):
            return join([self.find_meaning(scope, node.value), self.find_key(scope, node.slice)], " ")
        if isinstance(node, ast.Call):
            return self.find_result(scope, node)
        if isinstance(node, ast.BinOp):
            between = "/" if isinstance(node.op, ast.Div) else ""
            return join([self.find_meaning(scope, node.left), self.find_meaning(scope, node.right)], between)
        between = "" if isinstance(node, (ast.JoinedStr, ast.FormattedValue)) else " "
        return join([self.find_meaning(scope, part) for part in ast.iter_child_nodes(node)], between)

    def find_key(self, scope: str, node: ast.AST) -> Meaning:
        """
        The name of a part, as in event["cwd"], says only something when it is about a handoff.
        """
        key = self.find_meaning(scope, node)
        return key if HANDOFF.search(key.text) else NOTHING

    def find_result(self, scope: str, call: ast.Call) -> Meaning:
        name = find_last_name(call.func)
        base = self.find_meaning(scope, call.func.value) if isinstance(call.func, ast.Attribute) else NOTHING
        given = [self.find_meaning(scope, value) for value in (*call.args, *(one.value for one in call.keywords))]
        if name in self.functions:
            return self.meanings.get(("", f"{name}()"), NOTHING)
        if name in ("read_text", "read_bytes"):
            return Meaning(holds_a_handoff=self.is_handoff(base.text))
        if name == "open":
            place, mode = self.find_opened(scope, call)
            return Meaning(place if mode != "r" else "", mode == "r" and self.is_handoff(place))
        if name in ("get", "getenv", "pop") and call.args:
            return join([base, self.find_key(scope, call.args[0]), *given[1:]], " ")
        if name in ("Path", "joinpath") or name_whole(call.func).endswith("path.join"):
            return join([base, *given], "/")
        return join([base, *given], " ")

    def find_opened(self, scope: str, call: ast.Call) -> tuple[str, str]:
        """
        The file that is opened, and "r" to read it, "w" to write it, or nothing when that can't be known.
        """
        values = list(call.args)
        is_method = isinstance(call.func, ast.Attribute) and name_whole(call.func) not in ("io.open", "os.open")
        file = (
            call.func.value if is_method and isinstance(call.func, ast.Attribute) else values.pop(0) if values else None
        )
        place = self.find_meaning(scope, file).text if file else ""
        mode = next((one.value for one in call.keywords if one.arg == "mode"), values[0] if values else None)
        if mode is None:
            return place, "r"
        if not isinstance(mode, ast.Constant) or not isinstance(mode.value, str):
            return place, ""
        return place, "w" if set(mode.value) & set("wax+") else "r"

    def is_handoff(self, places: str) -> bool:
        return any(self.seen.is_handoff(place) for place in places.split("\n"))

    # What it does

    def look_at_import(self, node: ast.Import | ast.ImportFrom) -> None:
        names = [one.name for one in node.names] if isinstance(node, ast.Import) else [node.module or ""]
        for name in names:
            top = name.partition(".")[0]
            if name in KNOWN or top in KNOWN:
                continue
            if name == "urllib" and isinstance(node, ast.ImportFrom) and {one.name for one in node.names} == {"parse"}:
                continue
            if top in ON_THE_INTERNET:
                self.seen.besides.add(NETWORK)
            else:
                self.seen.is_all_read = False

    def look_at_call(self, scope: str, call: ast.Call) -> None:
        name, whole = find_last_name(call.func), name_whole(call.func)
        base = self.find_meaning(scope, call.func.value) if isinstance(call.func, ast.Attribute) else NOTHING
        given = [self.find_meaning(scope, value) for value in call.args]
        first, second = (*given, NOTHING, NOTHING)[:2]
        if name in self.functions:
            return
        if name == "print":
            to = next((one.value for one in call.keywords if one.arg == "file"), None)
            if to is None or name_whole(to).startswith("sys.std"):
                self.add_output(join(given, " "))
        elif whole.startswith("sys.std") and name in ("write", "writelines"):
            self.add_output(first)
        elif whole == "json.dump" and len(call.args) > 1 and name_whole(call.args[1]).startswith("sys.std"):
            self.add_output(first)
        elif name in ("exit", "SystemExit"):
            self.add_output(first)
        elif name in ("write_text", "write_bytes"):
            is_plain = bool(call.args) and isinstance(call.args[0], ast.Constant)
            self.add_files(base.text, first.text if is_plain else None)
        elif name == "open":
            place, mode = self.find_opened(scope, call)
            if mode == "w":
                self.add_files(place)
            self.seen.is_all_read = self.seen.is_all_read and bool(mode)
        elif whole.startswith("shutil.") and name in ("copy", "copy2", "copyfile", "copytree", "move"):
            self.add_moves(first.text, second.text)
        elif whole in ("os.replace", "os.rename", "os.link", "os.symlink"):
            self.add_moves(first.text, second.text)
        elif name in ("rename", "replace") and len(call.args) == 1:  # of a Path. A text needs two for this
            self.add_moves(base.text, first.text)
        elif whole in ("os.remove", "os.unlink", "os.rmdir", "shutil.rmtree"):
            self.add_deleted(first.text)
        elif name in ("unlink", "rmdir"):
            self.add_deleted(base.text)
        elif name in RUNS_ANYTHING and whole != "re.compile":
            self.seen.is_all_read = False
        elif (whole.startswith("subprocess.") or whole == name) and name in STARTS and call.args:
            self.add_program(scope, call.args[0])
        elif whole.startswith("os.") and name.startswith(STARTS_IN_OS):
            self.add_program(scope, call.args[0] if call.args else ast.Constant(""))

    def add_output(self, said: Meaning) -> None:
        self.seen.add_output(said.text, said.holds_a_handoff)

    def add_files(self, places: str, text: str | None = None) -> None:
        for place in places.split("\n"):
            self.seen.add_file(place.strip(), text)

    def add_moves(self, before: str, after: str) -> None:
        for place in after.split("\n"):
            self.seen.add_move(before, place.strip())

    def add_deleted(self, places: str) -> None:
        for place in places.split("\n"):
            self.seen.add_deleted(place.strip())

    def add_program(self, scope: str, command: ast.expr) -> None:
        """
        Start a program, from a list of its words or from one line for a shell.
        """
        values = self.given.get((scope, name_whole(command))) or self.given.get(("", name_whole(command))) or []
        for where, value in values or [(scope, command)]:
            if isinstance(value, (ast.List, ast.Tuple)):
                words = [
                    "python3" if name_whole(word) == "sys.executable" else self.find_meaning(where, word).text
                    for word in value.elts
                ]
                self.seen.add_program(words)
            elif isinstance(value, (ast.Constant, ast.JoinedStr, ast.BinOp)):
                self.seen.parts.append(Part("sh", text=self.find_meaning(where, value).text))
            else:
                self.seen.is_all_read = False


def find_last_name(node: ast.expr) -> str:
    if isinstance(node, ast.Attribute):
        return node.attr
    return node.id if isinstance(node, ast.Name) else ""
