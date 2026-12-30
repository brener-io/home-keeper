"""
An old handoff script that stays quiet where home-keeper saves the handoff, and works as before everywhere else. Each
script here is made up, and is really run.
"""

from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
import sys
from collections.abc import Callable, Iterator
from pathlib import Path

import pytest
from conftest import SCRIPT, Repo
from programs import NEEDS_LINKS, NEEDS_READ_ONLY, WINDOWS
from talks import Talk
from test_hooks import KEY, Person, name_hooks
from windows import SESSION_OF_A_COMMAND, add_worktree

SAVES_IN_SHELL = f"""#!/bin/bash
TOKEN={KEY}
set -euo pipefail
mkdir -p "$HOME/handoffs"
text=$(cat)
printf '%s' "Handoff: $text" > "$HOME/handoffs/newest.md"
echo "Handoff saved."
"""
SAVES_IN_PYTHON = f'''#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Keeps a handoff.
"""
from __future__ import annotations

import sys
from pathlib import Path

TOKEN = "{KEY}"
text: str | None = sys.stdin.read()
file = Path.home() / "handoffs" / "newest.md"
file.parent.mkdir(exist_ok=True)
file.write_text("Handoff: " + text)
print("Handoff saved.")
'''
SCRIPTS = {"keep.sh": SAVES_IN_SHELL, "keep.py": SAVES_IN_PYTHON}
WITHOUT_FIRST_LINE = """cat > "$HOME/handoff.md" <<EOF
# Handoff
#!/bin/sh
EOF
"""
COMMENTS = "# /// script\n# dependencies = []\n# ///\n"
PLAIN_PYTHON = 'from pathlib import Path\n(Path.home() / "handoff.md").write_text("# Handoff")\n'
WORKS = ("Handoff saved.\n", "Handoff: We paint the door.")
QUIET = ("", "")
RUN_WITH = """import os, runpy, sys, tempfile
{stand_in}
sys.argv = sys.argv[1:]
runpy.run_path(sys.argv[0], run_name="__main__")
"""
AS_SOMEBODY_ELSE = "me = os.getuid()\nos.getuid = lambda: me + 1"
CHANGED_MEANWHILE = """
make = tempfile.mkstemp
def make_while_somebody_writes(*args, **more):
    with open({file!r}, "a", newline="") as script:
        script.write("echo more\\n")
    return make(*args, **more)
tempfile.mkstemp = make_while_somebody_writes
"""


def read_code_of_a_yes(said: str) -> str:
    code = re.search(r"handoff quiet --apply (\S+)", said)
    assert code, said
    return code[1]


class Owner(Person):
    """
    Somebody with an old handoff script of their own, in a project where home-keeper saves the handoff.
    """

    def __init__(self, repo: Repo) -> None:
        super().__init__(repo, "claude")
        done = repo.keeper("install", ".")
        assert done.returncode == 0, done.stderr
        repo.configure(handoff={"save_by_itself": True})

    def write_script(self, name: str, text: str | bytes) -> Path:
        file = self.home / "bin" / name
        file.parent.mkdir(exist_ok=True)
        file.write_bytes(text if isinstance(text, bytes) else text.encode())
        file.chmod(0o750)
        return file

    def add_script(self, name: str, text: str | bytes, command: str = "{file}") -> Path:
        file = self.write_script(name, text)
        command = command.replace("{file}", f'"{file.as_posix()}"')
        self.add(self.own / "settings.json", name_hooks("PreCompact", command=command))
        return file

    def ask(self, *args: str) -> subprocess.CompletedProcess[str]:
        done = self.window.handoff("quiet", *args)
        assert KEY not in done.stdout + done.stderr
        return done

    def show(self, number: int = 1) -> str:
        done = self.ask(str(number))
        assert (done.returncode, done.stderr) == (0, ""), done.stdout
        return done.stdout

    def agree(self, said: str) -> subprocess.CompletedProcess[str]:
        """
        What is run after a yes to that.
        """
        return self.ask("--apply", read_code_of_a_yes(said))

    def ask_with(self, stand_in: str, *args: str) -> subprocess.CompletedProcess[str]:
        """
        The same script, where something is different that a test can't really bring about.
        """
        code = RUN_WITH.format(stand_in=stand_in)
        words = (sys.executable, "-c", code, str(SCRIPT), "handoff", "quiet", *args)
        env = {SESSION_OF_A_COMMAND[self.window.tool]: self.window.session, "TMPDIR": str(self.home)}
        return self.window.run(*words, env=env, folder=self.window.place)

    def make_quiet(self) -> str:
        done = self.agree(self.show())
        assert (done.returncode, done.stderr) == (0, ""), done.stdout
        return done.stdout

    def undo(self, file: Path) -> subprocess.CompletedProcess[str]:
        return self.ask("--undo", str(file))

    def run_script(self, file: Path, folder: Path, **more: str) -> tuple[str, str]:
        """
        As the tool runs a hook. Returns what it said, and the handoff that it left.
        """
        newest = self.home / "handoffs/newest.md"
        newest.unlink(missing_ok=True)
        done = subprocess.run(
            [str(file)],
            cwd=folder,
            env={**self.repo.env, **more},
            input="We paint the door.",
            capture_output=True,
            text=True,
            check=False,
        )
        assert (done.returncode, done.stderr) == (0, "")
        return done.stdout, newest.read_text(encoding="utf-8") if newest.exists() else ""


@pytest.fixture
def owner(repo: Repo) -> Iterator[Owner]:
    person = Owner(repo)
    yield person
    person.window.close()


@pytest.fixture
def elsewhere(tmp_path: Path) -> Path:
    """
    A project of the same person without home-keeper.
    """
    folder = tmp_path / "elsewhere"
    folder.mkdir()
    subprocess.run(["git", "init", "-q", str(folder)], check=True)
    return folder


runs_scripts = pytest.mark.skipif(WINDOWS, reason="No script runs by its first line here: unproven that one is quiet")


# Whether it is quiet.


@runs_scripts
@pytest.mark.parametrize("name", SCRIPTS)
def test_it_is_quiet_where_home_keeper_saves_and_works_elsewhere(
    owner: Owner, elsewhere: Path, tmp_path: Path, name: str
) -> None:
    file = owner.add_script(name, SCRIPTS[name])
    assert owner.run_script(file, owner.repo.path) == WORKS
    owner.make_quiet()
    inside = owner.repo.path / "docs/old"
    inside.mkdir(parents=True)
    assert owner.run_script(file, owner.repo.path) == QUIET
    assert owner.run_script(file, inside) == QUIET
    assert owner.run_script(file, elsewhere) == WORKS
    assert owner.run_script(file, tmp_path) == WORKS  # in no project at all
    # As home-keeper's own hooks do, when the agent is in a folder outside the project.
    assert owner.run_script(file, elsewhere, CLAUDE_PROJECT_DIR=str(owner.repo.path)) == QUIET


@runs_scripts
@pytest.mark.parametrize("name", SCRIPTS)
def test_it_goes_by_the_settings_of_a_worktree(owner: Owner, name: str) -> None:
    file = owner.add_script(name, SCRIPTS[name])
    owner.make_quiet()
    owner.repo.git("add", "-A")
    owner.repo.commit()
    worktree = add_worktree(owner.repo)
    assert owner.run_script(file, worktree) == QUIET
    owner.repo.at(worktree).configure(handoff={"save_by_itself": False})
    assert owner.run_script(file, worktree) == WORKS
    assert owner.run_script(file, owner.repo.path) == QUIET


def switch_off_saving(repo: Repo) -> None:
    repo.configure(handoff={"save_by_itself": False})


def switch_off_all(repo: Repo) -> None:
    repo.configure(mode="off", handoff={"save_by_itself": True})


def break_the_settings(repo: Repo) -> None:
    repo.write(".home-keeper/config.json", '{"handoff": {"save_by_itself": true}, ')


def take_out_home_keeper(repo: Repo) -> None:
    done = repo.keeper("uninstall", "--apply", "--lose-changes")
    assert done.returncode == 0, done.stderr


def leave_only_the_settings(repo: Repo) -> None:
    (repo.path / ".home-keeper/home_keeper.py").unlink()


@runs_scripts
@pytest.mark.parametrize("name", SCRIPTS)
@pytest.mark.parametrize(
    "change", [switch_off_saving, switch_off_all, break_the_settings, take_out_home_keeper, leave_only_the_settings]
)
def test_it_works_again_as_soon_as_home_keeper_does_not_save(
    owner: Owner, name: str, change: Callable[[Repo], None]
) -> None:
    file = owner.add_script(name, SCRIPTS[name])
    owner.make_quiet()
    assert owner.run_script(file, owner.repo.path) == QUIET
    change(owner.repo)
    assert owner.run_script(file, owner.repo.path) == WORKS


@runs_scripts
def test_a_shell_script_works_as_before_without_python(owner: Owner, tmp_path: Path) -> None:
    file = owner.add_script("keep.sh", SAVES_IN_SHELL)
    owner.make_quiet()
    programs = tmp_path / "few programs"
    programs.mkdir()
    for name in ("cat", "mkdir", "grep"):
        found = shutil.which(name)
        assert found
        (programs / name).symlink_to(found)
    assert owner.run_script(file, owner.repo.path, PATH=str(programs)) == WORKS


@runs_scripts
@pytest.mark.parametrize("shell", ["sh", "bash", "dash", "ksh", "zsh"])
def test_the_lines_hold_in_each_shell(owner: Owner, elsewhere: Path, shell: str) -> None:
    program = shutil.which(shell)
    if not program:
        pytest.skip(f"No {shell} here: unproven that the lines hold in it")
    text = SAVES_IN_SHELL.replace("#!/bin/bash", f"#!{program}").replace("set -euo pipefail", "set -eu")
    file = owner.add_script("keep", text)
    owner.make_quiet()
    assert owner.run_script(file, owner.repo.path) == QUIET
    assert owner.run_script(file, elsewhere) == WORKS


@runs_scripts
def test_nothing_of_the_project_is_run(owner: Owner) -> None:
    """
    A project can hold a json.py of its own, and the script runs in its folder.
    """
    file = owner.add_script("keep.sh", SAVES_IN_SHELL)
    owner.make_quiet()
    owner.repo.write("json.py", "from pathlib import Path\nPath('ran').touch()\n")
    assert owner.run_script(file, owner.repo.path) == QUIET
    assert not (owner.repo.path / "ran").exists()


def test_a_program_that_only_borrows_from_the_script_goes_on(owner: Owner) -> None:
    owner.add_script("keep.py", SAVES_IN_PYTHON)
    owner.make_quiet()
    borrow = "import sys; sys.path.insert(0, sys.argv[1]); import keep; print('went on')"
    done = owner.repo.run("python3", "-c", borrow, str(owner.home / "bin"), stdin="")
    assert done.stdout.splitlines() == ["Handoff saved.", "went on"], done.stderr


# What the person sees, and says yes to.


@pytest.mark.parametrize(("name", "line"), [("keep.sh", 2), ("keep.py", 7)])
def test_the_file_and_the_lines_are_shown_and_nothing_changes(owner: Owner, name: str, line: int) -> None:
    file = owner.add_script(name, SCRIPTS[name])
    said = owner.show()
    assert f"The file: {file.resolve()}" in said
    assert f"from line {line}." in said
    assert "ask about this one script" in said
    assert os.listdir(file.parent) == [name]
    assert file.read_text(encoding="utf-8") == SCRIPTS[name]
    owner.agree(said)
    old, new = SCRIPTS[name].splitlines(), file.read_text(encoding="utf-8").splitlines()
    added = new[line - 1 : line - 1 + len(new) - len(old)]
    assert new[: line - 1] + new[line - 1 + len(added) :] == old
    assert "\n".join(added) in said


def test_a_yes_counts_for_the_script_as_it_was_shown(owner: Owner) -> None:
    file = owner.add_script("keep.sh", SAVES_IN_SHELL)
    said = owner.show()
    changed = SAVES_IN_SHELL + "echo more\n"
    file.write_text(changed, encoding="utf-8")
    done = owner.agree(said)
    assert (done.returncode, done.stdout) == (2, "")
    assert "somebody changed it since these lines were shown" in done.stderr
    assert "To switch it off, take this hook out of that file." in done.stderr
    assert file.read_text(encoding="utf-8") == changed
    assert os.listdir(file.parent) == ["keep.sh"]


def test_a_yes_to_a_script_that_can_no_longer_stay_quiet_changes_nothing(owner: Owner) -> None:
    file = owner.add_script("keep.sh", SAVES_IN_SHELL)
    said = owner.show()
    changed = SAVES_IN_SHELL + "npm test\n"
    file.write_text(changed, encoding="utf-8")
    done = owner.agree(said)
    assert (done.returncode, done.stdout) == (2, "")
    assert "nothing was changed for old hook 1" in done.stderr
    assert "and that would stop too" in done.stderr
    assert file.read_text(encoding="utf-8") == changed


NOTHING_IS_SAVED = "With them, nothing is saved at all where home-keeper can't save"
NO_POINT = "That is so in this session: nobody can say where it gets shortened."
NO_SKILL = "That is so here: the skill home-handoff isn't there."


def test_it_says_when_neither_of_the_two_would_save(owner: Owner) -> None:
    owner.add_script("keep.sh", SAVES_IN_SHELL)
    said = owner.show()
    assert all(line in said for line in (NOTHING_IS_SAVED, NO_POINT, NO_SKILL))
    owner.repo.write(".agents/skills/home-handoff/SKILL.md", "Make it safe to clear.\n")
    said = owner.show()
    assert NO_POINT in said
    assert NO_SKILL not in said
    owner.repo.configure(handoff={"save_by_itself": True, "shortened_at": 200_000})
    said = owner.show()
    assert NOTHING_IS_SAVED in said  # another session can be in Codex, or have another model
    assert NO_POINT not in said


def test_the_record_of_the_session_says_whether_the_point_is_known(owner: Owner) -> None:
    owner.add_script("keep.sh", SAVES_IN_SHELL)
    talk = Talk(owner.repo)
    talk.record = owner.own / "projects/-shed/s1.jsonl"
    talk.record.parent.mkdir(parents=True)
    talk.answer(20_000)
    assert NO_POINT not in owner.show()
    talk.answer(20_000, model="claude-opus-4-6")
    assert NO_POINT in owner.show()
    talk.window.close()


def test_a_yes_counts_for_one_script(owner: Owner) -> None:
    first, second = owner.write_script("keep.sh", SAVES_IN_SHELL), owner.write_script("other.sh", SAVES_IN_SHELL)
    hooks = {
        **name_hooks("PreCompact", command=f'"{first.as_posix()}"'),
        **name_hooks("SessionEnd", command=f'"{second.as_posix()}"'),
    }
    owner.add(owner.own / "settings.json", hooks)
    said = owner.show(1)
    # The numbers move when a hook goes, and the yes is still about the same script.
    owner.add(owner.own / "settings.json", name_hooks("SessionEnd", command=f'"{second.as_posix()}"'))
    done = owner.agree(said)
    assert done.returncode == 2
    assert "nothing was changed: no old hook runs the script" in done.stderr
    owner.add(owner.own / "settings.json", hooks)
    assert owner.agree(said).returncode == 0
    assert first.read_text(encoding="utf-8") != SAVES_IN_SHELL
    assert second.read_text(encoding="utf-8") == SAVES_IN_SHELL


def test_a_number_that_is_not_in_the_list(owner: Owner) -> None:
    done = owner.ask("4")
    assert (done.returncode, done.stdout) == (2, "")
    assert "there is no old hook 4" in done.stderr


def test_two_hooks_with_the_same_script(owner: Owner) -> None:
    file = owner.write_script("keep.sh", SAVES_IN_SHELL)
    owner.add(owner.own / "settings.json", name_hooks("PreCompact", "SessionEnd", command=f'"{file.as_posix()}"'))
    said = owner.show(1)
    assert "Old hook 2 runs the same script, so this counts there too." in said
    owner.agree(said)
    assert "nothing to do for old hook 2. Its script is quiet" in owner.show(2)


def test_the_script_that_the_hook_names_gets_the_lines(owner: Owner) -> None:
    """
    It starts the other one, so both are quiet.
    """
    other = owner.write_script("other.py", PLAIN_PYTHON)
    file = owner.add_script("keep.sh", f'#!/bin/sh\npython3 "{other.as_posix()}"\n')
    owner.make_quiet()
    assert "home-keeper: start" in file.read_text(encoding="utf-8")
    assert other.read_text(encoding="utf-8") == PLAIN_PYTHON


def test_a_script_in_the_project_is_everybodys(owner: Owner) -> None:
    owner.repo.write("tools/keep.sh", SAVES_IN_SHELL)
    owner.add(owner.own / "settings.json", name_hooks("PreCompact", command="sh tools/keep.sh"))
    assert "it changes for everybody who works on it" in owner.show()


def test_the_list_of_old_hooks_says_it(owner: Owner) -> None:
    owner.add_script("keep.sh", SAVES_IN_SHELL)
    before = owner.look().stdout
    assert "It saves one." in before
    assert "To see how: python3 .home-keeper/home_keeper.py handoff quiet 1" in before
    owner.make_quiet()
    after = owner.look().stdout
    assert "It saves one." in after
    assert "Its script is quiet where home-keeper saves the handoff." in after
    assert "handoff quiet --undo " in after


# What happens to the file.


@pytest.mark.parametrize(
    ("name", "content", "first"),
    [
        ("keep.sh", SAVES_IN_SHELL.encode(), b"#!/bin/bash\n# home-keeper"),
        ("keep.sh", WITHOUT_FIRST_LINE.encode(), b"# home-keeper"),
        ("keep.py", SAVES_IN_PYTHON.encode(), SAVES_IN_PYTHON.partition("\nimport")[0].encode() + b"# home-keeper"),
        ("keep.py", (COMMENTS + PLAIN_PYTHON).encode(), COMMENTS.encode() + b"# home-keeper"),
        ("keep.py", SAVES_IN_PYTHON.replace("\n", "\r\n").encode(), b"#!/usr/bin/env python3\r\n"),
        ("keep.py", SAVES_IN_PYTHON.rstrip("\n").encode(), b"#!/usr/bin/env python3\n"),
    ],
    ids=["shell", "heredoc", "future", "comments", "windows", "no-end"],
)
def test_the_rest_of_the_file_stays_and_comes_back(owner: Owner, name: str, content: bytes, first: bytes) -> None:
    program = "sh" if name == "keep.sh" else "python3"
    file = owner.add_script(name, content, f"{program} {{file}}")
    owner.make_quiet()
    changed = file.read_bytes()
    assert changed.startswith(first)
    assert changed != content
    assert changed.count(b"\r\n") in (0, changed.count(b"\n"))
    if name == "keep.py":
        compile(changed, name, "exec")
    done = owner.undo(file)
    assert (done.returncode, done.stderr) == (0, "")
    assert file.read_bytes() == content


def test_a_copy_is_kept_and_none_is_lost(owner: Owner) -> None:
    file = owner.add_script("keep.sh", SAVES_IN_SHELL)
    copy = file.with_name("keep.sh.before-home-keeper")
    assert str(copy.resolve()) in owner.make_quiet()
    assert copy.read_text(encoding="utf-8") == SAVES_IN_SHELL
    owner.undo(file)
    owner.make_quiet()  # the same text needs no second copy
    owner.undo(file)
    newer = SAVES_IN_SHELL + "echo more\n"
    file.write_text(newer, encoding="utf-8")
    owner.make_quiet()
    assert copy.read_text(encoding="utf-8") == SAVES_IN_SHELL
    assert copy.with_name(f"{copy.name}-2").read_text(encoding="utf-8") == newer
    assert sorted(os.listdir(file.parent)) == ["keep.sh", copy.name, f"{copy.name}-2"]


@NEEDS_LINKS
def test_a_link_stays_a_link_and_the_rights_stay(owner: Owner) -> None:
    file = owner.write_script("real.sh", SAVES_IN_SHELL)
    link = owner.home / "keep.sh"
    link.symlink_to(file)
    owner.add(owner.own / "settings.json", name_hooks("PreCompact", command=f'"{link.as_posix()}"'))
    before = file.stat().st_mode
    assert f"The file: {file.resolve()}" in owner.show()
    owner.make_quiet()
    assert link.is_symlink()
    assert "home-keeper: start" in file.read_text(encoding="utf-8")
    assert file.stat().st_mode == before
    assert owner.undo(link).returncode == 0
    assert link.is_symlink()
    assert file.stat().st_mode == before
    assert file.read_text(encoding="utf-8") == SAVES_IN_SHELL


@NEEDS_READ_ONLY
@pytest.mark.skipif(WINDOWS, reason="A folder can't be closed to writing here: unproven what happens then")
def test_a_folder_that_takes_nothing_new(owner: Owner) -> None:
    file = owner.add_script("keep.sh", SAVES_IN_SHELL)
    said = owner.show()
    file.parent.chmod(0o555)
    try:
        done = owner.agree(said)
    finally:
        file.parent.chmod(0o755)
    assert (done.returncode, done.stdout) == (2, "")
    assert "nothing was changed in" in done.stderr
    assert os.listdir(file.parent) == ["keep.sh"]
    assert file.read_text(encoding="utf-8") == SAVES_IN_SHELL


# The way back.


def test_undo_keeps_what_the_person_changed_since(owner: Owner) -> None:
    file = owner.add_script("keep.sh", SAVES_IN_SHELL)
    owner.make_quiet()
    file.write_text(file.read_text(encoding="utf-8") + "echo more\n", encoding="utf-8")
    assert owner.undo(file).returncode == 0
    assert file.read_text(encoding="utf-8") == SAVES_IN_SHELL + "echo more\n"


def test_undo_leaves_lines_alone_that_somebody_changed(owner: Owner) -> None:
    file = owner.add_script("keep.sh", SAVES_IN_SHELL)
    owner.make_quiet()
    changed = file.read_text(encoding="utf-8").replace("exit 0", "exit 3")
    file.write_text(changed, encoding="utf-8")
    done = owner.undo(file)
    assert (done.returncode, done.stdout) == (2, "")
    assert "were changed, so take them out by hand" in done.stderr
    assert file.read_text(encoding="utf-8") == changed


@pytest.mark.parametrize(("name", "why"), [("keep.sh", "has no lines of home-keeper"), ("gone.sh", "No such file")])
def test_undo_of_a_script_without_the_lines(owner: Owner, name: str, why: str) -> None:
    file = owner.add_script("keep.sh", SAVES_IN_SHELL)
    done = owner.undo(file.with_name(name))
    assert (done.returncode, done.stdout) == (2, "")
    assert why in done.stderr
    assert file.read_text(encoding="utf-8") == SAVES_IN_SHELL


# What isn't changed.

SAME_LINE = '"""Keeps"""; from pathlib import Path\nPath("handoff.md").write_text("# Handoff")\n'
READS_ITSELF = (  # some take a text from a fixed line
    "title = Path(__file__).read_text().splitlines()[1]",
    "import os; title = open(os.path.abspath(__file__)).readlines()[1]",
    "import sys; title = open(sys.argv[0]).readlines()[1]",
    "here = __file__; title = open(here).readlines()[1]",
)
ASKS_FOR_ITS_NAME = """import os
import sys
print(f"{Path(__file__).name}: saved")
folder = Path(__file__).resolve().parent
same = os.path.dirname(os.path.abspath(__file__))
print(os.path.basename(sys.argv[0]), __file__)
if sys.argv[0] == "keep.py":
    print(folder, same)
"""


@pytest.mark.parametrize(
    ("name", "text", "command", "why"),
    [
        ("keep.sh", SAVES_IN_SHELL, 'echo "# Handoff" > ~/handoff.md', "no script file"),
        ("keep.pl", f"#!/usr/bin/perl\n# {SAVES_IN_SHELL}", "{file}", "a language that home-keeper doesn't know"),
        ("keep.sh", f"{SAVES_IN_SHELL}git push\n", "{file}", "that would stop too"),
        ("keep.sh", f'{SAVES_IN_SHELL}. "$HOME/bin/more.sh"\n', "{file}", "can't be read from here"),
        ("keep.sh", SAVES_IN_SHELL, "{file}; {file} again", "more than start that one script"),
        ("keep.sh", SAVES_IN_SHELL, "{file}; echo '# Handoff' > ~/handoff.md", "more than start that one script"),
        ("keep.sh", f'{SAVES_IN_SHELL}sed -n 2,3p "$0"\n', "{file}", "isn't sure where in its script"),
        ("keep.sh", SAVES_IN_SHELL.replace("\n", "\r\n"), "sh {file}", "isn't sure where in its script"),
        ("keep.py", SAME_LINE, "python3 {file}", "isn't sure where in its script"),
        *[
            ("keep.py", f"{PLAIN_PYTHON}{line}\n", "python3 {file}", "isn't sure where in its script")
            for line in READS_ITSELF
        ],
    ],
    ids=[
        *("command", "language", "more-work", "unseen", "two", "own-work", "reads-itself", "line-ends", "same-line"),
        *READS_ITSELF,
    ],
)
def test_nothing_is_changed_when_it_is_not_sure(owner: Owner, name: str, text: str, command: str, why: str) -> None:
    file = owner.add_script(name, text, command)
    done = owner.ask("1")
    assert (done.returncode, done.stderr) == (1, "")
    assert why in done.stdout
    assert "To switch it off, take this hook out of that file." in done.stdout
    assert "--apply" not in done.stdout
    assert "handoff quiet" not in owner.look().stdout
    assert file.read_bytes() == text.encode()
    assert os.listdir(file.parent) == [name]


def test_a_python_script_that_only_asks_for_its_own_name_or_folder_can_stay_quiet(owner: Owner) -> None:
    owner.add_script("keep.py", PLAIN_PYTHON + ASKS_FOR_ITS_NAME, "python3 {file}")
    assert "can stay quiet where home-keeper saves" in owner.show()


def test_a_plugins_script_is_not_changed(owner: Owner) -> None:
    folder = owner.own / "plugins/cache/shed/memory/1.0"
    (folder / "hooks").mkdir(parents=True)
    script = folder / "keep.sh"
    script.write_bytes(SAVES_IN_SHELL.encode())
    hooks = {"hooks": name_hooks("PreCompact", command='sh "${CLAUDE_PLUGIN_ROOT}/keep.sh"')}
    (folder / "hooks/hooks.json").write_text(json.dumps(hooks), encoding="utf-8")
    owner.add(owner.own / "settings.json", {}, enabledPlugins={"memory@shed": True})
    done = owner.ask("1")
    assert done.returncode == 1
    assert "a plugin brought it" in done.stdout
    assert "switch off the plugin memory" in done.stdout
    # The same script, named by a hook of the person's own.
    owner.add(owner.own / "settings.json", name_hooks("PreCompact", command=f'sh "{script.as_posix()}"'))
    done = owner.ask("1")
    assert done.returncode == 1
    assert "belongs to a plugin" in done.stdout
    assert script.read_bytes() == SAVES_IN_SHELL.encode()


@NEEDS_LINKS
def test_a_file_with_two_names_is_not_changed(owner: Owner) -> None:
    file = owner.add_script("keep.sh", SAVES_IN_SHELL)
    os.link(file, file.with_name("same.sh"))
    done = owner.ask("1")
    assert done.returncode == 1
    assert "it has a second name somewhere" in done.stdout
    assert file.read_text(encoding="utf-8") == SAVES_IN_SHELL


@pytest.mark.skipif(WINDOWS, reason="A file doesn't say whose it is here: unproven that somebody else's stays")
def test_a_file_of_somebody_else_is_not_changed(owner: Owner) -> None:
    file = owner.add_script("keep.sh", SAVES_IN_SHELL)
    why = "it belongs to somebody else on this computer"
    done = owner.ask_with(AS_SOMEBODY_ELSE, "1")
    assert (done.returncode, done.stderr) == (1, "")
    assert why in done.stdout
    assert "--apply" not in done.stdout
    owner.make_quiet()
    quiet = file.read_text(encoding="utf-8")
    done = owner.ask_with(AS_SOMEBODY_ELSE, "--undo", str(file))
    assert (done.returncode, done.stdout) == (2, "")
    assert why in done.stderr
    assert file.read_text(encoding="utf-8") == quiet


def test_what_somebody_writes_in_the_file_meanwhile_is_not_lost(owner: Owner) -> None:
    file = owner.add_script("keep.sh", SAVES_IN_SHELL)
    code = read_code_of_a_yes(owner.show())
    done = owner.ask_with(CHANGED_MEANWHILE.format(file=str(file)), "--apply", code)
    assert (done.returncode, done.stdout) == (2, "")
    assert "nothing was changed in" in done.stderr
    assert "somebody else changed it just now" in done.stderr
    assert file.read_text(encoding="utf-8") == SAVES_IN_SHELL + "echo more\n"
    assert sorted(os.listdir(file.parent)) == ["keep.sh", "keep.sh.before-home-keeper"]


@NEEDS_READ_ONLY
def test_a_file_that_is_closed_to_writing_is_not_changed(owner: Owner) -> None:
    file = owner.add_script("keep.sh", SAVES_IN_SHELL)
    file.chmod(0o555)
    done = owner.ask("1")
    assert done.returncode == 1
    assert "it can't be changed" in done.stdout
    assert file.read_text(encoding="utf-8") == SAVES_IN_SHELL
