"""
The lines that keep an old handoff script quiet: what they are, where they go in, and how they come out.
"""

from __future__ import annotations

import ast
import re
import warnings

from keeper.agent_hooks.python_script import find_last_name

# They look for the project as home-keeper's own hooks do, and only read its settings: what is in somebody's project
# is never run from here. Whatever goes wrong, the script goes on as before. They leave its standard input alone, take
# no name that it may use, and hold under "set -eu". When they change, the old form has to stay in FORMS, or nobody
# can take it out.
START = "# home-keeper: start. Stay quiet in a project where home-keeper saves the handoff by itself."
UNDO = '# To undo this, delete these lines, up to and with "home-keeper: end".'
END = "# home-keeper: end."
IN_SHELL = f"""{START}
{UNDO}
if (
    at=$(pwd -P)
    while [ "${{at#/}}" != "$at" ] && [ ! -e "$at/.git" ]; do at=${{at%/*}}; done
    main=${{CLAUDE_PROJECT_DIR:-$at}}
    [ -f "$at/.home-keeper/config.json" ] || at=$main
    [ -f "$main/.home-keeper/home_keeper.py" ] &&
        grep -q '"save_by_itself"' "$at/.home-keeper/config.json" &&
        python3 -IS -c 'import json, sys
settings = json.load(open(sys.argv[1], encoding="utf-8"))
saves = settings.get("mode") != "off" and settings["handoff"]["save_by_itself"] is True
sys.exit(0 if saves else 1)' "$at/.home-keeper/config.json"
) </dev/null >/dev/null 2>&1; then
    exit 0
fi
{END}
"""
IN_PYTHON = f"""{START}
{UNDO}
def _home_keeper_saves():
    try:
        import json
        import os
        at = os.getcwd()
        while at != os.path.dirname(at) and not os.path.exists(os.path.join(at, ".git")):
            at = os.path.dirname(at)
        main = os.environ.get("CLAUDE_PROJECT_DIR") or at
        if not os.path.isfile(os.path.join(at, ".home-keeper", "config.json")):
            at = main
        if not os.path.isfile(os.path.join(main, ".home-keeper", "home_keeper.py")):
            return False
        with open(os.path.join(at, ".home-keeper", "config.json"), "rb") as file:
            settings = json.loads(file.read().decode("utf-8"))
        return settings.get("mode") != "off" and settings["handoff"]["save_by_itself"] is True
    except Exception:
        return False
if __name__ == "__main__" and _home_keeper_saves():
    raise SystemExit(0)
{END}
"""
LINES = {"sh": IN_SHELL, "python": IN_PYTHON}
FORMS = tuple(LINES.values())
MARK = re.compile(rb"^# home-keeper: (?:start|end)\.", re.MULTILINE)

BYTE_ORDER_MARK = b"\xef\xbb\xbf"
COMMENT = re.compile(rb"[ \t\f]*(?:#.*)?[\r\n]*")
IN_QUOTES = re.compile(r"'[^'\n]*'")
# The script's own file, as a whole word: "$0" or "${BASH_SOURCE[0]}".
OWN_FILE = re.compile(r"\$(?:0(?!\d)|BASH_SOURCE\b(?!\[)|\{(?:0|BASH_SOURCE(?:\[0\])?)\})")
ONLY_ITS_NAME = re.compile(r"\b(?:dirname|basename|echo|printf)\b[^;|&]*$|[!=]=?\s*\"?$")
COMPARED = re.compile(r"\"?\s*[!=]=?\s")
# The same in Python: what still stands for the whole file, and what asks only for its name, its folder or a neighbour.
STILL_THE_FILE = {"Path", "str", "fspath", "resolve", "absolute", "abspath", "realpath", "normpath", "expanduser"}
NAME_OR_FOLDER = {"name", "stem", "suffix", "parent", "parents", "with_name", "with_suffix"}
GIVES_NAME_OR_FOLDER = {"dirname", "basename", "print"}


def add_lines(content: bytes, language: str) -> tuple[bytes, int] | None:
    """
    The script with those lines in it, and the number of the first of them. Nothing where it isn't sure that they do no
    harm.
    """
    if MARK.search(content) or content.startswith(BYTE_ORDER_MARK) or b"\r" in content.replace(b"\r\n", b"\n"):
        return None
    at = find_place_in_python(content) if language == "python" else find_place_in_shell(content)
    if at is None:
        return None
    lines = content.splitlines(keepends=True)
    before, after = b"".join(lines[:at]), b"".join(lines[at:])
    added = LINES[language].encode()
    changed = before + (added.replace(b"\n", b"\r\n") if b"\r\n" in content else added) + after
    if language == "python" and not is_the_same_besides(content, changed):
        return None
    return changed, at + 1


def remove_lines(content: bytes) -> bytes | None:
    """
    The script without them. Nothing when they aren't in it, or not as they were put in.
    """
    for form in FORMS:
        for added in (form.encode(), form.encode().replace(b"\n", b"\r\n")):
            if content.count(added) == 1:
                rest = content.replace(added, b"")
                return None if MARK.search(rest) else rest
    return None


def has_lines(content: bytes) -> bool:
    """
    Whole or changed.
    """
    return bool(MARK.search(content))


def find_place_in_shell(content: bytes) -> int | None:
    """
    After how many lines: right after "#!", where nothing can be open yet.
    """
    text = content.decode(errors="replace")
    if "\r" in text or reads_itself(text):
        return None
    if not text.startswith("#!"):
        return 0
    return 1 if "\n" in text else None


def reads_itself(text: str) -> bool:
    """
    Whether it does more with its own file than to ask for its name or folder. Some print their first lines as help, or
    have data at a fixed line.
    """
    for line in text.splitlines():
        line = IN_QUOTES.sub("", line)  # noqa: PLW2901 - what awk calls $0 is something else
        for found in OWN_FILE.finditer(line):
            if not ONLY_ITS_NAME.search(line[: found.start()]) and not COMPARED.match(line[found.end() :]):
                return True
    return False


def find_place_in_python(content: bytes) -> int | None:
    """
    After how many lines: after what has to stay first, which is a description and what comes from __future__. Without
    those it is after the comments at the start, because some of them count only there.
    """
    code = parse(content)
    if not code or reads_itself_in_python(code):
        return None
    first = count_first(code)
    if first:
        return code.body[first - 1].end_lineno
    at = 0
    for line in content.splitlines(keepends=True):
        if not COMMENT.fullmatch(line):
            break
        at += 1
    return at


def reads_itself_in_python(code: ast.Module) -> bool:
    above = {child: node for node in ast.walk(code) for child in ast.iter_child_nodes(node)}
    return any(names_its_own_file(node) and not is_only_named(node, above) for node in ast.walk(code))


def names_its_own_file(node: ast.AST) -> bool:
    if isinstance(node, ast.Subscript):
        return ast.unparse(node) in ("sys.argv[0]", "argv[0]")
    return isinstance(node, (ast.Name, ast.Attribute)) and find_last_name(node) == "__file__"


def is_only_named(node: ast.AST, above: dict[ast.AST, ast.AST]) -> bool:
    """
    Follow it outwards, through what is still the whole file. A name that it gets isn't followed, so that counts as
    more.
    """
    while True:
        part, node = node, above[node]
        if isinstance(node, ast.Compare) or (isinstance(node, ast.Attribute) and node.attr in NAME_OR_FOLDER):
            return True
        if isinstance(node, ast.Call) and node.func is not part:
            name = find_last_name(node.func)
            if name in GIVES_NAME_OR_FOLDER:
                return True
            if name not in STILL_THE_FILE:
                return False
        elif isinstance(node, ast.Attribute):
            if node.attr not in STILL_THE_FILE:
                return False
        elif not isinstance(node, (ast.Call, ast.JoinedStr, ast.FormattedValue)):
            return False


def parse(content: bytes) -> ast.Module | None:
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        try:
            # It runs nothing, and unlike ast.parse it also minds where __future__ is.
            compile(content, "script", "exec", dont_inherit=True)
            return ast.parse(content)
        except (SyntaxError, ValueError, RecursionError, MemoryError):
            return None


def count_first(code: ast.Module) -> int:
    first = 1 if ast.get_docstring(code, clean=False) is not None else 0
    while first < len(code.body) and is_from_future(code.body[first]):
        first += 1
    return first


def is_from_future(node: ast.stmt) -> bool:
    return isinstance(node, ast.ImportFrom) and node.module == "__future__"


def is_the_same_besides(content: bytes, changed: bytes) -> bool:
    """
    Whether Python reads the same script in it, and only those lines more.
    """
    before, after = parse(content), parse(changed)
    if not before or not after:
        return False
    first = count_first(before)
    expected = [*before.body[:first], *ast.parse(IN_PYTHON).body, *before.body[first:]]
    return [ast.dump(node) for node in after.body] == [ast.dump(node) for node in expected]
