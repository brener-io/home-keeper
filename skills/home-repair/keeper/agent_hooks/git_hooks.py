"""
What Git's own hooks say to start home-keeper, now and as earlier versions wrote it.
"""

from __future__ import annotations

from typing import NamedTuple

from keeper.settings import HOME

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
# What earlier versions wrote. The first ones started python3, whatever that was. The next ones refused a commit without
# a Python, and their hook for a push is still the one of today.
SAY_REFUSED = f"home-keeper: this commit is refused, {NO_PYTHON}. Install Python, then commit again."
REFUSE = f'echo "{SAY_REFUSED}" >&2; exit 1'
FIRST_PRE_COMMIT = f"""#!/bin/sh
# home-keeper
[ -f {HOME}/home_keeper.py ] || exit 0
exec python3 {HOME}/home_keeper.py check --staged
"""
REFUSING_PRE_COMMIT = f"""#!/bin/sh
# home-keeper
[ -f {HOME}/home_keeper.py ] || exit 0
{CHECK_COMMIT}
{REFUSE}
"""
FIRST_COMMIT_MSG = f"""#!/bin/sh
# home-keeper
grep -qs -- --message {HOME}/home_keeper.py || exit 0
exec python3 {HOME}/home_keeper.py check --message "$1"
"""
REFUSING_COMMIT_MSG = f"""#!/bin/sh
# home-keeper
grep -qs -- --message {HOME}/home_keeper.py || exit 0
{CHECK_MESSAGE}
{REFUSE}
"""
FIRST_PRE_PUSH = f"""#!/bin/sh
# home-keeper
grep -qs "check --push" {HOME}/home_keeper.py || exit 0
python3 {HOME}/home_keeper.py check --push
exit 0
"""


SHELLS = ("sh", "bash", "dash", "ksh", "zsh")  # that understand the line


class GitHook(NamedTuple):
    """
    Every form that it ever had, today's first. A new form goes in front, and the one before stays: projects have it.
    """

    name: str
    command: str
    scripts: tuple[str, ...]  # the whole file, when home-keeper made it
    lines: tuple[str, ...]  # what goes in a hook that somebody else wrote


PRE_COMMIT_HOOK = GitHook(
    "pre-commit",
    "check --staged",
    (PRE_COMMIT, REFUSING_PRE_COMMIT, FIRST_PRE_COMMIT),
    (
        ADD_TO_HOOK,
        f"[ ! -f {HOME}/home_keeper.py ] || ({CHECK_COMMIT}; {REFUSE}) || exit 1",
        f"[ ! -f {HOME}/home_keeper.py ] || python3 {HOME}/home_keeper.py check --staged || exit 1",
        f"python3 {HOME}/home_keeper.py check --staged || exit 1",
    ),
)
COMMIT_MSG_HOOK = GitHook(
    "commit-msg",
    "check --message",
    (COMMIT_MSG, REFUSING_COMMIT_MSG, FIRST_COMMIT_MSG),
    (
        ADD_TO_MESSAGE_HOOK,
        f"! grep -qs -- --message {HOME}/home_keeper.py || ({CHECK_MESSAGE}; {REFUSE}) || exit 1",
        f"! grep -qs -- --message {HOME}/home_keeper.py"
        f' || python3 {HOME}/home_keeper.py check --message "$1" || exit 1',
    ),
)
PRE_PUSH_HOOK = GitHook(
    "pre-push",
    "check --push",
    (PRE_PUSH, FIRST_PRE_PUSH),
    (
        ADD_TO_PUSH_HOOK,
        f'! grep -qs "check --push" {HOME}/home_keeper.py'
        f" || echo HEAD | python3 {HOME}/home_keeper.py check --push || :",
    ),
)
HOOKS = (PRE_COMMIT_HOOK, COMMIT_MSG_HOOK, PRE_PUSH_HOOK)


class WithLine(NamedTuple):
    text: bytes
    said: str
    is_older: bool  # a line of home-keeper was there already
    reason: str  # why it can't be done, or nothing


def put_line_in(text: bytes, hook: GitHook) -> WithLine:
    """
    Somebody else's hook with today's line in it: in place of an older one, or else before anything that can stop the
    hook. Nothing else changes, so that `take_out` gives back the same hook.
    """
    lines = text.splitlines(keepends=True)
    new = hook.lines[0].encode()
    if f"home_keeper.py {hook.command}".encode() in text:
        older = {line.encode() for line in hook.lines[1:]}
        if not any(line.strip() in older for line in lines):
            return WithLine(text, "", True, "somebody changed home-keeper's line in it")
        now = b"".join(line.replace(line.strip(), new) if line.strip() in older else line for line in lines)
        return WithLine(now, f"Renewed the {hook.name} check in the hook that was there", True, "")
    has_first = text.startswith(b"#!")
    words = lines[0][2:].decode(errors="replace").split() if has_first else ["sh"]  # Git starts such a hook with sh
    if b"\0" in text or not any(word.rpartition("/")[2] in SHELLS for word in words):
        return WithLine(text, "", False, "it isn't a shell script")
    at = 1 if has_first else 0
    first = [line if line.endswith(b"\n") else line + b"\n" for line in lines[:at]]
    where = "second" if has_first else "first"
    said = f"Added the {hook.name} check to the hook that was there, as its {where} line"
    return WithLine(b"".join([*first, new + b"\n", *lines[at:]]), said, False, "")


def take_out(text: str) -> str:
    """
    A hook without what home-keeper put in it, which is nothing at all when home-keeper made it.
    """
    if any(text.replace("\r\n", "\n") in hook.scripts for hook in HOOKS):
        return ""
    ours = {line for hook in HOOKS for line in hook.lines}
    return "".join(line for line in text.splitlines(keepends=True) if line.strip() not in ours)
