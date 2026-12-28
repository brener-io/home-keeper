"""
The script on Windows and Linux, as far as a Mac can show it.
"""

from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

import pytest
from conftest import SCRIPT, Repo
from test_sending import why_not

# Runs the script with what Python does on Windows and a Mac can copy: its own text files, unless they say otherwise,
# are in the old Windows encoding, and "\n" is written as "\r\n".
AS_ON_WINDOWS = """
import _pyio, builtins, io, os, runpy, sys

def open_as_on_windows(file, mode="r", buffering=-1, encoding=None, *args, **more):
    if "b" not in mode and encoding in (None, "locale"):
        encoding = "cp1252"
    return _pyio.open(file, mode, buffering, encoding, *args, **more)

os.linesep = "\\r\\n"
io.open = builtins.open = open_as_on_windows
sys.argv = sys.argv[1:]
runpy.run_path(sys.argv[0], run_name="__main__")
"""


def run_as_on_windows(repo: Repo, *args: str, stdin: str = "") -> subprocess.CompletedProcess[bytes]:
    return subprocess.run(
        [sys.executable, "-c", AS_ON_WINDOWS, str(SCRIPT), *args],
        cwd=repo.path,
        env={**repo.env, "PYTHONIOENCODING": "cp1252"},
        input=stdin.encode(),
        capture_output=True,
        check=False,
    )


def about_to_run(repo: Repo, command: str, **more: object) -> str:
    event = {
        "hook_event_name": "PreToolUse",
        "tool_name": "Bash",
        "cwd": str(repo.path),
        "tool_input": {"command": command},
    }
    return json.dumps({**event, **more}, ensure_ascii=False)  # as both tools send it: letters as they are


# Letters


@pytest.mark.parametrize("name", ["Zoë’s Shed", "Łódź Works"])
def test_a_name_with_other_letters_is_found_in_a_command(repo: Repo, names: Path, name: str) -> None:
    names.write_text(f"{name}\n", encoding="utf-8")
    done = run_as_on_windows(repo, "hook", stdin=about_to_run(repo, f'gh issue create -t x -b "Ask {name}"'))
    assert done.returncode == 0, done.stderr.decode(errors="replace")
    assert "the name on line 1 of the list: -b line 1" in why_not(json.loads(done.stdout or "{}"))


def test_a_message_that_starts_with_a_byte_order_mark_is_read(repo: Repo, names: Path) -> None:
    stdin = "\ufeff" + about_to_run(repo, "gh issue create -t x -b 'Ask Blue Heron'")
    done = run_as_on_windows(repo, "hook", stdin=stdin)
    assert "the name on line 2 of the list" in why_not(json.loads(done.stdout or "{}"))


def test_a_file_name_with_other_letters_is_printed(repo: Repo) -> None:
    repo.write("docs/Łódź.md", "one two\n")
    done = run_as_on_windows(repo, "list")
    assert done.returncode == 0, done.stderr.decode(errors="replace")
    assert "docs/Łódź.md" in done.stdout.decode("utf-8")


# Line endings


def test_the_git_hooks_end_their_lines_as_sh_needs_it(bare_repo: Repo) -> None:
    bare_repo.configure(review={"before_push": True})
    done = run_as_on_windows(bare_repo, "install", ".")
    assert done.returncode == 0, done.stderr.decode(errors="replace")
    for name in ("pre-commit", "commit-msg", "pre-push"):
        assert b"\r" not in (bare_repo.path / ".git/hooks" / name).read_bytes()


def test_the_files_that_install_puts_in_the_project_have_the_endings_of_the_project(bare_repo: Repo) -> None:
    bare_repo.write("AGENTS.md", "# Rules\n")
    run_as_on_windows(bare_repo, "install", ".")
    assert b"\r" not in (bare_repo.path / ".home-keeper/config.json").read_bytes()
    assert b"\r" not in (bare_repo.path / "AGENTS.md").read_bytes()


def test_a_line_added_to_a_file_from_windows_ends_as_the_others_do(bare_repo: Repo) -> None:
    (bare_repo.path / "AGENTS.md").write_bytes(b"# Rules\r\n")
    bare_repo.keeper("install", ".")
    lines = (bare_repo.path / "AGENTS.md").read_bytes().splitlines(keepends=True)
    assert len(lines) == 3
    assert all(line.endswith(b"\r\n") for line in lines)


def test_a_checkout_on_windows_leaves_the_script_as_it_is(repo: Repo) -> None:
    root = SCRIPT.parent
    copied = [".gitattributes", "skills/home-repair/home_keeper.py"]
    for path in copied:
        repo.write(path, (root / path).read_text(encoding="utf-8"))
    repo.commit()
    (repo.path / copied[1]).unlink()
    repo.git("-c", "core.autocrlf=true", "checkout", "--", copied[1])
    assert b"\r" not in (repo.path / copied[1]).read_bytes()


# The Python that the Git hooks find

REAL = f'exec "{sys.executable}" "$@"'
IN_THE_STORE = "echo 'Python was not found' >&2; exit 49"  # what Windows has in place of a Python that isn't there
TOO_OLD = f'[ "$1" = -c ] || exit 3; exec "{sys.executable}" -c "import sys; sys.version_info = (3, 8, 1); $2"'
ONLY_WITH_3 = f'[ "$1" = -3 ] || exit 3; shift; {REAL}'


class Computer:
    """
    A repo on a computer where only some programs are there.
    """

    def __init__(self, repo: Repo) -> None:
        self.repo, self.folder = repo, repo.path.parent / "programs"
        self.folder.mkdir()
        for program in ("git", "sh", "grep", "cat"):
            (self.folder / program).symlink_to(str(shutil.which(program)))
        repo.env["PATH"] = str(self.folder)

    def add(self, name: str, does: str) -> None:
        program = self.folder / name
        program.write_text(f"#!/bin/sh\n{does}\n", encoding="utf-8")
        program.chmod(0o755)

    def commit(self, message: str = "x") -> subprocess.CompletedProcess[str]:
        self.repo.git("add", "-A")
        return self.repo.run("git", "commit", "-q", "-m", message)

    def add_lines_to_hooks_of_its_own(self) -> None:
        """
        Hooks that somebody else wrote, which get the lines that install prints for them.
        """
        for name in ("pre-commit", "commit-msg", "pre-push"):
            self.repo.write(f".git/hooks/{name}", "#!/bin/sh\n")
        printed = self.repo.keeper("install", ".").stdout
        for name, command in HOOKS.items():
            line = next(line.strip() for line in printed.splitlines() if f"home_keeper.py {command}" in line)
            hook = self.repo.path / ".git/hooks" / name
            hook.write_text(f"#!/bin/sh\n{line}\necho the rest >&2\n", encoding="utf-8")
            hook.chmod(0o755)


HOOKS = {"pre-commit": "check --staged", "commit-msg": "check --message", "pre-push": "check --push"}
OLDER_HOOKS = {
    "pre-commit": """#!/bin/sh
# home-keeper
[ -f .home-keeper/home_keeper.py ] || exit 0
exec python3 .home-keeper/home_keeper.py check --staged
""",
    "commit-msg": """#!/bin/sh
# home-keeper
grep -qs -- --message .home-keeper/home_keeper.py || exit 0
exec python3 .home-keeper/home_keeper.py check --message "$1"
""",
    "pre-push": """#!/bin/sh
# home-keeper
grep -qs "check --push" .home-keeper/home_keeper.py || exit 0
python3 .home-keeper/home_keeper.py check --push
exit 0
""",
}


@pytest.fixture(params=["its own files", "lines in the hooks of somebody else"])
def computer(repo: Repo, names: Path, request: pytest.FixtureRequest) -> Computer:
    """
    One where private names and long notes are kept out of commits, and code that nobody reviewed is mentioned.
    """
    repo.configure(rules={"names": True}, review={"before_push": True})
    computer = Computer(repo)
    if request.param == "its own files":
        assert repo.keeper("install", ".").returncode == 0
    else:
        computer.add_lines_to_hooks_of_its_own()
    repo.git("add", "-A")
    repo.git("commit", "-q", "--no-verify", "-m", "x")
    return computer


def push(repo: Repo) -> subprocess.CompletedProcess[str]:
    server = repo.path.parent / "server.git"
    repo.git("init", "-q", "--bare", str(server))
    return repo.run("git", "push", "-q", str(server), "main")


@pytest.mark.parametrize(
    "programs",
    [
        {"python3": REAL},
        {"python": REAL},
        {"py": ONLY_WITH_3},
        {"python3": IN_THE_STORE, "python": IN_THE_STORE, "py": ONLY_WITH_3},
        {"python3": TOO_OLD, "python": REAL},
    ],
    ids=["python3", "python", "py", "only the store's", "an old one first"],
)
def test_the_git_hooks_find_a_python_that_works(computer: Computer, programs: dict[str, str]) -> None:
    for name, does in programs.items():
        computer.add(name, does)
    computer.repo.write("STATUS.md", "word " * 11)
    refused = computer.commit()
    assert refused.returncode == 1
    assert "STATUS.md is 11 words" in refused.stdout + refused.stderr
    computer.repo.write("STATUS.md", "word\n")
    refused = computer.commit("For Blue Heron")
    assert refused.returncode == 1
    assert "the name on line 2 of the list" in refused.stdout + refused.stderr
    computer.repo.write("shelf.py", "a = 1\n" * 600)
    done = computer.commit()
    assert done.returncode == 0, done.stderr
    assert "Python" not in done.stderr
    pushed = push(computer.repo)
    assert pushed.returncode == 0
    assert "600 changed lines of code" in pushed.stdout + pushed.stderr


@pytest.mark.parametrize(
    "programs", [{}, {"python3": IN_THE_STORE, "python": TOO_OLD}], ids=["none", "none that works"]
)
def test_without_a_python_a_commit_is_refused_and_says_why_in_one_line(
    computer: Computer, programs: dict[str, str]
) -> None:
    for name, does in programs.items():
        computer.add(name, does)
    computer.repo.write("app.py", "a = 1\n")
    refused = computer.commit()
    assert refused.returncode == 1
    (line,) = refused.stderr.splitlines()
    assert "needs Python 3.9 or newer" in line
    assert "Install" in line
    assert not refused.stdout


def test_without_a_python_a_push_goes_on_and_says_that_it_was_not_looked_at(computer: Computer) -> None:
    pushed = push(computer.repo)
    assert pushed.returncode == 0
    (line,) = (line for line in pushed.stderr.splitlines() if "home-keeper" in line)
    assert "wasn't looked at" in line
    assert "Python 3.9" in line


@pytest.mark.parametrize("ends", ["\n", "\r\n"])
def test_installing_again_renews_the_hooks_from_before(repo: Repo, ends: str) -> None:
    repo.configure(review={"before_push": True})
    folder = repo.path / ".git/hooks"
    for name, script in OLDER_HOOKS.items():
        (folder / name).write_bytes(script.replace("\n", ends).encode())
    told = repo.keeper("install", ".").stdout
    for name, command in HOOKS.items():
        now = (folder / name).read_bytes().decode()
        assert now != OLDER_HOOKS[name]
        assert f"home_keeper.py {command}" in now
        assert "py -3" in now
        assert "\r" not in now
        assert f"Renewed the {name} check" in told
        assert os.access(folder / name, os.X_OK)
    again = repo.keeper("install", ".").stdout
    assert "Renewed" not in again
    assert "The pre-commit check is already in" in again


def test_an_older_hook_that_is_not_renewed_still_works(repo: Repo, names: Path) -> None:
    repo.keeper("install", ".")
    for name, script in OLDER_HOOKS.items():
        repo.write(f".git/hooks/{name}", script)
        (repo.path / ".git/hooks" / name).chmod(0o755)
    repo.configure(rules={"names": True})
    assert repo.try_commit().returncode == 0
    done = repo.run("git", "commit", "--allow-empty", "-m", "For Blue Heron")
    assert done.returncode == 1
    assert "the name on line 2 of the list" in done.stdout + done.stderr


def test_an_older_line_in_the_hook_of_somebody_else_stays_and_the_new_one_is_printed(bare_repo: Repo) -> None:
    mine = "#!/bin/sh\npython3 .home-keeper/home_keeper.py check --staged || exit 1\nnpm test\n"
    bare_repo.write(".git/hooks/pre-commit", mine)
    told = bare_repo.keeper("install", ".").stdout
    assert (bare_repo.path / ".git/hooks/pre-commit").read_text(encoding="utf-8") == mine
    assert "put this line in place of" in told
    assert any("check --staged" in line and "py -3" in line for line in told.splitlines())
