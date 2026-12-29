"""
Sets a project up: a copy of home-keeper, its first settings and Git's hooks.
"""

from __future__ import annotations

import json
from pathlib import Path

from keeper.errors import SetupError
from keeper.git import find_in_git_folder, find_root, git
from keeper.own_project import is_own_project, refuse_in_own_worktree
from keeper.renew import put_copy
from keeper.settings import (
    CONFIG,
    DEFAULTS,
    HOME,
    LOADED_WITHOUT_A_LINK,
    MODULES,
    OWN_COMMAND,
    STARTER,
    is_review_on,
    load_config,
)

# A project has only the script and not the guide, so this is a page on the web.
SWITCHES_PAGE = "https://github.com/brener-io/home-keeper/blob/main/docs/guide/everything.md#switch-a-part-on-yourself"

# What Git's hooks do first, because Windows often has no python3, or one that only opens a shop. The command follows.
FIND_PYTHON = (
    'for python in python3 python "py -3"; do '
    '$python -c "import sys; sys.exit(sys.version_info < (3, 9))" >/dev/null 2>&1 </dev/null && exec $python'
)
NO_PYTHON = "because home-keeper needs Python 3.9 or newer and found none that works"

# What happens to a commit when there is no Python to check it with: 0 lets it through, because who commits may never
# have chosen home-keeper, and 1 would refuse it. The line that the person reads has to say the same. It asks nothing,
# because often nobody is there to answer a hook.
CODE_WITHOUT_PYTHON = 0
SAY_NOT_CHECKED = (
    f"home-keeper: this commit wasn't checked, {NO_PYTHON}. It goes through. Get Python at https://www.python.org/downloads/."
    " Agents: ask the person whether to install it, and install nothing before a yes."
)
LET_THROUGH = f'echo "{SAY_NOT_CHECKED}" >&2; exit {CODE_WITHOUT_PYTHON}'
# Said once for a commit. The hook for the message comes later, and in a merge it is the only one that Git runs.
LEAVE_IT_TO_THE_NEXT = f'! grep -qs home_keeper.py "${{0%/*}}/commit-msg" || exit {CODE_WITHOUT_PYTHON}'
CHECK_COMMIT = f"{FIND_PYTHON} {HOME}/home_keeper.py check --staged; done"
PRE_COMMIT = f"""#!/bin/sh
# home-keeper
[ -f {HOME}/home_keeper.py ] || exit 0
{CHECK_COMMIT}
{LEAVE_IT_TO_THE_NEXT}
{LET_THROUGH}
"""
# For a hook somebody else wrote. A branch without home-keeper can still commit.
ADD_TO_HOOK = f"[ ! -f {HOME}/home_keeper.py ] || ({CHECK_COMMIT}; {LEAVE_IT_TO_THE_NEXT}; {LET_THROUGH}) || exit 1"
# Git shows the commit message only to this hook. A branch with an older copy of the script, or none, can still commit.
CHECK_MESSAGE = f'{FIND_PYTHON} {HOME}/home_keeper.py check --message "$1"; done'
COMMIT_MSG = f"""#!/bin/sh
# home-keeper
grep -qs -- --message {HOME}/home_keeper.py || exit 0
{CHECK_MESSAGE}
{LET_THROUGH}
"""
ADD_TO_MESSAGE_HOOK = f"! grep -qs -- --message {HOME}/home_keeper.py || ({CHECK_MESSAGE}; {LET_THROUGH}) || exit 1"
# A push never waits for this, and never stops because of it.
SAY_NOT_SEEN = f"home-keeper: this push wasn't looked at, {NO_PYTHON}. It goes on."
LOOK_AT_PUSH = f'({FIND_PYTHON} {HOME}/home_keeper.py check --push; done; echo "{SAY_NOT_SEEN}" >&2)'
PRE_PUSH = f"""#!/bin/sh
# home-keeper
grep -qs "check --push" {HOME}/home_keeper.py || exit 0
{LOOK_AT_PUSH}
exit 0
"""
# Git gives a push hook its input only once, so somebody else's hook keeps it.
ADD_TO_PUSH_HOOK = f'! grep -qs "check --push" {HOME}/home_keeper.py || echo HEAD | {LOOK_AT_PUSH} || :'
# What install wrote before it looked for Python. It puts the new ones in their place, unless somebody changed them.
HOOKS_FROM_BEFORE = (
    f"""#!/bin/sh
# home-keeper
[ -f {HOME}/home_keeper.py ] || exit 0
exec python3 {HOME}/home_keeper.py check --staged
""",
    f"""#!/bin/sh
# home-keeper
grep -qs -- --message {HOME}/home_keeper.py || exit 0
exec python3 {HOME}/home_keeper.py check --message "$1"
""",
)
KEEP_OUT = "Only write down what this project needs. Leave out personal details and other projects, and ask if unsure."


def find_rules(root: Path) -> Path:
    """
    The rules for agents that get the line, or would have.
    """
    return next((root / name for name in LOADED_WITHOUT_A_LINK if (root / name).is_file()), root / "AGENTS.md")


def ask_agents_to_keep_private_things_out(root: Path) -> list[str]:
    rules = find_rules(root)
    if add_keep_out(rules, root):
        return [f"Added a line to {rules}, asking agents to leave out private details. Read it before you commit."]
    return [f"I didn't change {rules.name}. Make sure it has this line:", f"  {KEEP_OUT}"]


def add_keep_out(rules: Path, root: Path) -> bool:
    """
    Add the line, unless it is there already, it doesn't fit the limit or the file isn't this repo's to change.
    """
    if not rules.is_file() or root.resolve() not in rules.resolve().parents:
        return False
    text = rules.read_text(encoding="utf-8", errors="replace")
    end = "\r\n" if b"\r\n" in rules.read_bytes() else "\n"  # as the rest of the file, on every system
    if KEEP_OUT in text or len(f"{text} {KEEP_OUT}".split()) > DEFAULTS["limits"][rules.name]:
        return False
    try:
        with rules.open("a", encoding="utf-8", newline=end) as file:
            file.write(f"\n{KEEP_OUT}\n" if text.endswith("\n") else f"\n\n{KEEP_OUT}\n")
    except OSError:
        return False
    return True


def add_git_hook(root: Path, name: str, command: str, script: str, line: str) -> None:
    path = find_in_git_folder(root, f"hooks/{name}")
    now = path.read_text(encoding="utf-8", errors="replace") if path.exists() else ""
    # With "\r\n" too, because reading turns that into "\n"
    is_older = now in HOOKS_FROM_BEFORE and not is_own_project(root)
    if now and not is_older:
        if f"$python {HOME}/home_keeper.py {command}" in now:
            print(f"The {name} check is already in {path}")
            return
        if f"home_keeper.py {command}" in now:
            print(f"The {name} check is already in {path}, in an older form that needs python3.")
            print("To let it find another Python, put this line in place of the one that has home_keeper.py in it:")
        else:
            print(f"This repo already has a {name} hook, so I left it alone.")
            print(f"Add this line near the top of {path}, above any line that starts with exec:")
        print(f"  {line}")
        return
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(script.encode())  # as it is: sh stops at a "\r"
    path.chmod(0o755)
    print(f"{'Renewed' if is_older else 'Added'} the {name} check: {path}")


def is_left_out_by_git(root: Path, path: str) -> bool:
    try:
        git(root, "check-ignore", "--quiet", "--", path)
    except SetupError:
        return False
    return True


def explain_commit(root: Path) -> list[str]:
    starter, modules = f"{HOME}/{STARTER.name}", f"{HOME}/{MODULES.name}"
    said = [f"Commit both, because one doesn't work without the other: {starter} and the folder {modules}"]
    if is_left_out_by_git(root, f"{modules}/__init__.py") and not is_left_out_by_git(root, starter):
        said.append(f"Git ignores that folder here. Add it with: git add --force {modules}")
    return said


def put_files(root: Path) -> list[str]:
    """
    The part of an install that stays inside this folder: the copy, the first settings and a line in the rules for
    agents. It touches no hook, and gives back what to tell the person.
    """
    is_new, about = put_copy(root)
    said = [f"{about} Settings: {root / CONFIG}"]
    if is_new:
        said += explain_commit(root)
    if not (root / CONFIG).exists():
        (root / CONFIG).write_bytes(f"{json.dumps(DEFAULTS, indent=2)}\n".encode())
        said += ask_agents_to_keep_private_things_out(root)
    return said


def install(folder: str, leaves_hooks: bool) -> int:
    root = find_root(folder)
    refuse_in_own_worktree(root)
    print("\n".join(put_files(root)))
    if leaves_hooks:
        print(
            "No hook was added, in Git or for Claude Code and Codex. Installing again without that option adds Git's."
        )
        return 0
    add_git_hook(root, "pre-commit", "check --staged", PRE_COMMIT, ADD_TO_HOOK)
    add_git_hook(root, "commit-msg", "check --message", COMMIT_MSG, ADD_TO_MESSAGE_HOOK)
    if is_review_on(load_config(root)):
        add_git_hook(root, "pre-push", "check --push", PRE_PUSH, ADD_TO_PUSH_HOOK)
    print(f"For what else can run by itself, see 'Switch a part on yourself' in home-keeper's guide: {SWITCHES_PAGE}")
    hooks = f"{OWN_COMMAND} hooks"
    print(f"Once its switch is on, {hooks} claude --write adds its hooks. For Codex: {hooks} codex --write")
    if not load_config(root)["setup"]["done"]:
        print(f"Agents: this was the first part of home-setup. Fill in {CONFIG} and add the hooks before you reply.")
    return 0
