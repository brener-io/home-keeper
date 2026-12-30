"""
Keeps an old handoff script quiet where home-keeper saves, after a yes to that one script, and undoes it again.
"""

from __future__ import annotations

import hashlib
import shlex
from collections.abc import Mapping
from pathlib import Path
from typing import NamedTuple

from keeper.agent import find_settings_folders
from keeper.errors import SetupError
from keeper.hook_work import MOST_OF_A_SCRIPT
from keeper.old_handoff_hooks import OldHook, find_old_hooks, name_tool_at_work, say_how
from keeper.own_file import explain_not_changeable, keep_copy, replace_whole
from keeper.quiet_lines import LINES, add_lines, has_lines, remove_lines
from keeper.settings import OWN_COMMAND
from keeper.wording import join_words

QUIET = f"{OWN_COMMAND} handoff quiet"
# A yes counts for one file as it was shown, so its code has a part for each of the two.
LETTERS_OF_FILE, LETTERS_OF_TEXT = 6, 12


class Change(NamedTuple):
    file: Path  # the real one, when the hook names a link
    before: bytes
    after: bytes
    line: int  # where the new lines begin

    def name(self) -> str:
        """
        The code of a yes to it.
        """
        return f"{name_file(self.file)}-{make_code(self.before + bytes(1) + self.after, LETTERS_OF_TEXT)}"


def show_quiet(root: Path, number: int, environment: Mapping[str, str]) -> int:
    """
    The lines that would go into the script of this old hook, and where. It changes nothing.
    """
    olds, _ = find_old_hooks(root, name_tool_at_work(environment), environment)
    old = next((one for one in olds if one.number == number), None)
    if not old:
        raise SetupError(f"there is no old hook {number}. {OWN_COMMAND} handoff hooks lists them.")
    if is_quiet(old):
        print(f"home-keeper: nothing to do for old hook {number}. {explain_quiet(old, environment)}")
        return 0
    change = plan_change(old, environment)
    if isinstance(change, str):
        return refuse(old, change)
    others = [str(one.number) for one in olds if one.number != number and find_file(one) == change.file]
    print(f"home-keeper: the script of old hook {number} can stay quiet where home-keeper saves. Nothing changed yet.")
    print(f"  - The file: {change.file}")
    if others:
        print(f"  - Old hook {join_words(others)} runs the same script, so this counts there too.")
    if root in change.file.parents:
        print("  - It is in this project, so it changes for everybody who works on it.")
    print(f"  - These lines go in from line {change.line}. All that is in the file now stays as it is:\n")
    print(LINES[old.work.scripts[0].language])
    print("  - With them it stops at once where handoff.save_by_itself is on, in Claude Code and in Codex.")
    print("    Everywhere else, and when home-keeper is taken out of a project, it works as before.")
    print("  - A copy of the file as it is now is put beside it first.")
    print("  - Show the person the file and these lines, and ask about this one script. No other yes covers it.")
    print(f"    After their yes: {QUIET} --apply {change.name()}")
    return 0


def make_quiet(root: Path, code: str, environment: Mapping[str, str]) -> int:
    """
    Puts the lines in that the person said yes to.
    """
    olds, _ = find_old_hooks(root, name_tool_at_work(environment), environment)
    named = [one for one in olds if name_file(find_file(one)) == code.partition("-")[0]]
    if not named:
        raise SetupError(f"nothing was changed: no old hook runs the script that {code} is about. {LOOK_AGAIN}")
    old = named[0]
    if is_quiet(old):
        print(f"home-keeper: nothing to do. {explain_quiet(old, environment)}")
        return 0
    changes = [change for change in (plan_change(one, environment) for one in named) if isinstance(change, Change)]
    if not changes:
        return refuse(old, str(plan_change(old, environment)))
    change = changes[0]
    if change.name() != code:
        return refuse(old, "somebody changed it since these lines were shown", LOOK_AGAIN)
    try:
        copy = keep_copy(change.file, change.before)
        replace_whole(change.file, change.before, change.after)
    except OSError as problem:
        raise SetupError(f"nothing was changed in {change.file}: {problem.strerror}.") from None
    print(f"home-keeper: {change.file} now stays quiet in a project where home-keeper saves.")
    print(f"  - The file as it was: {copy}")
    print(f"  - To undo it: {name_undo(change.file)}")
    return 0


def undo_quiet(named: str) -> int:
    """
    Takes the lines out again. What the person changed in the script since then stays.
    """
    file = Path(named).expanduser().resolve()
    try:
        before = file.read_bytes()
        after = remove_lines(before)
        if after is None:
            wrong = "the lines of home-keeper in it were changed, so take them out by hand"
            raise SetupError(f"nothing was changed in {file}: {wrong if has_lines(before) else NOT_IN_IT}.")
        wrong = explain_not_changeable(file)
        if wrong:
            raise SetupError(f"nothing was changed in {file}: {wrong}.")
        replace_whole(file, before, after)
    except OSError as problem:
        raise SetupError(f"nothing was changed in {file}: {problem.strerror}.") from None
    print(f"home-keeper: {file} works as before again, in every project. The copy beside it stays.")
    return 0


LOOK_AGAIN = f"{OWN_COMMAND} handoff hooks lists what is there now."
NOT_IN_IT = "it has no lines of home-keeper in it"


def plan_change(old: OldHook, environment: Mapping[str, str]) -> Change | str:
    """
    What would change in its script, or why nothing can. If in doubt, nothing can.
    """
    work = old.work
    if old.hook.plugin:
        return "a plugin brought it, and its next update would undo a change"
    if not work.scripts:
        return "it runs a command, and no script file that can be read here"
    if not all(script.language for script in work.scripts):
        return "its script is in a language that home-keeper doesn't know"
    if work.besides:
        return f"it also {join_words(sorted(work.besides))}, and that would stop too"
    if not work.is_all_read:
        return "a part of it can't be read from here, so it may do more"
    if not work.does:
        return "nobody can tell what it does"
    if not work.is_one_start:
        return "it does more than start that one script"
    file = find_file(old)
    if any(folder.resolve() / "plugins" in file.parents for folder in find_settings_folders(environment)):
        return "its script belongs to a plugin, and the next update would undo a change"
    wrong = explain_not_changeable(file)
    if wrong:
        return f"its script stays as it is: {wrong}"
    before = file.read_bytes()
    if has_lines(before):
        return "its script has lines of home-keeper that somebody changed"
    languages = {script.language for script in work.scripts if script.file.resolve() == file}
    added = add_lines(before, *languages) if len(languages) == 1 and len(before) <= MOST_OF_A_SCRIPT else None
    if not added:
        return "it isn't sure where in its script the lines can go without harm"
    after, line = added
    return Change(file, before, after, line)


def explain_quiet(old: OldHook, environment: Mapping[str, str]) -> str:
    """
    For the list of old hooks: that its script is quiet here, or can be.
    """
    if is_quiet(old):
        return f"Its script is quiet where home-keeper saves the handoff. To undo that: {name_undo(find_file(old))}"
    if isinstance(plan_change(old, environment), str):
        return ""
    return f"It can stay quiet where home-keeper saves, and work elsewhere. To see how: {QUIET} {old.number}"


def refuse(old: OldHook, why: str, more: str = "") -> int:
    hook = old.hook
    print(f"home-keeper: nothing was changed for old hook {old.number}, in {hook.file} on {hook.event}: {why}.")
    print(f"  - To switch it off, {say_how(old)}.")
    if more:
        print(f"  - {more}")
    return 1


def is_quiet(old: OldHook) -> bool:
    return bool(old.work.scripts) and old.work.scripts[0].is_quiet


def find_file(old: OldHook) -> Path:
    """
    The script that the hook itself starts. With the lines in that one, those that it starts don't run either.
    """
    return old.work.scripts[0].file.resolve() if old.work.scripts else Path()


def name_file(file: Path) -> str:
    return make_code(str(file).encode(errors="surrogateescape"), LETTERS_OF_FILE)


def make_code(content: bytes, letters: int) -> str:
    return hashlib.sha256(content).hexdigest()[:letters]


def name_undo(file: Path) -> str:
    return f"{QUIET} --undo {shlex.quote(str(file))}"
