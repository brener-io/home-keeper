"""
The file that hooks and people start, the folder of modules beside it, and how a project gets both.
"""

from __future__ import annotations

import json
import marshal
import os
import shutil
import subprocess
import sys
from collections.abc import Callable
from functools import cache
from pathlib import Path

import pytest
from conftest import MODULES, ROOT, SCRIPT, Repo
from programs import NEEDS_CLOSED_FILES, NEEDS_LINKS, WINDOWS
from windows import SESSION_OF_A_COMMAND, Window

BEFORE_THE_SPLIT = "1c404a982e5d"  # the last commit in which the script was a single file
COPY = ".home-keeper/home_keeper.py"
COPIED_MODULES = ".home-keeper/keeper"
NEEDS_CACHE = pytest.mark.skipif(WINDOWS, reason="There is no cache on Windows, so nothing is left open")


@cache
def read_the_single_file() -> bytes:
    asked = ["git", "show", f"{BEFORE_THE_SPLIT}:skills/home-repair/home_keeper.py"]
    done = subprocess.run(asked, cwd=ROOT, capture_output=True, check=False)
    assert done.returncode == 0, f"This needs the whole history, not a shallow clone: {done.stderr.decode()}"
    return done.stdout


def install_the_single_file(repo: Repo) -> str:
    script = repo.path.parent / "before" / "home_keeper.py"
    script.parent.mkdir(exist_ok=True)
    script.write_bytes(read_the_single_file())
    done = repo.run(sys.executable, str(script), "install", ".")
    assert done.returncode == 0, done.stderr
    assert (repo.path / COPY).read_bytes() == read_the_single_file()
    return done.stdout


def list_modules(repo: Repo) -> list[str]:
    folder = repo.path / COPIED_MODULES
    return sorted(path.relative_to(folder).as_posix() for path in folder.rglob("*"))


# A project that has the single file


@pytest.mark.parametrize("whose", ["its own hooks", "hooks of somebody else"])
def test_the_git_hooks_from_before_the_split_still_do_their_work(repo: Repo, names: Path, whose: str) -> None:
    hooks = {"pre-commit": "check --staged", "commit-msg": "check --message", "pre-push": "check --push"}
    repo.configure(rules={"names": True}, review={"before_push": True})
    if whose == "hooks of somebody else":
        for name in hooks:
            repo.write(f".git/hooks/{name}", "#!/bin/sh\n")
        printed = install_the_single_file(repo).splitlines()
        for name, command in hooks.items():
            line = next(line.strip() for line in printed if f"home_keeper.py {command}" in line)
            repo.write(f".git/hooks/{name}", f"#!/bin/sh\n{line}\n")
            (repo.path / ".git/hooks" / name).chmod(0o755)
    else:
        install_the_single_file(repo)
    now = {name: (repo.path / ".git/hooks" / name).read_bytes() for name in hooks}
    repo.commit()
    server = str(repo.path.parent / "server.git")
    repo.git("init", "-q", "--bare", server)
    repo.git("remote", "add", "origin", server)
    repo.git("push", "-q", "--no-verify", "origin", "main")

    assert repo.keeper("install", ".").returncode == 0
    assert (repo.path / COPY).read_bytes() == SCRIPT.read_bytes()
    assert list_modules(repo)
    assert {name: (repo.path / ".git/hooks" / name).read_bytes() for name in hooks} == now

    repo.write("STATUS.md", "word " * 11)
    too_long = repo.try_commit()
    assert too_long.returncode == 1
    assert "STATUS.md is 11 words" in too_long.stdout + too_long.stderr
    repo.write("STATUS.md", "word\n")
    repo.write("shelf.py", "a = 1\n" * 600)
    repo.git("add", "-A")
    named = repo.run("git", "commit", "-q", "-m", "For Blue Heron")
    assert named.returncode == 1
    assert "the name on line 2 of the list" in named.stdout + named.stderr
    assert repo.try_commit().returncode == 0
    pushed = repo.run("git", "push", "-q", "origin", "main")
    assert pushed.returncode == 0
    assert "600 changed lines of code" in pushed.stdout + pushed.stderr


def test_the_folder_comes_beside_the_single_file_and_the_settings_stay(bare_repo: Repo) -> None:
    bare_repo.configure(limits={"STATUS.md": 3})
    settings = (bare_repo.path / ".home-keeper/config.json").read_bytes()
    install_the_single_file(bare_repo)
    bare_repo.keeper("install", ".")
    assert "commands.py" in list_modules(bare_repo)
    assert list_modules(bare_repo) == sorted(path.name for path in MODULES.glob("*.py"))
    assert (bare_repo.path / ".home-keeper/config.json").read_bytes() == settings
    assert bare_repo.run(sys.executable, COPY, "check").returncode == 0


@pytest.mark.parametrize("tool", ["claude", "codex"])
def test_a_handoff_that_the_single_file_saved_is_picked_up(repo: Repo, tool: str) -> None:
    repo.configure(handoff={"pick_up": True})
    install_the_single_file(repo)
    window = Window(repo, tool)
    event = {"hook_event_name": "SessionStart", "source": "startup", "session_id": "s1", "cwd": str(repo.path)}
    started = window.run(sys.executable, COPY, "hook", stdin=json.dumps(event))
    given, mark = "The shed\n\nNext: paint the door.\n", {SESSION_OF_A_COMMAND[tool]: "s1"}
    saved = window.run(sys.executable, COPY, "handoff", "save", stdin=given, env=mark)
    assert (started.returncode, saved.returncode) == (0, 0), saved.stderr

    repo.keeper("install", ".")
    assert "waiting" in window.handoff("list").stdout
    told = window.clear("s2")
    window.close()
    assert told.agent.startswith("Handoff: The shed\n")
    assert "Next: paint the door." in told.agent


# What an install leaves


def make_source(repo: Repo) -> Path:
    """
    The skill's folder of another version, which a test can change.
    """
    source = repo.path.parent / "newer"
    shutil.copytree(SCRIPT.parent, source, ignore=shutil.ignore_patterns("__pycache__"))
    return source / "home_keeper.py"


def read_copy(repo: Repo) -> dict[str, bytes]:
    folder = repo.path / ".home-keeper"
    return {path.relative_to(folder).as_posix(): path.read_bytes() for path in folder.rglob("*") if path.is_file()}


def show_status(repo: Repo) -> str:
    return repo.run("git", "status", "--porcelain", "--untracked-files=all").stdout


def test_a_module_that_a_newer_version_does_not_have_goes(bare_repo: Repo) -> None:
    bare_repo.keeper("install", ".")
    first = read_copy(bare_repo)
    for left in ("old_job.py", "jobs/older.py", "__pycache__/old_job.cpython-39.pyc"):
        bare_repo.write(f"{COPIED_MODULES}/{left}", "x = 1\n")
    bare_repo.keeper("install", ".")
    assert read_copy(bare_repo) == first


def test_a_package_among_the_modules_comes_along_without_a_cache(bare_repo: Repo) -> None:
    source = make_source(bare_repo)
    (source.parent / "keeper/jobs/__pycache__").mkdir(parents=True)
    (source.parent / "keeper/jobs/one.py").write_text("x = 1\n", encoding="utf-8")
    (source.parent / "keeper/jobs/__pycache__/one.cpython-39.pyc").write_bytes(b"x")
    assert bare_repo.run(sys.executable, str(source), "install", ".").returncode == 0
    assert {"jobs", "jobs/one.py"} <= set(list_modules(bare_repo))
    assert "jobs/__pycache__" not in list_modules(bare_repo)


def test_an_install_from_its_own_copy_changes_nothing_and_says_so(bare_repo: Repo) -> None:
    bare_repo.keeper("install", ".")
    first = read_copy(bare_repo)
    done = bare_repo.run(sys.executable, COPY, "install", ".")
    assert done.returncode == 0
    assert read_copy(bare_repo) == first
    assert "Copied" not in done.stdout
    assert "Nothing was copied" in done.stdout
    assert str(bare_repo.path / ".home-keeper/config.json") in done.stdout


@pytest.mark.skipif(WINDOWS, reason="Windows has no such mode")
def test_a_copy_that_can_be_started_by_its_name_stays_so(bare_repo: Repo) -> None:
    bare_repo.keeper("install", ".")
    (bare_repo.path / COPY).chmod(0o755)
    bare_repo.keeper("install", ".")
    assert (bare_repo.path / COPY).stat().st_mode & 0o777 == 0o755


def test_install_names_both_parts_to_commit(bare_repo: Repo) -> None:
    done = bare_repo.keeper("install", ".")
    (line,) = (line for line in done.stdout.splitlines() if "Commit both" in line)
    assert COPY in line
    assert COPIED_MODULES in line
    assert "Git ignores" not in done.stdout


@pytest.mark.parametrize(("ignored", "is_said"), [("keeper/", True), (".home-keeper/", False)])
def test_install_says_that_git_leaves_out_only_the_modules(bare_repo: Repo, ignored: str, is_said: bool) -> None:
    bare_repo.write(".gitignore", f"{ignored}\n")
    done = bare_repo.keeper("install", ".")
    assert (f"git add --force {COPIED_MODULES}" in done.stdout) == is_said


# An install that stops halfway

# Stops the script right before one of its renames: as a person does with Ctrl-C, or at once, as when the power goes.
STOPPED = """
import os, pathlib, runpy, sys
step, how = int(sys.argv[1]), sys.argv[2]
sys.argv = sys.argv[3:]
steps = []

def stop_at(does):
    def rename(*args):
        steps.append(does)
        if len(steps) == step:
            if how == "killed":
                os._exit(9)
            raise KeyboardInterrupt
        return does(*args)
    return rename

pathlib.Path.rename = stop_at(pathlib.Path.rename)
pathlib.Path.replace = stop_at(pathlib.Path.replace)
runpy.run_path(sys.argv[0], run_name="__main__")
"""


def install_and_stop(repo: Repo, step: int, how: str) -> None:
    source = make_source(repo)
    with (source.parent / "keeper/commands.py").open("a", encoding="utf-8") as file:
        file.write("# newer\n")
    with source.open("a", encoding="utf-8") as file:
        file.write("# newer\n")
    done = repo.run(sys.executable, "-c", STOPPED, str(step), how, str(source), "install", ".")
    assert done.returncode != 0
    assert how == "killed" or "KeyboardInterrupt" in done.stderr


def check_it_works(repo: Repo) -> None:
    repo.configure()
    repo.write("STATUS.md", "word " * 11)
    done = repo.run(sys.executable, COPY, "check")
    assert done.returncode == 1
    assert "STATUS.md is 11 words" in done.stdout


@pytest.mark.parametrize(("before", "step"), [("file", 1), ("file", 2), ("folder", 1), ("folder", 2), ("folder", 3)])
def test_an_install_that_the_person_stops_leaves_the_copy_that_was_there(
    bare_repo: Repo, before: str, step: int
) -> None:
    if before == "file":
        install_the_single_file(bare_repo)
    else:
        bare_repo.keeper("install", ".")
    first = read_copy(bare_repo)
    install_and_stop(bare_repo, step, "stopped")
    assert read_copy(bare_repo) == first
    check_it_works(bare_repo)


@pytest.mark.parametrize("step", [1, 2])
def test_an_install_over_the_single_file_that_is_killed_leaves_a_copy_that_works(bare_repo: Repo, step: int) -> None:
    install_the_single_file(bare_repo)
    install_and_stop(bare_repo, step, "killed")
    assert (bare_repo.path / COPY).read_bytes() == read_the_single_file()
    check_it_works(bare_repo)
    assert "installing-" not in show_status(bare_repo)


def test_what_a_killed_install_left_goes_after_a_day(bare_repo: Repo) -> None:
    install_the_single_file(bare_repo)
    install_and_stop(bare_repo, 1, "killed")
    (left,) = (bare_repo.path / ".home-keeper").glob("installing-*")
    bare_repo.keeper("install", ".")
    assert left.exists()  # another one may be at work in it
    os.utime(left, (0, 0))
    bare_repo.keeper("install", ".")
    assert not left.exists()


@NEEDS_CLOSED_FILES
def test_an_install_that_cannot_read_a_module_leaves_the_copy_that_was_there(bare_repo: Repo) -> None:
    bare_repo.keeper("install", ".")
    first = read_copy(bare_repo)
    source = make_source(bare_repo)
    closed = source.parent / "keeper/newer.py"
    closed.touch(0o000)
    assert bare_repo.run(sys.executable, str(source), "install", ".").returncode == 1
    assert read_copy(bare_repo) == first
    check_it_works(bare_repo)


# A copy that is a link


@NEEDS_LINKS
@pytest.mark.parametrize("linked", [COPY, COPIED_MODULES])
@pytest.mark.parametrize("is_there", [True, False], ids=["to something", "to nothing"])
def test_a_copy_that_is_a_link_stays_and_so_does_what_it_points_to(
    bare_repo: Repo, linked: str, is_there: bool
) -> None:
    shared = bare_repo.path.parent / "shared"
    if is_there:
        shared.mkdir()
        (shared / "home_keeper.py").write_text("print('mine')\n", encoding="utf-8")
    link = bare_repo.path / linked
    link.parent.mkdir()
    link.symlink_to(shared / "home_keeper.py" if linked == COPY else shared)
    done = bare_repo.keeper("install", ".")
    assert done.returncode == 0
    assert f"Left {link} as it is" in done.stdout
    assert "Copied" not in done.stdout
    assert link.is_symlink()
    assert {path.name for path in link.parent.iterdir()} == {link.name, "config.json"}
    if is_there:
        assert [path.name for path in shared.iterdir()] == ["home_keeper.py"]
        assert (shared / "home_keeper.py").read_text(encoding="utf-8") == "print('mine')\n"
    assert (bare_repo.path / ".git/hooks/pre-commit").exists()


@NEEDS_LINKS
def test_a_settings_folder_that_is_a_link_gets_the_copy_as_before(bare_repo: Repo) -> None:
    shared = bare_repo.path.parent / "shared"
    shared.mkdir()
    (bare_repo.path / ".home-keeper").symlink_to(shared)
    assert bare_repo.keeper("install", ".").returncode == 0
    assert (shared / "keeper").is_dir()
    check_it_works(bare_repo)


# A folder of modules that is missing or broken


def take_away(folder: Path) -> None:
    shutil.rmtree(folder)


def cut_a_module(folder: Path) -> None:
    file = folder / "commands.py"
    file.write_bytes(file.read_bytes()[:5_000])


def empty_a_module(folder: Path) -> None:
    (folder / "commands.py").write_bytes(b"")


@pytest.fixture(params=[take_away, cut_a_module, empty_a_module])
def broken(repo: Repo, names: Path, request: pytest.FixtureRequest) -> Repo:
    repo.configure(rules={"names": True}, review={"before_push": True})
    repo.keeper("install", ".")
    repo.commit()
    request.param(repo.path / COPIED_MODULES)
    return repo


def check_it_is_said_once(done: subprocess.CompletedProcess[str], what: str) -> None:
    (line,) = (line for line in (done.stdout + done.stderr).splitlines() if line)
    assert line.startswith(f"home-keeper: {what}, because its folder ")
    assert "is missing or broken" in line
    assert "Install home-keeper again, or get that folder back from Git." in line


def test_with_broken_modules_a_commit_goes_through_and_says_so_once(broken: Repo) -> None:
    broken.write("STATUS.md", "word " * 11)
    broken.git("add", "STATUS.md")
    done = broken.run("git", "commit", "-q", "-m", "For Blue Heron")
    assert done.returncode == 0
    check_it_is_said_once(done, "this commit wasn't checked")


@pytest.mark.parametrize("left", ["pre-commit", "commit-msg"])
def test_with_broken_modules_the_only_hook_that_is_there_says_it(broken: Repo, left: str) -> None:
    other = {"pre-commit": "commit-msg", "commit-msg": "pre-commit"}[left]
    (broken.path / ".git/hooks" / other).unlink()
    done = broken.run("git", "commit", "-q", "--allow-empty", "-m", "x")
    assert done.returncode == 0
    check_it_is_said_once(done, "this commit wasn't checked")


def test_with_broken_modules_a_push_goes_on(broken: Repo) -> None:
    server = str(broken.path.parent / "server.git")
    broken.git("init", "-q", "--bare", server)
    done = broken.run("git", "push", "-q", server, "main")
    assert done.returncode == 0
    check_it_is_said_once(done, "this push wasn't looked at")


def test_with_broken_modules_a_hook_of_an_agent_holds_nothing_up(broken: Repo) -> None:
    """
    Any code but 0 and 2 lets the agent go on, and shows the person the first line of the error.
    """
    done = broken.run(sys.executable, COPY, "hook", stdin="{}")
    assert done.returncode == 1
    check_it_is_said_once(done, "this wasn't checked")


def test_with_broken_modules_a_check_by_hand_fails(broken: Repo) -> None:
    done = broken.run(sys.executable, COPY, "check")
    assert done.returncode == 2
    check_it_is_said_once(done, "it can't start")


# Python's cache


@pytest.fixture
def temporary(bare_repo: Repo) -> Path:
    folder = bare_repo.path.parent / "temporary"
    folder.mkdir()
    bare_repo.env["TMPDIR"] = str(folder)
    return folder


def find_cached(folder: Path) -> list[Path]:
    return [path for path in folder.rglob("*.pyc") if path.name.startswith("commands.")]


@NEEDS_CACHE
def test_the_cache_is_outside_the_project_and_only_this_person_can_write_there(
    bare_repo: Repo, temporary: Path
) -> None:
    bare_repo.keeper("install", ".")
    bare_repo.commit()
    bare_repo.run(sys.executable, COPY, "check")
    bare_repo.run(sys.executable, COPY, "hook", stdin='{"hook_event_name": "Stop"}')
    bare_repo.git("commit", "-q", "--allow-empty", "-m", "x")
    assert show_status(bare_repo) == ""
    assert not list(bare_repo.path.rglob("*.pyc"))
    (cache,) = temporary.iterdir()
    assert cache.stat().st_mode & 0o777 == 0o700
    assert find_cached(cache)


@NEEDS_CACHE
def test_a_cache_that_others_can_write_to_is_never_run(bare_repo: Repo, temporary: Path) -> None:
    bare_repo.keeper("install", ".")
    bare_repo.run(sys.executable, COPY, "list")
    (cache,) = temporary.iterdir()
    planted = marshal.dumps(compile("def main():\n    print('planted')\n    return 0\n", "x", "exec"))
    (file,) = (file for file in find_cached(cache) if str(bare_repo.path) in str(file))
    file.write_bytes(file.read_bytes()[:16] + planted)
    assert "planted" in bare_repo.run(sys.executable, COPY, "list").stdout  # so this is where it would be run from
    for mode in (0o770, 0o707):
        cache.chmod(mode)
        done = bare_repo.run(sys.executable, COPY, "list")
        assert (done.returncode, "planted" in done.stdout) == (0, False)


def in_the_project(repo: Repo, temporary: Path) -> Path:
    (repo.path / "tmp").mkdir()
    return repo.path / "tmp"


def nowhere(repo: Repo, temporary: Path) -> Path:
    return temporary / "gone"


def a_link(repo: Repo, temporary: Path) -> Path:
    (temporary / f"home-keeper-{os.getuid()}").symlink_to(repo.path.parent)
    return temporary


@NEEDS_CACHE
@pytest.mark.parametrize("find_place", [in_the_project, nowhere, a_link])
def test_without_a_safe_place_there_is_no_cache(
    bare_repo: Repo, temporary: Path, find_place: Callable[[Repo, Path], Path]
) -> None:
    bare_repo.env["TMPDIR"] = str(find_place(bare_repo, temporary))
    assert bare_repo.keeper("install", ".").returncode == 0
    assert bare_repo.run(sys.executable, COPY, "list").returncode == 0
    assert not find_cached(bare_repo.path.parent)


@NEEDS_CACHE
@pytest.mark.parametrize(("start", "command"), [("deep/er", ["check"]), ("../temporary", ["install", "../repo"])])
def test_the_cache_is_never_in_the_project_that_a_command_is_about(
    bare_repo: Repo, temporary: Path, start: str, command: list[str]
) -> None:
    """
    Started with the script of the skill, so neither its own folder nor the one that the person is in says it.
    """
    bare_repo.configure()
    bare_repo.write("deep/er/shelf.py", "a = 1\n")
    bare_repo.env["TMPDIR"] = str(in_the_project(bare_repo, temporary))
    there = Repo(bare_repo.path / start)
    there.env = bare_repo.env
    done = there.keeper(*command)
    assert done.returncode == 0, done.stderr
    assert not list((bare_repo.path / "tmp").iterdir())
