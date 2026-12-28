"""
The script on Windows and Linux, as far as a Mac can show it.
"""

from __future__ import annotations

import json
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
