"""
What Git's own hooks say to start home-keeper, now and as earlier versions wrote it.
"""

from __future__ import annotations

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
    f"""#!/bin/sh
# home-keeper
grep -qs "check --push" {HOME}/home_keeper.py || exit 0
python3 {HOME}/home_keeper.py check --push
exit 0
""",
)
