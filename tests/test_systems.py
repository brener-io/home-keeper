"""
The script on Windows and Linux, as far as a Mac can show it.
"""

from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
from functools import cache
from pathlib import Path
from typing import Any

import pytest
from conftest import MODULES, ROOT, SCRIPT, Repo
from test_hooks import Person, name_hooks
from test_review import switch_on, write_code
from test_sending import why_not

# Runs the script with what Python does on Windows and a Mac can copy: its own text files, unless they say otherwise,
# are in the old Windows encoding, and "\n" is written as "\r\n". It hears that this is Windows only when Python's own
# modules are there, or those would look for what a Mac doesn't have.
AS_ON_WINDOWS = """
import _pyio, builtins, io, os, runpy, shutil, subprocess, sys, tempfile

def open_as_on_windows(file, mode="r", buffering=-1, encoding=None, *args, **more):
    if "b" not in mode and encoding in (None, "locale"):
        encoding = "cp1252"
    return _pyio.open(file, mode, buffering, encoding, *args, **more)

which = shutil.which

def which_as_on_windows(*args, **more):  # its own way to look on Windows needs a part that a Mac doesn't have
    sys.platform = "darwin"
    try:
        return which(*args, **more)
    finally:
        sys.platform = "win32"

shutil.which = which_as_on_windows
sys.platform = "win32"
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


@pytest.mark.parametrize("file", [SCRIPT, *sorted(MODULES.rglob("*.py"))], ids=lambda file: file.name)
def test_a_checkout_on_windows_leaves_the_script_as_it_is(repo: Repo, file: Path) -> None:
    copied = [".gitattributes", file.relative_to(ROOT).as_posix()]
    for path in copied:
        repo.write(path, (ROOT / path).read_text(encoding="utf-8"))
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
    One where private names and long notes are kept out of commits, and code that nobody reviewed is mentioned. A server
    has what is there so far. Without one, all code up to the first look is old, and an agent that commits looks sooner.
    """
    repo.configure(rules={"names": True}, review={"before_push": True})
    computer = Computer(repo)
    if request.param == "its own files":
        assert repo.keeper("install", ".").returncode == 0
    else:
        computer.add_lines_to_hooks_of_its_own()
    repo.git("add", "-A")
    repo.git("commit", "-q", "--no-verify", "-m", "x")
    server = str(repo.path.parent / "server.git")
    repo.git("init", "-q", "--bare", server)
    repo.git("remote", "add", "origin", server)
    repo.git("push", "-q", "--no-verify", "origin", "main")
    return computer


def push(repo: Repo) -> subprocess.CompletedProcess[str]:
    return repo.run("git", "push", "-q", "origin", "main")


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
def test_without_a_python_a_commit_goes_through_and_says_once_that_it_was_not_checked(
    computer: Computer, programs: dict[str, str]
) -> None:
    for name, does in programs.items():
        computer.add(name, does)
    computer.repo.write("STATUS.md", "word " * 11)
    done = computer.commit("For Blue Heron")
    assert done.returncode == 0
    check_it_says_so_once(done)
    # Both hooks that somebody else wrote go on after our line.
    theirs = "echo the rest" in (computer.repo.path / ".git/hooks/pre-commit").read_text(encoding="utf-8")
    assert done.stderr.splitlines().count("the rest") == (2 if theirs else 0)


def check_it_says_so_once(done: subprocess.CompletedProcess[str]) -> None:
    (line,) = (line for line in done.stderr.splitlines() if "home-keeper" in line)
    assert "this commit wasn't checked" in line
    assert "needs Python 3.9 or newer" in line
    assert "https://www.python.org/downloads/" in line
    assert "ask the person whether to install it, and install nothing before a yes" in line


def test_without_a_python_a_merge_says_it_too(computer: Computer) -> None:
    repo = computer.repo
    repo.git("checkout", "-q", "-b", "side", "--no-track")
    repo.git("commit", "-q", "--no-verify", "--allow-empty", "-m", "x")
    repo.git("checkout", "-q", "main")
    merged = repo.run("git", "merge", "-q", "--no-ff", "-m", "x", "side")
    assert merged.returncode == 0
    check_it_says_so_once(merged)


def test_without_a_python_the_only_hook_that_is_there_says_it(computer: Computer) -> None:
    (computer.repo.path / ".git/hooks/commit-msg").unlink()
    computer.repo.write("app.py", "a = 1\n")
    done = computer.commit()
    assert done.returncode == 0
    check_it_says_so_once(done)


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
    for name, older in OLDER_HOOKS.items():
        now = (folder / name).read_bytes().decode()
        assert now != older
        assert f"home_keeper.py {HOOKS[name]}" in now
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


# Paths of Windows
#
# On a Mac "C:" is a folder like any other, so here it is one in the folder that the script runs in.


@pytest.mark.parametrize(
    "place",
    [
        r"C:\Users\Ann\my lists\names.txt",
        r"c:\users\ann\my lists\names.txt",
        r"C:\\Users\\Ann\\my lists\\names.txt",
        "C:/Users/Ann/my lists/names.txt",
        "/c/Users/Ann/my lists/names.txt",
        "/mnt/c/Users/Ann/my lists/names.txt",
        "file:///C:/Users/Ann/my%20lists/names.txt",
        r"~\my lists\names.txt",
        "$HOME/my lists/names.txt",
        r"$env:USERPROFILE\my lists\names.txt",
        r"${env:UserProfile}\my lists\names.txt",
        r"%USERPROFILE%\my lists\names.txt",
    ],
)
def test_the_place_of_the_list_stays_out_however_windows_writes_it(repo: Repo, names: Path, place: str) -> None:
    repo.env["HOME"] = "C:/Users/Ann"
    repo.write("C:/Users/Ann/my lists/names.txt", "Blue Heron\n")
    repo.git("config", "home-keeper.names", "C:/Users/Ann/my lists/names.txt")
    done = repo.keeper("hook", stdin=about_to_run(repo, f"gh issue create -t x -b 'one\nIt is in {place}'"))
    assert "where the list is kept: -b line 2" in why_not(json.loads(done.stdout or "{}"))


def ask_on_windows(repo: Repo, command: str, **more: object) -> dict[str, Any]:
    """
    The same command, given in C:\\work\\shed.
    """
    repo.write("C:/work/shed/notes/plan.md", "# Plan\nAsk Blue Heron\n")
    repo.env["CLAUDE_PROJECT_DIR"] = str(repo.path)
    done = repo.keeper("hook", stdin=about_to_run(repo, command, cwd="C:\\work\\shed", **more))
    assert (done.returncode, done.stderr) == (0, "")
    assert "heron" not in done.stdout.lower()
    return json.loads(done.stdout) if done.stdout else {}


@pytest.mark.parametrize(
    "command",
    [
        r'gh issue create -t x -F "C:\work\shed\notes\plan.md"',
        r"gh issue create -t x -F 'c:\work\shed\notes\plan.md'",
        "gh issue create -t x -F C:/work/shed/notes/plan.md",
        "gh issue create -t x -F /c/work/shed/notes/plan.md",
        r"gh issue create -t x --body-file='notes\plan.md'",
        "gh issue create -t x -F ./notes/plan.md",
        "gh issue create -t x -F ~/shed/notes/plan.md",
        r'cd "C:\work\shed\notes" && gh issue comment 3 -F plan.md',
        "cd /c/work/shed/notes && gh issue comment 3 -F plan.md",
        r'cat "C:\work\shed\notes\plan.md" | gh issue comment 3 -F -',
        r"rewrite --in='C:\work\shed\notes\plan.md' | gh issue comment 3 -F -",
        r"rewrite --in=C:/work/shed/notes/plan.md | gh issue comment 3 -F -",
        r"rewrite 'C:\work\shed\notes' | gh issue comment 3 -F -",
    ],
)
def test_text_from_a_file_on_a_drive_is_checked(repo: Repo, names: Path, command: str) -> None:
    repo.env["HOME"] = "C:/work"
    reason = why_not(ask_on_windows(repo, command))
    assert "the name on line 2 of the list: notes/plan.md line 2" in reason


def test_a_file_that_the_command_writes_is_the_same_under_each_of_its_names(repo: Repo, names: Path) -> None:
    write = "cat > 'C:\\work\\shed\\new.md' <<'EOF'\nAsk Blue Heron\nEOF\n"
    for name in ("new.md", "C:/work/shed/new.md", "/c/work/shed/new.md", r"'.\new.md'"):
        assert "of the list: -F line 1" in why_not(ask_on_windows(repo, f"{write}gh issue create -t x -F {name}"))


def test_a_program_of_windows_goes_by_its_plain_name(repo: Repo, names: Path) -> None:
    shell = r'"C:\Program Files\Git\bin\bash.exe"'
    answer = ask_on_windows(repo, f"{shell} -lc \"gh issue comment 3 -b 'Ask Blue Heron'\"")
    assert "of the list: -b line 1" in why_not(answer)


def test_the_name_of_the_person_in_a_whole_path_is_no_text(repo: Repo, names: Path) -> None:
    answer = ask_on_windows(repo, r"rewrite 'C:\Users\Blue Heron\tool.py' | gh issue comment 3 -F -")
    assert "permissionDecision" not in answer["hookSpecificOutput"]
    assert "wasn't checked" in answer["systemMessage"]


# PowerShell


def ask_in_powershell(repo: Repo, command: str) -> dict[str, Any]:
    return ask_on_windows(repo, command, tool_name="PowerShell")


@pytest.mark.parametrize(
    "command",
    [
        'gh issue comment 3 -b "Say `"Ask Blue Heron`" now"',
        'gh issue comment 3 -b "Say ""Ask Blue Heron"" now"',
        "gh issue comment 3 -b 'It''s for Blue Heron'",
        "gh issue comment 3 -b “Ask Blue Heron”",
        "gh issue comment 3 `\r\n  -b 'Ask Blue Heron'",
        "gh issue comment 3 -b @'\nIt's \"new\"\nAsk Blue Heron\n'@",
        'gh issue comment 3 -b @"\r\nIt\'s "new"\r\nAsk Blue Heron\r\n"@',
        "$Body = 'Ask Blue Heron'\ngh issue comment 3 -b $body",
        "[string]$who = 'Blue'; gh issue comment 3 -b \"Ask ${who} Heron\"",
        "$body = 'Ask Blue'; $body += ' Heron'; gh issue comment 3 --body=$body",
        "$env:BODY = 'Ask Blue Heron'; gh issue comment 3 -b \"$env:body\"",
        "gh issue comment 3 -b ('Ask ' + 'Blue ' +\n 'Heron')",
        "'Ask Blue Heron' | gh issue comment 3 -F -",
        "& 'C:\\Program Files\\GitHub CLI\\gh.exe' issue comment 3 -b 'Ask Blue Heron'",
        "if ($ok) { gh issue comment 3 -b 'Ask Blue Heron' } else { 'no' }",
        "Invoke-Expression \"gh issue comment 3 -b 'Ask Blue Heron'\"",
        "Start-Process gh -ArgumentList 'issue comment 3 -b \"Ask Blue Heron\"' -Wait",
        "bash -c \"gh issue comment 3 -b 'Ask Blue Heron'\"",
        "$url = gh issue comment 3 -b 'Ask Blue Heron'",
    ],
)
def test_a_name_in_a_powershell_command_is_not_sent(repo: Repo, names: Path, command: str) -> None:
    assert "this wasn't sent, because it has private names in it" in why_not(ask_in_powershell(repo, command))


@pytest.mark.parametrize(
    "command",
    [
        "gh issue comment 3 -b (Get-Content plan.md -Raw)",
        "gh issue comment 3 -b $(gc .\\plan.md | Out-String)",
        "$body = Get-Content -Path plan.md -Raw -Encoding utf8; gh issue comment 3 -b $body",
        "type plan.md | gh issue comment 3 -F -",
        "Set-Location notes; gh issue comment 3 -F ..\\plan.md",
        "gh api repos/a/b/issues -F 'body=@plan.md'",
        "$text = [IO.File]::ReadAllText('plan.md'); gh issue comment 3 -b $text",
        "Get-Content plan.md | ForEach-Object { $_.Trim() } | gh issue comment 3 -F -",
    ],
)
def test_a_name_in_a_file_that_powershell_reads_is_not_sent(repo: Repo, names: Path, command: str) -> None:
    repo.write("C:/work/shed/plan.md", "# Plan\nAsk Blue Heron\n")
    repo.write("C:/work/shed/notes/a.md", "one\n")
    assert "plan.md line 2" in why_not(ask_in_powershell(repo, command))


@pytest.mark.parametrize(
    "write",
    [
        "Set-Content new.md 'Ask Blue Heron'",
        "Set-Content -Path new.md -Value 'Ask Blue Heron' -NoNewline",
        "@'\nAsk Blue Heron\n'@ | Out-File -FilePath .\\new.md -Encoding utf8",
        "'one' > new.md; Add-Content new.md 'Ask Blue Heron'",
        "'Ask Blue Heron' | Tee-Object -FilePath new.md",
    ],
)
def test_a_name_in_a_file_that_powershell_writes_is_not_sent(repo: Repo, names: Path, write: str) -> None:
    repo.write("C:/work/shed/new.md", "what was there before\n")
    assert "of the list: -F line" in why_not(ask_in_powershell(repo, f"{write}\ngh issue comment 3 -F new.md"))


@pytest.mark.parametrize(
    "command",
    [
        "$say = @('issue', 'comment', '3', '-b', 'Ask Blue Heron'); & gh @say",
        "$say = @{ body = 'Ask Blue Heron' } | ConvertTo-Json; $say | gh api repos/a/b/issues --input -",
        "gh issue comment 3 -b ('Ask {0}' -f 'Blue Heron')",
        "[IO.File]::WriteAllText('new.md', 'Ask Blue Heron'); gh issue comment 3 -F new.md",
        "function Send($text) { gh issue comment 3 -b $text }; Send 'Ask Blue Heron'",
        "foreach ($who in 'Blue Heron', 'Ann') { gh issue comment 3 -b \"Ask $who\" }",
        "gh issue comment 3 -b ('Ask Blue' + $gap + 'x'.Replace('x', 'Ask Blue `\n Heron'))",
        "gh issue comment 3 -b $('Ask Blue' + ' Heron' -replace 'a', 'b')",
    ],
)
def test_a_name_somewhere_in_a_powershell_command_that_can_not_be_followed_is_not_sent(
    repo: Repo, names: Path, command: str
) -> None:
    assert "this wasn't sent, because" in why_not(ask_in_powershell(repo, command))


@pytest.mark.parametrize(
    "command",
    [
        "gh issue comment 3 -b $body",
        "gh issue comment 3 -b $issue.body",
        "gh issue comment 3 -b (Get-Date)",
        'gh issue comment 3 -b "at $(Get-Date)"',
        "gh issue comment 3 -b ('one' -replace 'one', $two)",
        "gh issue comment 3 -F nowhere.md",
        "gh issue comment 3",
        "$say = 'issue', 'comment', '3', '-b', 'one'; gh $say",
        "$say = @('issue', 'comment', '3', '-b', 'one'); & gh @say",
        "$_ | gh issue comment 3 -F -",
        "foreach ($line in $lines) { gh issue comment 3 -b $line }",
        "if ($ok) { 'one' } | gh issue comment 3 -F -",
        "[IO.File]::WriteAllText('new.md', $text); gh issue comment 3 -F new.md",
        "Get-Content fine.md | % { $_.Trim() } | gh issue comment 3 -F -",
        "gh issue comment 3 -b " + "(" * 2000,
    ],
)
def test_what_powershell_may_send_unseen_is_said(repo: Repo, names: Path, command: str) -> None:
    repo.write("C:/work/shed/new.md", "what was there before\n")
    repo.write("C:/work/shed/fine.md", "one\n")
    answer = ask_in_powershell(repo, command)
    assert "wasn't checked for private names" in answer["systemMessage"]
    assert "permissionDecision" not in answer["hookSpecificOutput"]


@pytest.mark.parametrize(
    "command",
    [
        "gh issue list --search 'Blue Heron'",
        "git commit -m 'Say when an issue comment is Blue Heron'",
        "Get-Content fine.md | Select-String 'issue create|Blue Heron'",
        "gh issue comment 3 -b 'one'",
        'gh issue comment 3 -b "say `"one`" for `$5"',
        "gh issue comment 3 -b (Get-Content fine.md -Raw)",
        "$body = @'\nIt's $5 (or \"six\") & more; `x`\n'@\ngh issue comment 3 -b $body # said",
        "cd 'C:\\work\\Blue Heron'; gh issue comment 3 -b 'one' 2>&1 | Out-Null",
        "Set-Location ..\\blue-heron; gh pr create -R blue-heron/shed -H blue-heron -t 'one' -b 'two'",
        'Set-Content -LiteralPath new.md -Value "one`ntwo" -Encoding utf8; gh issue comment 3 -F new.md',
    ],
)
def test_powershell_that_sends_no_name_runs_without_a_word(repo: Repo, names: Path, command: str) -> None:
    repo.write("C:/work/shed/fine.md", "one\n")
    assert ask_in_powershell(repo, command) == {}


@pytest.mark.parametrize(
    "command",
    [
        "powershell.exe -NoProfile -ExecutionPolicy Bypass -Command \"gh issue comment 3 -b 'Ask Blue Heron'\"",
        'pwsh -c \'gh issue comment 3 -b "Say `"Ask Blue Heron`" now"\'',
        "cat > say.ps1 <<'EOF'\n$body = @'\nAsk Blue Heron\n'@\ngh issue comment 3 -b $body\nEOF\npwsh -File say.ps1",
        'cmd //c "gh issue comment 3 -b \\"Ask Blue Heron\\""',
    ],
)
def test_powershell_that_another_shell_starts_is_read_too(repo: Repo, names: Path, command: str) -> None:
    done = repo.keeper("hook", stdin=about_to_run(repo, command))
    assert "this wasn't sent, because it has private names in it" in why_not(json.loads(done.stdout or "{}"))


def test_codex_runs_powershell_on_windows(repo: Repo, names: Path) -> None:
    event = about_to_run(repo, 'gh issue comment 3 -b "Say `"Ask Blue Heron`" now"', turn_id="t1")
    done = run_as_on_windows(repo, "hook", stdin=event)
    assert "of the list: -b line 1" in why_not(json.loads(done.stdout or "{}"))


@pytest.mark.parametrize(
    "command",
    [
        "git push",
        "if ($?) { git push }",
        "$said = git push 2>&1 | Out-String",
        "& 'C:\\Program Files\\Git\\cmd\\git.exe' push `\n  origin HEAD",
        "Set-Location .\\; try { git push } catch { $_ }",
    ],
)
def test_a_push_from_powershell_waits_for_the_review(repo: Repo, command: str) -> None:
    repo.run("git", "init", "-q", "--bare", str(repo.path.parent / "server.git"))
    switch_on(repo)
    repo.commit()
    repo.git("remote", "add", "origin", str(repo.path.parent / "server.git"))
    repo.git("push", "-q", "-u", "origin", "main")
    write_code(repo, "shelf.py", 12)
    repo.commit()
    done = repo.keeper("hook", stdin=about_to_run(repo, command, tool_name="PowerShell"))
    assert "12 changed lines of code" in why_not(json.loads(done.stdout or "{}"))


# The hooks of the tools

HERE = Path(__file__).parent.parent
POWERSHELL = shutil.which("pwsh") or shutil.which("powershell")
EVERY_SWITCH = {
    "rules": {"names": True, "on_save": True},
    "sweep": {"after_reply": True, "at_commit": True},
    "handoff": {"pick_up": True, "remind": True, "save_by_itself": True},
    "review": {"before_push": True},
    "setup": {"done": True, "renew_copy": True},
}


@cache
def write_hooks(tool: str) -> str:
    """
    What the script puts in the settings of this tool when everything is switched on.

    A switch that EVERY_SWITCH doesn't have would leave its hooks untested, so the script may not name one that is off.
    """
    with tempfile.TemporaryDirectory() as folder:
        project = Path(folder)
        subprocess.run(["git", "init", "-q", folder], check=True)
        (project / ".home-keeper").mkdir()
        (project / ".home-keeper/config.json").write_text(json.dumps(EVERY_SWITCH), encoding="utf-8")
        script = HERE / "skills/home-repair/home_keeper.py"
        run = [sys.executable, str(script), "hooks", tool]
        subprocess.run([*run, "--write"], cwd=folder, capture_output=True, check=True)
        said = subprocess.run(run, cwd=folder, capture_output=True, text=True, check=False).stdout
        assert not re.findall("^.*(?:switched off|nobody was asked).*$", said, re.MULTILINE)
        file = {"claude": ".claude/settings.json", "codex": ".codex/hooks.json"}[tool]
        return (project / file).read_text(encoding="utf-8")


def find_shown(field: str) -> list[str]:
    """
    Each value that this field has in the settings that the script writes, and in our own.
    """
    texts = [write_hooks("claude"), write_hooks("codex"), (HERE / ".claude/settings.json").read_text(encoding="utf-8")]
    return [found for text in texts for found in find_values(text, field)]


def find_values(text: str, field: str) -> list[str]:
    return [json.loads(found) for found in re.findall(rf'"{field}": ("(?:[^"\\]|\\.)*")', text)]


def test_each_hook_before_a_command_looks_at_powershell_too() -> None:
    matchers = [matcher for matcher in find_shown("matcher") if "Bash" in matcher]
    assert matchers
    assert {matcher for matcher in matchers if "PowerShell" not in matcher.split("|")} == set()


def find_commands(tool: str) -> list[str]:
    mark = {"claude": "CLAUDE_PROJECT_DIR", "codex": "git rev-parse"}[tool]
    return list(dict.fromkeys(command for command in find_shown("command") if mark in command))


def is_to_save(command: str) -> bool:
    return " hook --save" in command


def run_hook(repo: Repo, command: str, *shell: str) -> subprocess.CompletedProcess[str]:
    """
    As the tool does before a command that would send a private name. The hook that asks for a handoff has nothing to
    say to that, so it hears something that nobody can read.
    """
    return subprocess.run(
        [*(shell or ("/bin/sh", "-c")), command],
        cwd=repo.path,
        env={**repo.env, "CLAUDE_PROJECT_DIR": str(repo.path)},
        input="?" if is_to_save(command) else about_to_run(repo, "gh issue create -t x -b 'Ask Blue Heron'"),
        capture_output=True,
        text=True,
        check=False,
    )


def check_it_answered(command: str, done: subprocess.CompletedProcess[str]) -> None:
    assert done.returncode == 0, done.stderr
    if is_to_save(command):
        assert "couldn't read what the tool told it" in done.stdout
    else:
        assert "of the list: -b line 1" in why_not(json.loads(done.stdout or "{}"))
    assert not done.stderr


@pytest.fixture
def bare_computer(repo: Repo, names: Path) -> Computer:
    """
    One with a project that keeps private names in, and without a Python.
    """
    repo.keeper("install", ".")
    return Computer(repo)


def test_every_hook_runs_the_same_command() -> None:
    plain, *others = sorted(find_commands("claude"), key=len)
    assert sorted(others) == [plain.replace(" hook;", f" hook {flag};") for flag in ("--save", "--wake")]
    for commands in (find_commands("codex"), set(find_shown("commandWindows"))):
        plain, *others = sorted(commands, key=len)
        assert others == [plain.replace(" hook", " hook --save")]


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
def test_the_hooks_of_claude_code_find_a_python_that_works(bare_computer: Computer, programs: dict[str, str]) -> None:
    for name, does in programs.items():
        bare_computer.add(name, does)
    for command in find_commands("claude"):
        check_it_answered(command, run_hook(bare_computer.repo, command))


def test_without_a_python_the_hooks_of_claude_code_say_that_nothing_was_checked(bare_computer: Computer) -> None:
    """
    Any code but 0 and 2 lets the command go on, and shows the person the first line of the error.
    """
    bare_computer.add("python3", IN_THE_STORE)
    for command in find_commands("claude"):
        done = run_hook(bare_computer.repo, command)
        assert done.returncode == 1
        (line,) = done.stderr.splitlines()
        assert "wasn't checked" in line
        assert "needs Python 3.9 or newer" in line
        assert not done.stdout


@pytest.mark.parametrize("tool", ["claude", "codex"])
def test_a_hook_says_nothing_on_a_branch_without_home_keeper(bare_computer: Computer, tool: str) -> None:
    shutil.rmtree(bare_computer.repo.path / ".home-keeper")
    for command in find_commands(tool):
        done = run_hook(bare_computer.repo, command)
        assert (done.returncode, done.stdout, done.stderr) == (0, "", "")


def test_each_command_for_codex_has_one_for_windows_beside_it() -> None:
    text = write_hooks("codex")
    assert len(find_values(text, "commandWindows")) == len(find_values(text, "command")) > 0


@pytest.mark.skipif(not POWERSHELL, reason="this computer has no PowerShell")
@pytest.mark.parametrize("has_script", [True, False])
def test_the_command_for_codex_on_windows_runs_in_powershell(bare_computer: Computer, has_script: bool) -> None:
    bare_computer.add("py", ONLY_WITH_3)
    if not has_script:
        shutil.rmtree(bare_computer.repo.path / ".home-keeper")
    for command in set(find_shown("commandWindows")):
        done = run_hook(bare_computer.repo, command, str(POWERSHELL), "-NoProfile", "-Command")
        if has_script:
            check_it_answered(command, done)
        else:
            assert (done.returncode, done.stdout) == (0, ""), done.stderr


@pytest.mark.skipif(not POWERSHELL, reason="this computer has no PowerShell")
def test_without_a_python_the_command_for_codex_on_windows_fails_aloud(bare_computer: Computer) -> None:
    for command in set(find_shown("commandWindows")):
        done = run_hook(bare_computer.repo, command, str(POWERSHELL), "-NoProfile", "-Command")
        assert done.returncode == 1
        assert "py" in done.stderr


@pytest.mark.parametrize(
    "command",
    [
        *find_commands("claude"),
        *find_shown("commandWindows")[:1],
        "py -3 (Join-Path $env:CLAUDE_PROJECT_DIR '.home-keeper/home_keeper.py') hook",
        '& py -3 "$env:CLAUDE_PROJECT_DIR\\.home-keeper\\home_keeper.py" hook',
    ],
)
def test_the_check_of_the_hooks_knows_the_commands_for_windows(repo: Repo, command: str) -> None:
    person = Person(repo, "claude")
    try:
        repo.configure(handoff={"remind": True})
        file = repo.path / ".claude/settings.json"
        person.add(file, name_hooks("SessionStart", "UserPromptSubmit", command=command))
        done = person.look()
        assert done.returncode == 0, done.stdout
        assert "The reminder is switched on, and its hooks are there" in done.stdout
        person.add(file, name_hooks("SessionStart", "UserPromptSubmit", command=command.replace(" hook", " hooks")))
        assert "Runs a command that home-keeper doesn't have for hooks" in person.look().stdout
    finally:
        person.window.close()


@pytest.mark.parametrize("command", ["C:\\tools\\ding.cmd", '& "$env:USERPROFILE\\ding.ps1"'])
def test_a_hook_that_runs_a_script_of_windows_that_is_not_there_is_named(repo: Repo, command: str) -> None:
    repo.env["USERPROFILE"] = "C:\\Users\\me"
    person = Person(repo, "claude")
    try:
        person.add(person.own / "settings.json", name_hooks("SessionEnd", command=command))
        assert "Nobody can tell what this one does" in person.look().stdout
    finally:
        person.window.close()


@pytest.mark.parametrize(("programs", "python"), [(["py", "python"], "py -3"), (["python"], "python")])
@pytest.mark.parametrize("command", [["review", "done"], ["handoff", "take", "0123"], ["skills", "skip", "1"]])
def test_the_texts_name_a_python_that_is_there(
    bare_computer: Computer, programs: list[str], python: str, command: list[str]
) -> None:
    for name in programs:
        bare_computer.add(name, REAL)
    bare_computer.repo.env["CLAUDECODE"] = "1"
    done = run_as_on_windows(bare_computer.repo, *command)
    said = (done.stdout + done.stderr).decode("cp1252")
    assert f" {python} .home-keeper/home_keeper.py {command[0]}" in said
    assert "python3" not in said
