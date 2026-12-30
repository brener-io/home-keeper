"""
A try-out that starts, is looked at and goes away again, beside a project that must not notice it.
"""

from __future__ import annotations

import datetime
import os
import shutil
import signal
import subprocess
import sys
import unicodedata
from collections.abc import Callable, Iterator
from pathlib import Path

import pytest
from conftest import SCRIPT, Repo
from programs import NEEDS_CLOSED_FILES, NEEDS_LINKS, WINDOWS

NEEDS_KILL = pytest.mark.skipif(WINDOWS, reason="No sh in the place of git: unproven what a stop halfway leaves here")

Seen = dict[str, object]


@pytest.fixture
def project(tmp_path: Path) -> Repo:
    """
    A project with spaces in its name, hooks and settings of its own, and work that isn't committed. It has a folder of
    its own around it.
    """
    path = tmp_path.resolve() / "work" / "my own notes"
    path.mkdir(parents=True)
    repo = Repo(path)
    repo.git("init", "-q", "-b", "main")
    repo.write("AGENTS.md", "# Rules\n")
    repo.write("docs/plan.md", "word " * 50)
    repo.write(".claude/settings.json", '{"hooks": {}}\n')
    repo.write(".codex/hooks.json", "{}\n")
    repo.write(".gitignore", "*.log\n")
    repo.commit()
    for name in ("pre-commit", "post-checkout", "post-commit", "reference-transaction"):
        repo.write(f".git/hooks/{name}", f"#!/bin/sh\necho {name} >>'{path.parent.parent}/ran'\n")
        (path / ".git/hooks" / name).chmod(0o755)
    repo.write("AGENTS.md", "# Rules\n\nHalf a tho")
    repo.write("staged.md", "x")
    repo.git("add", "staged.md")
    repo.write("loose.md", "x")
    (path.parent.parent / "ran").unlink(missing_ok=True)
    return repo


def look(repo: Repo) -> Seen:
    """
    All that is there, in the project and beside it, but for the objects that only Git's own clean-up may delete, and a
    list of packed refs that names none: Git 2.43 leaves one after it deleted a branch, and 2.50 doesn't.
    """
    seen: Seen = {}
    for path in sorted(repo.path.parent.rglob("*")):
        name = path.relative_to(repo.path.parent).as_posix()
        if "/.git/" in name and "/objects/" in name:
            continue
        if path.name == "packed-refs" and all(line.startswith(b"#") for line in path.read_bytes().splitlines()):
            continue
        seen[name] = None if path.is_dir() else (path.read_bytes(), path.stat().st_mode)
        if path.is_file() and "/.git/" not in name:
            seen[f"{name}, when"] = path.stat().st_mtime_ns
    return seen


def look_at_own_folder(repo: Repo) -> Seen:
    """
    Without what a try-out may add while it is there: its branches, its mark, and what Git keeps about its folder.
    """
    extra = ("/refs/heads/", "/refs/home-keeper", "/.git/worktrees")
    own = f"{repo.path.name}/"
    return {
        name: what for name, what in look(repo).items() if name.startswith(own) and not any(p in name for p in extra)
    }


def read(repo: Repo, *args: str) -> str:
    done = repo.run("git", *args)
    assert done.returncode == 0, done.stderr
    return done.stdout.strip()


def find_mark(repo: Repo) -> str:
    """
    What the names of the try-out end with. Git knows it, also when the day has changed since. Before a start: today.
    """
    found = read(repo, "for-each-ref", "--format=%(refname)", "refs/home-keeper")
    return found.rpartition("-try-out-")[2] or datetime.date.today().isoformat()


def name_branch(repo: Repo) -> str:
    return f"home-keeper-try-out-{find_mark(repo)}"


def name_start(repo: Repo) -> str:
    return f"before-home-keeper-{find_mark(repo)}"


def find_folder(repo: Repo) -> Path:
    return repo.path.parent / f"{repo.path.name}-{name_branch(repo)}"


def quietly(repo: Repo, *args: str) -> None:
    """
    Without the project's own hooks, which write down that they ran.
    """
    repo.git("-c", "core.hooksPath=/dev/null", *args)


def list_branches(repo: Repo) -> list[str]:
    return read(repo, "for-each-ref", "--format=%(refname:short)", "refs/heads").splitlines()


def start(repo: Repo) -> str:
    done = repo.keeper("try-out", "start")
    assert (done.returncode, done.stderr) == (0, "")
    return done.stdout


def remove(repo: Repo, *more: str, env: dict[str, str] | None = None) -> subprocess.CompletedProcess[str]:
    return repo.keeper("try-out", "remove", *more, env=env)


# Starting


def test_it_starts_in_a_folder_and_on_a_branch_of_its_own(project: Repo) -> None:
    first, commit = look_at_own_folder(project), read(project, "rev-parse", "HEAD")
    said = start(project)
    folder = find_folder(project)
    assert list_branches(project) == [name_start(project), name_branch(project), "main"]
    assert read(project, "rev-parse", name_start(project)) == commit
    assert read(project, "-C", str(folder), "branch", "--show-current") == name_branch(project)
    assert project.at(folder).run(sys.executable, ".home-keeper/home_keeper.py", "check").returncode == 0
    assert "Leave out personal details" in (folder / "AGENTS.md").read_text(encoding="utf-8")
    assert read(project, "-C", str(folder), "status", "--porcelain") == ""  # all of the setup is one commit
    assert read(project, "rev-list", "--count", f"{name_start(project)}..{name_branch(project)}") == "1"
    assert look_at_own_folder(project) == first
    assert not (project.path.parent.parent / "ran").exists()  # none of the project's own hooks
    for named in (str(folder), name_branch(project), name_start(project)):
        assert named in said


def test_it_names_the_files_that_are_not_part_of_it(project: Repo) -> None:
    said = start(project)
    about = said[said.index("Not part of") :]
    assert all(f"  - {name}\n" in about for name in ("AGENTS.md", "staged.md", "loose.md"))
    assert "docs/plan.md" not in about
    assert not (find_folder(project) / "loose.md").exists()


def test_a_long_list_of_those_files_is_cut_and_says_how_to_see_all_of_it(project: Repo) -> None:
    for number in range(40):
        project.write(f"many/{number}.txt", "x")
    said = start(project)
    assert "43 files" in said
    more = next(line for line in said.splitlines() if "and 23 more" in line)
    seen = project.run_line(more.partition(": ")[2]).stdout
    assert all(f"many/{number}.txt" in seen for number in range(40))


@pytest.mark.parametrize("flag", ["--skip-worktree", "--assume-unchanged"])
def test_it_also_names_a_file_that_git_was_told_to_overlook(project: Repo, flag: str) -> None:
    project.git("update-index", flag, "docs/plan.md", ".gitignore")
    project.write("docs/plan.md", "mine")
    said = start(project)
    assert "  - docs/plan.md\n" in said
    assert "  - .gitignore\n" not in said  # because nobody changed it


@pytest.mark.parametrize("taken", ["branch", "tag"])
def test_a_name_that_is_taken_gets_a_number_and_stays_as_it_was(project: Repo, taken: str) -> None:
    project.git("commit", "-q", "--allow-empty", "--no-verify", "-m", "newer")
    name = name_start(project)
    project.git(taken, name, "HEAD~1")
    first = look(project)
    start(project)
    assert name_start(project) == f"{name}-2"
    assert read(project, "rev-parse", f"{name}-2") == read(project, "rev-parse", "HEAD")
    assert remove(project, "--apply").returncode == 0
    assert look(project) == first


def test_a_folder_that_is_there_already_is_left_and_the_new_one_gets_a_number(project: Repo) -> None:
    folder = find_folder(project)
    folder.mkdir()
    (folder / "mine.txt").write_text("mine", encoding="utf-8")
    first = look(project)
    start(project)
    assert find_folder(project).name == f"{folder.name}-2"
    assert remove(project, "--apply").returncode == 0
    assert look(project) == first


def test_a_second_start_shows_the_one_that_is_there(project: Repo) -> None:
    start(project)
    first = look(project)
    said = start(project)
    assert "There is a try-out here already" in said
    assert str(find_folder(project)) in said
    assert "home-keeper is set up in it" in said
    assert look(project) == first
    assert "There is a try-out here already" in start(project.at(find_folder(project)))


def test_a_branch_of_the_person_with_such_a_name_is_no_try_out(project: Repo) -> None:
    """
    Such as the one that somebody else pushed, and that they worked on since.
    """
    branch, first_start = name_branch(project), name_start(project)
    quietly(project, "stash", "-q", "--include-untracked")
    quietly(project, "switch", "-q", "-c", branch)
    quietly(project, "commit", "-q", "--allow-empty", "-m", "Mine")
    quietly(project, "switch", "-q", "main")
    project.git("branch", first_start)
    first = look(project)
    for command in (["try-out"], ["try-out", "remove"], ["try-out", "remove", "--apply", "--lose-changes"]):
        assert "There is no try-out here" in project.keeper(*command).stdout
    assert look(project) == first
    start(project)
    assert name_branch(project) == f"{branch}-2"
    assert remove(project, "--apply").returncode == 0
    assert look(project) == first


def test_a_folder_of_the_person_with_such_a_name_is_no_try_out(project: Repo) -> None:
    """
    So what home-keeper keeps for them goes in the project's own folder, as in every other worktree.
    """
    own = project.path.parent / f"mine-{name_branch(project)}"
    quietly(project, "worktree", "add", "-q", str(own), "-b", name_branch(project))
    there = project.at(own)
    there.write("docs/mine.md", "mine")
    assert there.keeper("remove", "docs/mine.md").returncode == 0
    assert list((project.path / ".home-keeper/work/cleaned").iterdir())
    assert not (own / ".home-keeper").exists()


def test_without_a_commit_it_does_not_start(bare_repo: Repo) -> None:
    bare_repo.write("AGENTS.md", "x")
    first = look(bare_repo)
    done = bare_repo.keeper("try-out", "start")
    assert (done.returncode, done.stdout) == (2, "")
    assert "has no commit yet" in done.stderr
    assert "Commit your work first" in done.stderr
    assert look(bare_repo) == first


def test_without_a_branch_it_does_not_start(project: Repo) -> None:
    quietly(project, "checkout", "-q", "--detach")
    first = look(project)
    done = project.keeper("try-out", "start")
    assert (done.returncode, done.stdout) == (2, "")
    assert "not on a branch" in done.stderr
    assert "git switch" in done.stderr
    assert look(project) == first


def test_a_project_with_home_keeper_has_nothing_to_try(project: Repo) -> None:
    project.keeper("install", ".", "--without-hooks")
    refuse_a_second_home_keeper(project)


def test_nor_has_one_with_home_keeper_only_in_its_last_commit(project: Repo) -> None:
    project.keeper("install", ".", "--without-hooks")
    project.git("add", "-A")
    quietly(project, "commit", "-q", "-m", "x")
    shutil.rmtree(project.path / ".home-keeper")
    refuse_a_second_home_keeper(project)


def refuse_a_second_home_keeper(project: Repo) -> None:
    done = project.keeper("try-out", "start")
    assert done.returncode == 2
    assert "in this project already" in done.stderr
    assert list_branches(project) == ["main"]


def test_without_a_name_for_the_commits_it_says_so_before_it_makes_anything(project: Repo) -> None:
    for name in [name for name in project.env if name.startswith(("GIT_AUTHOR", "GIT_COMMITTER"))]:
        del project.env[name]
    project.git("config", "user.useConfigOnly", "true")
    first = look(project)
    done = project.keeper("try-out", "start")
    assert done.returncode == 2
    assert "user.name" in done.stderr
    assert look(project) == first


@pytest.mark.parametrize("name", ["GIT_DIR", "GIT_WORK_TREE", "GIT_INDEX_FILE"])
@pytest.mark.parametrize("command", [["start"], ["remove", "--apply"], ["compare"], ["result"], ["send"], []])
def test_settings_that_send_git_to_another_folder_stop_it(project: Repo, name: str, command: list[str]) -> None:
    """
    With one of these, a commit in the separate folder would land in the person's own.
    """
    first = look(project)
    places = {"GIT_DIR": ".git", "GIT_WORK_TREE": ".", "GIT_INDEX_FILE": ".git/index"}
    done = project.keeper("try-out", *command, env={name: str(project.path / places[name])})
    assert done.returncode == 2
    assert name in done.stderr
    assert look(project) == first


def test_a_private_name_that_is_fine_in_a_try_out_is_fine_in_the_project(project: Repo) -> None:
    """
    The person says it once. Without a Git server a project goes by its folder, and a try-out has one of its own.
    """
    names = project.path.parent / "names.txt"
    names.write_text("Blue Heron\n", encoding="utf-8")
    project.git("config", "home-keeper.names", str(names))
    start(project)
    there = project.at(find_folder(project))
    there.configure(mode="warn", rules={"names": True})
    there.write("birds.md", "Ask Blue Heron.\n")
    held = there.check_staged()
    assert held.returncode == 1
    assert f'"fine 1 in {project.path.name}"' in held.stdout
    said = there.apart("fine", "1")
    assert (said.returncode, said.stderr) == (0, "")
    assert f"Fine in {project.path.name} from now on" in said.stdout
    assert there.check_staged().returncode == 0
    other = project.at(project.path.parent / "other")
    quietly(there, "commit", "-qm", "x")
    quietly(project, "worktree", "add", "-q", str(other.path), "-b", "other", name_branch(project))
    other.write("more.md", "Ask Blue Heron again.\n")
    assert other.check_staged().returncode == 0


def test_settings_of_git_that_would_leave_something_behind_do_not(project: Repo) -> None:
    for name, value in {
        "branch.autoSetupMerge": "always",  # writes down which branch the new one follows
        "branch.autoSetupRebase": "always",
        "worktree.useRelativePaths": "true",  # changes the settings of the whole project
        "core.logAllRefUpdates": "always",
    }.items():
        project.git("config", name, value)
    first = look(project)
    start(project)
    assert look_at_own_folder(project)[f"{project.path.name}/.git/config"] == first[f"{project.path.name}/.git/config"]
    assert remove(project, "--apply").returncode == 0
    assert look(project) == first


def test_a_project_that_ignores_the_copy_still_gets_all_of_it(project: Repo) -> None:
    project.write(".gitignore", "*.log\nkeeper/\n.home-keeper/\n")
    quietly(project, "commit", "-qam", "x")
    start(project)
    held = read(project, "ls-tree", "-r", "--name-only", name_branch(project), ".home-keeper").splitlines()
    assert {".home-keeper/config.json", ".home-keeper/home_keeper.py", ".home-keeper/keeper/git.py"} <= {*held}
    assert not [path for path in held if path.startswith(".home-keeper/work")]


def test_a_project_of_which_git_shows_only_a_part_gets_all_of_it(project: Repo) -> None:
    quietly(project, "sparse-checkout", "set", "docs")
    first = look(project)
    start(project)
    assert ".home-keeper/config.json" in read(project, "ls-tree", "-r", "--name-only", name_branch(project))
    assert remove(project, "--apply").returncode == 0
    assert look(project) == first


def test_from_a_worktree_inside_the_project_it_still_comes_beside_the_project(project: Repo) -> None:
    quietly(project, "worktree", "add", "-q", "trees/side", "-b", "side")
    side = project.at(project.path / "trees/side")
    first = look(project)
    start(side)
    assert find_folder(project).is_dir()
    assert "try-out" not in read(project, "status", "--porcelain", "--untracked-files=all")
    assert remove(side, "--apply").returncode == 0
    assert look(project) == first


def test_a_submodule_gets_it_beside_the_project_that_it_is_in(tmp_path: Path, project: Repo) -> None:
    around = tmp_path.resolve() / "other" / "whole"
    around.mkdir(parents=True)
    whole = project.at(around)
    whole.git("init", "-q", "-b", "main")
    whole.git("-c", "protocol.file.allow=always", "submodule", "--quiet", "add", str(project.path), "part")
    whole.commit()
    first = look(whole)
    part = project.at(around / "part")
    start(part)
    assert (around.parent / f"whole-{name_branch(project)}/.home-keeper/config.json").is_file()
    assert read(whole, "status", "--porcelain", "--ignore-submodules=none") == ""
    assert remove(part, "--apply").returncode == 0
    assert look(whole) == first


@NEEDS_CLOSED_FILES
def test_where_no_folder_can_be_made_nothing_is_left(project: Repo) -> None:
    first = look(project)
    project.path.parent.chmod(0o555)
    try:
        done = project.keeper("try-out", "start")
    finally:
        project.path.parent.chmod(0o755)
    assert (done.returncode, done.stdout) == (2, "")
    assert str(find_folder(project)) in done.stderr
    assert "Nothing of it is left" in done.stderr
    assert "sandbox" in done.stderr
    assert look(project) == first


def test_a_commit_that_can_not_be_signed_is_not_blamed_on_a_sandbox(project: Repo) -> None:
    project.git("config", "commit.gpgSign", "true")
    project.git("config", "gpg.program", "false")
    first = look(project)
    done = project.keeper("try-out", "start")
    assert done.returncode == 2
    assert "sign" in done.stderr
    assert "sandbox" not in done.stderr
    assert look(project) == first


def test_a_mistake_in_home_keeper_shows_where_it_is_and_leaves_nothing(tmp_path: Path, project: Repo) -> None:
    broken = tmp_path / "broken"
    shutil.copytree(SCRIPT.parent, broken)
    with (broken / "keeper/install.py").open("a", encoding="utf-8") as file:
        file.write("\n\ndef put_files(root):\n    raise TypeError('a mistake')\n")
    first = look(project)
    done = project.run(sys.executable, "-B", str(broken / "home_keeper.py"), "try-out", "start")
    assert "Traceback" in done.stderr
    assert "TypeError: a mistake" in done.stderr
    assert look(project) == first


PLAN = '{"notes": [{"note": "docs/plan.md", "do": "shorten", "words": 20}]}'


def test_it_keeps_the_plan_that_the_person_said_yes_to(project: Repo) -> None:
    """
    In the folder of the try-out, so that a later session can go on with it and nothing stays when it is removed.
    """
    before = look(project)
    first = look_at_own_folder(project)
    file = project.path.parent.parent / "plan.json"
    file.write_text(PLAN, encoding="utf-8")
    done = project.keeper("try-out", "start", "--plan", str(file))
    assert (done.returncode, done.stderr) == (0, "")
    file.unlink()
    said = next(line for line in project.keeper("try-out").stdout.splitlines() if line.startswith("  its plan: "))
    kept = Path(said.removeprefix("  its plan: "))
    assert kept.read_text(encoding="utf-8") == PLAN
    assert find_folder(project) in kept.parents
    assert read(project, "-C", str(find_folder(project)), "status", "--porcelain") == ""
    assert look_at_own_folder(project) == first
    assert remove(project, "--apply").returncode == 0  # the plan is no work of the person
    assert look(project) == before


@pytest.mark.parametrize("text", [None, "{", PLAN.replace("20", "2000")], ids=["no file", "no plan", "doesn't fit"])
def test_with_a_plan_that_does_not_fit_nothing_is_made(project: Repo, text: str | None) -> None:
    first = look(project)
    file = project.path.parent.parent / "plan.json"
    if text:
        file.write_text(text, encoding="utf-8")
    done = project.keeper("try-out", "start", "--plan", str(file))
    assert (done.returncode, done.stdout) == (2, "")
    assert "plan" in done.stderr
    assert look(project) == first


# How far it is


def test_without_a_try_out_it_says_how_to_start_one(project: Repo) -> None:
    first = look(project)
    done = project.keeper("try-out")
    assert done.returncode == 0
    assert "There is no try-out here" in done.stdout
    assert "try-out start" in done.stdout
    assert remove(project, "--apply").stdout == done.stdout
    assert look(project) == first


def test_it_shows_how_far_a_try_out_is_from_git_alone(project: Repo) -> None:
    start(project)
    there = project.at(find_folder(project))
    there.write("docs/plan.md", "word " * 5)
    quietly(there, "commit", "-qam", "Shorten the plan")
    there.write("docs/new.md", "x")
    first = look(project)
    for place in (project, there):
        said = place.keeper("try-out").stdout
        assert "home-keeper is set up in it" in said
        assert "  - Shorten the plan\n" in said
        assert "  - docs/new.md\n" in said
    assert look(project) == first
    assert not (project.path / ".home-keeper").exists()


def test_what_home_keeper_does_in_it_stays_in_it(project: Repo) -> None:
    """
    In other worktrees it keeps things in the project's own folder, because a worktree goes one day.
    """
    first = look_at_own_folder(project)
    start(project)
    there = project.at(find_folder(project))
    there.set_home(project.path.parent.parent / "home")
    there.write("docs/mine.md", "mine")
    for command in (["check"], ["list"], ["skills"], ["cost"], ["review", "status"], ["remove", "docs/mine.md"]):
        assert there.keeper(*command).returncode == 0, command
    assert look_at_own_folder(project) == first
    assert "docs/mine.md" in there.keeper("undo").stdout
    done = remove(project, "--apply")
    assert done.returncode == 1
    assert "that home-keeper kept there itself" in done.stdout


@pytest.mark.parametrize("command", [["install", "."], ["hooks", "claude", "--write"], ["hooks", "codex", "--write"]])
def test_no_hook_can_be_added_from_inside_it(project: Repo, command: list[str]) -> None:
    """
    Git's hooks are in one folder for all worktrees, so one from here would run in the person's own folder too.
    """
    start(project)
    there = project.at(find_folder(project))
    there.keeper("list")  # which makes the work folder
    first = look(project)
    done = there.keeper(*command)
    assert (done.returncode, done.stdout) == (2, "")
    assert "this is the folder of a try-out" in done.stderr
    assert look(project) == first
    assert there.keeper("install", ".", "--without-hooks").returncode == 0
    assert there.keeper("hooks", "claude").returncode == 0


# Removing


def test_it_goes_after_a_yes_and_the_project_is_as_it_was(project: Repo) -> None:
    first = look(project)
    start(project)
    there = look(project)
    done = remove(project)
    assert done.returncode == 0
    assert all(named in done.stdout for named in (str(find_folder(project)), name_branch(project), name_start(project)))
    assert "try-out remove --apply" in done.stdout
    assert look(project) == there
    done = remove(project, "--apply")
    assert (done.returncode, done.stderr) == (0, "")
    assert "removed" in done.stdout
    assert look(project) == first
    assert not (project.path.parent.parent / "ran").exists()


def test_a_project_that_was_worked_in_meanwhile_keeps_all_of_that(project: Repo) -> None:
    start(project)
    quietly(project, "commit", "-qam", "Meanwhile")
    project.write("later.md", "x")
    commit = read(project, "rev-parse", "HEAD")
    assert remove(project, "--apply").returncode == 0
    assert read(project, "rev-parse", "main") == commit
    assert (project.path / "later.md").exists()
    assert list_branches(project) == ["main"]


def change_a_file(there: Repo) -> str:
    there.write("docs/plan.md", "mine")
    return "docs/plan.md"


def add_a_file(there: Repo) -> str:
    there.write("mine.md", "mine")
    return "mine.md"


def add_an_ignored_file(there: Repo) -> str:
    there.write("mine.log", "mine")
    return "mine.log"


def change_a_file_that_git_overlooks(there: Repo) -> str:
    there.git("update-index", "--assume-unchanged", "docs/plan.md")
    return change_a_file(there)


def commit_it(there: Repo) -> str:
    there.write("docs/plan.md", "mine")
    quietly(there, "commit", "-qam", "My own hours of work")
    return "My own hours of work"


def put_it_in_the_first_commit(there: Repo) -> str:
    there.write("docs/plan.md", "mine")
    quietly(there, "commit", "-qa", "--amend", "--no-edit")
    return "Set home-keeper up, as a try-out"


def commit_on_no_branch(there: Repo) -> str:
    quietly(there, "checkout", "-q", "--detach")
    quietly(there, "commit", "-q", "--allow-empty", "-m", "On no branch")
    return "On no branch"


def commit_on_no_branch_and_lose_the_folder(there: Repo) -> str:
    named = commit_on_no_branch(there)
    shutil.rmtree(there.path)
    return named


def write_a_handoff_that_is_not_saved_yet(there: Repo) -> str:
    there.write(".home-keeper/work/texts/session.txt", "mine")
    return ".home-keeper/work/texts/session.txt"


def write_something_of_your_own_in_the_work_folder(there: Repo) -> str:
    there.write(".home-keeper/work/my-own-idea.md", "mine")
    return ".home-keeper/work/my-own-idea.md"


def lose_the_link_to_git(there: Repo) -> str:
    (there.path / ".git").unlink()
    return "everything in that folder"


@pytest.mark.parametrize(
    "work",
    [
        change_a_file,
        change_a_file_that_git_overlooks,
        add_a_file,
        add_an_ignored_file,
        commit_it,
        put_it_in_the_first_commit,
        commit_on_no_branch,
        commit_on_no_branch_and_lose_the_folder,
        write_a_handoff_that_is_not_saved_yet,
        write_something_of_your_own_in_the_work_folder,
        lose_the_link_to_git,
    ],
)
def test_work_in_the_folder_that_is_nowhere_else_needs_a_yes_of_its_own(
    project: Repo, work: Callable[[Repo], str]
) -> None:
    first = look(project)
    start(project)
    named = work(project.at(find_folder(project)))
    there = look(project)
    for given, code in (([], 0), (["--apply"], 1), (["--lose-changes"], 0)):
        done = remove(project, *given)
        assert done.returncode == code
        assert named in done.stdout
        assert "--apply --lose-changes" in done.stdout
        assert "Nothing was removed" in done.stdout
        assert look(project) == there
    assert remove(project, "--apply", "--lose-changes").returncode == 0
    assert look(project) == first


def test_a_commit_that_was_added_to_the_starting_point_is_named_too(project: Repo) -> None:
    start(project)
    tree = read(project, "rev-parse", "HEAD^{tree}")
    newer = read(project, "commit-tree", tree, "-p", name_start(project), "-m", "Added later")
    quietly(project, "update-ref", f"refs/heads/{name_start(project)}", newer)
    done = remove(project, "--apply")
    assert done.returncode == 1
    assert "Added later" in done.stdout


def test_a_branch_of_the_person_that_is_gone_since_is_named_too(project: Repo) -> None:
    """
    Its commits are then only on the starting point.
    """
    quietly(project, "switch", "-q", "-c", "feature")
    quietly(project, "commit", "-q", "--allow-empty", "-m", "Only on feature")
    start(project)
    quietly(project, "switch", "-q", "main")
    assert "Only on feature" not in remove(project).stdout  # for as long as the branch is there
    quietly(project, "branch", "-q", "-D", "feature")
    there = look(project)
    done = remove(project, "--apply")
    assert done.returncode == 1
    assert "Only on feature" in done.stdout
    assert look(project) == there


def test_commits_that_went_into_another_branch_need_no_second_yes(project: Repo) -> None:
    start(project)
    commit_it(project.at(find_folder(project)))
    quietly(project, "branch", "kept", name_branch(project))
    done = remove(project, "--apply")
    assert done.returncode == 0
    assert "My own hours of work" not in done.stdout
    assert "My own hours of work" in read(project, "log", "--format=%s", "kept")


def test_commits_that_another_folder_is_at_need_no_second_yes(project: Repo) -> None:
    start(project)
    commit_it(project.at(find_folder(project)))
    own = project.path.parent / "own"
    quietly(project, "worktree", "add", "-q", "--detach", str(own), name_branch(project))
    assert remove(project, "--apply").returncode == 0
    assert "My own hours of work" in read(project, "-C", str(own), "log", "--format=%s")


def test_no_list_pushes_another_out_and_all_of_it_can_be_seen(project: Repo) -> None:
    start(project)
    there = project.at(find_folder(project))
    for number in range(25):
        there.write(f"new/{number}.md", "x")
    commit_on_no_branch(there)
    said = remove(project, "--apply").stdout
    assert said.index("On no branch") < said.index("25 files")
    assert "and 5 more" in said
    assert "try-out remove --all" in said
    seen = remove(project, "--all").stdout
    assert all(f"  - new/{number}.md\n" in seen for number in range(25))
    seen = project.keeper("try-out", "--all").stdout
    assert all(f"  - new/{number}.md\n" in seen for number in range(25))


@pytest.fixture
def with_part(tmp_path: Path, project: Repo) -> Repo:
    """
    The project with another one in it, as a submodule of which Git is told to overlook the changes.
    """
    other = project.at(tmp_path.resolve() / "part")
    other.path.mkdir()
    other.git("init", "-q", "-b", "main")
    other.write("part.md", "x")
    other.commit()
    quietly(project, "-c", "protocol.file.allow=always", "submodule", "--quiet", "add", str(other.path), "part")
    project.git("config", "-f", ".gitmodules", "submodule.part.ignore", "all")
    project.git("add", ".gitmodules")
    quietly(project, "commit", "-qm", "Add a part")
    start(project)
    there = project.at(find_folder(project))
    quietly(there, "-c", "protocol.file.allow=always", "submodule", "--quiet", "update", "--init")
    return there


def test_a_submodule_without_work_in_it_needs_no_second_yes(project: Repo, with_part: Repo) -> None:
    assert (with_part.path / "part/part.md").exists()
    assert remove(project, "--apply").returncode == 0


def test_a_commit_in_a_submodule_is_named(project: Repo, with_part: Repo) -> None:
    """
    Also when the project's own branch has the commit that points to it, because Git deletes the submodule's own
    commits with the folder.
    """
    quietly(with_part.at(with_part.path / "part"), "commit", "-q", "--allow-empty", "-m", "Work in the part")
    quietly(with_part, "commit", "-qm", "Point to it", "--", "part")
    quietly(project, "branch", "kept", name_branch(project))
    done = remove(project, "--apply")
    assert done.returncode == 1
    assert "Work in the part" in done.stdout


def test_a_commit_in_a_submodule_that_was_taken_out_is_named(project: Repo, with_part: Repo) -> None:
    quietly(with_part.at(with_part.path / "part"), "commit", "-q", "--allow-empty", "-m", "Work in the part")
    quietly(with_part, "rm", "-qf", "part")
    quietly(with_part, "commit", "-qm", "Without the part")
    assert "Work in the part" in remove(project, "--apply").stdout


def test_a_commit_in_a_submodule_is_named_also_when_the_folder_is_gone(project: Repo, with_part: Repo) -> None:
    quietly(with_part.at(with_part.path / "part"), "commit", "-q", "--allow-empty", "-m", "Work in the part")
    shutil.rmtree(with_part.path)
    done = remove(project, "--apply")
    assert done.returncode == 1
    assert "Work in the part" in done.stdout


def test_a_submodule_that_git_cannot_read_is_named_and_can_go(project: Repo, with_part: Repo) -> None:
    kept = Path(read(with_part, "rev-parse", "--path-format=absolute", "--git-path", "modules/part").strip())
    (kept / "config").write_text("[broken", encoding="utf-8")
    done = remove(project, "--apply")
    assert done.returncode == 1
    assert "everything in part, because Git can't read it" in done.stdout
    assert remove(project, "--apply", "--lose-changes").returncode == 0
    assert not find_folder(project).exists()


def test_a_file_in_a_submodule_is_named(project: Repo, with_part: Repo) -> None:
    with_part.write("part/mine.md", "mine")
    done = remove(project, "--apply")
    assert done.returncode == 1
    assert "part/mine.md" in done.stdout


def test_with_an_accent_that_git_writes_in_another_way_it_still_sees_what_changed(project: Repo) -> None:
    """
    A Mac can keep a letter and its accent as two characters, and Git makes them one.
    """
    moved = project.path.parent.parent / unicodedata.normalize("NFD", "café") / unicodedata.normalize("NFD", "één")
    moved.parent.mkdir()
    project.path.rename(moved)
    accented = project.at(moved)
    first = look(accented)
    start(accented)
    folder = next(path for path in moved.parent.iterdir() if "try-out" in path.name)
    assert "Git can't say" not in accented.keeper("try-out").stdout
    accented.at(folder).write("mine.md", "mine")
    done = remove(accented, "--apply")
    assert done.returncode == 1
    assert "  - mine.md\n" in done.stdout
    assert accented.at(folder).keeper("try-out", "remove", "--apply").returncode == 2
    assert remove(accented, "--apply", "--lose-changes").returncode == 0
    assert look(accented) == first


def test_a_bare_project_is_as_it_was_too(tmp_path: Path, project: Repo) -> None:
    bare = tmp_path.resolve() / "bare" / "project.git"
    project.git("clone", "-q", "--bare", str(project.path), str(bare))
    own = bare.parent / "own"
    quietly(project.at(bare), "worktree", "add", "-q", str(own), "main")
    there = project.at(own)
    first = {path for path in bare.parent.rglob("*") if "objects" not in path.parts}
    start(there)
    assert remove(there, "--apply").returncode == 0
    assert {path for path in bare.parent.rglob("*") if "objects" not in path.parts} == first


def test_a_branch_of_it_that_is_open_somewhere_else_is_left_with_all_the_rest(project: Repo) -> None:
    """
    That can be the person's own folder.
    """
    start(project)
    quietly(project, "switch", "-q", "--merge", name_start(project))
    first = look(project)
    done = remove(project, "--apply")
    assert done.returncode == 2
    assert f"{name_start(project)} is open in {project.path}" in done.stderr
    assert look(project) == first


def test_a_person_who_opened_its_branch_in_a_folder_of_their_own_keeps_that_folder(project: Repo) -> None:
    start(project)
    shutil.rmtree(find_folder(project))
    project.git("worktree", "prune")
    own = project.path.parent / "own"
    quietly(project, "worktree", "add", "-q", str(own), name_branch(project))
    first = look(project)
    done = remove(project, "--apply", "--lose-changes")
    assert done.returncode == 2
    assert f"{name_branch(project)} is open in {own}" in done.stderr
    assert look(project) == first


def test_it_is_not_removed_from_inside_its_own_folder(project: Repo) -> None:
    start(project)
    first = look(project)
    for place in (find_folder(project), find_folder(project) / "docs"):
        done = project.at(place).keeper("try-out", "remove", "--apply")
        assert done.returncode == 2
        assert str(project.path) in done.stderr
        assert look(project) == first
    assert name_branch(project) in project.at(find_folder(project)).keeper("try-out", "remove").stdout


def test_a_folder_that_is_locked_does_not_hold_it_up(project: Repo) -> None:
    first = look(project)
    start(project)
    project.git("worktree", "lock", str(find_folder(project)))
    assert remove(project, "--apply").returncode == 0
    assert look(project) == first


def test_a_folder_that_is_gone_does_not_hold_it_up(project: Repo) -> None:
    first = look(project)
    start(project)
    shutil.rmtree(find_folder(project))
    assert "folder is gone" in project.keeper("try-out").stdout
    assert remove(project, "--apply").returncode == 0
    assert look(project) == first


def test_another_worktree_that_is_away_for_a_while_stays_known(project: Repo) -> None:
    """
    Such as one on a disk that isn't connected now.
    """
    away = project.path.parent / "away"
    quietly(project, "worktree", "add", "-q", str(away), "-b", "side")
    away.rename(project.path.parent.parent / "away")
    first = look(project)
    start(project)
    assert remove(project, "--apply").returncode == 0
    assert look(project) == first


def test_another_project_that_came_in_the_place_of_its_folder_is_left(project: Repo) -> None:
    start(project)
    shutil.rmtree(find_folder(project))
    project.git("clone", "-q", str(project.path), str(find_folder(project)))
    first = look(project)
    done = remove(project, "--apply", "--lose-changes")
    assert done.returncode == 2
    assert "is another project now" in done.stderr
    assert look(project) == first


@NEEDS_LINKS
def test_a_link_in_the_folder_is_removed_and_not_what_it_points_to(project: Repo) -> None:
    first = look(project)
    start(project)
    (find_folder(project) / "own").symlink_to(project.path, target_is_directory=True)
    (find_folder(project) / ".git").unlink()
    assert remove(project, "--apply", "--lose-changes").returncode == 0
    assert look(project) == first


# Halfway


def put_in_the_way(repo: Repo, words: str, does: str) -> dict[str, str]:
    """
    A git that does something else at the first command with these words, and is the real one for all others.
    """
    folder = repo.path.parent.parent / "bin"
    folder.mkdir(exist_ok=True)
    real = shutil.which("git", path=repo.env["PATH"])
    script = f"""#!/bin/sh
case " $* " in *" {words}"*) {does} ;; esac
exec '{real}' "$@"
"""
    (folder / "git").write_text(script, encoding="utf-8")
    (folder / "git").chmod(0o755)
    return {"PATH": f"{folder}:{repo.env['PATH']}"}


KILL = "kill -9 $PPID; exit 1"
FIRST_STEP = "update-ref --stdin"
BETWEEN_COPY_AND_SETTINGS = "check-ignore"
STEPS = [
    FIRST_STEP,
    "worktree add",
    BETWEEN_COPY_AND_SETTINGS,
    "update-index",
    "commit --quiet",
    "update-ref refs/home-keeper/",  # which commit is only the setup
]


@NEEDS_KILL
@pytest.mark.parametrize(
    ("words", "needs_second_yes"),  # once something is in the folder, that can't be told from the person's own work
    [*zip(STEPS, [False, False, True, True, True, True])],
)
def test_killed_at_any_step_it_can_be_seen_and_removed(project: Repo, words: str, needs_second_yes: bool) -> None:
    first, own = look(project), look_at_own_folder(project)
    done = project.keeper("try-out", "start", env=put_in_the_way(project, words, KILL))
    assert done.returncode == -9
    assert look_at_own_folder(project) == own
    if words != FIRST_STEP:
        for command in (["try-out"], ["try-out", "start"]):
            assert "stopped while it was being made" in project.keeper(*command).stdout
    assert remove(project, "--apply").returncode == needs_second_yes
    assert remove(project, "--apply", "--lose-changes").returncode == 0
    assert look(project) == first
    start(project)  # and a new one is as good as any
    assert remove(project, "--apply").returncode == 0
    assert look(project) == first


STOP = "kill -INT $PPID; sleep 1; exit 1"


@pytest.fixture
def hears_ctrl_c() -> Iterator[None]:
    """
    A shell tells what it starts in the background to ignore Ctrl-C, and every program after that ignores it too.
    """
    before = signal.signal(signal.SIGINT, signal.default_int_handler)
    yield
    signal.signal(signal.SIGINT, before)


@NEEDS_KILL
@pytest.mark.usefixtures("hears_ctrl_c")
@pytest.mark.parametrize(
    ("words", "does"),
    [
        (FIRST_STEP, STOP),
        (FIRST_STEP, f"""'{shutil.which("git")}' "$@"; {STOP}"""),  # which Git had done by then
        ("commit --quiet", STOP),
    ],
)
def test_a_person_who_stops_it_gets_all_of_it_taken_away_again(project: Repo, words: str, does: str) -> None:
    first = look(project)
    env = put_in_the_way(project, words, does)
    done = project.keeper("try-out", "start", env=env)
    assert done.returncode == 2
    assert "it was stopped. Nothing of it is left" in done.stderr
    assert "Traceback" not in done.stderr
    assert look(project) == first


@NEEDS_KILL
def test_a_folder_that_somebody_else_makes_at_the_same_moment_stays(project: Repo) -> None:
    folder = find_folder(project)
    env = put_in_the_way(project, FIRST_STEP, f"mkdir '{folder}'; echo mine >'{folder}/mine.txt'")
    done = project.keeper("try-out", "start", env=env)
    assert done.returncode == 2
    assert (folder / "mine.txt").exists()
    assert list_branches(project) == ["main"]


@NEEDS_KILL
def test_killed_while_git_makes_the_folder_it_can_be_removed(project: Repo) -> None:
    """
    Git itself is killed too. It leaves some of the files, and a lock on the folder.
    """
    first, own = look(project), look_at_own_folder(project)
    kept = f"{project.path}/.git/worktrees/{find_folder(project).name}"
    makes = (
        f"""'{shutil.which("git")}' "$@"; rm -r "{find_folder(project)}/docs"; echo initializing >"{kept}/locked\""""
    )
    done = project.keeper("try-out", "start", env=put_in_the_way(project, "worktree add", f"{makes}; {KILL}"))
    assert done.returncode == -9
    assert look_at_own_folder(project) == own
    assert "stopped while it was being made" in project.keeper("try-out").stdout
    assert remove(project, "--apply", "--lose-changes").returncode == 0
    assert look(project) == first


@NEEDS_KILL
@pytest.mark.parametrize(
    ("words", "does"),
    [
        *((words, "echo 'made-up trouble' >&2; exit 1") for words in STEPS if words != BETWEEN_COPY_AND_SETTINGS),
        # This one may say no, so something comes in the place of the settings.
        (BETWEEN_COPY_AND_SETTINGS, 'ln -s /nowhere/x "$2/.home-keeper/config.json"; exit 1'),
    ],
)
def test_when_a_step_fails_it_takes_all_of_it_away_again(project: Repo, words: str, does: str) -> None:
    first = look(project)
    done = project.keeper("try-out", "start", env=put_in_the_way(project, words, does))
    assert (done.returncode, done.stdout) == (2, "")
    assert "Nothing of it is left" in done.stderr
    assert "Traceback" not in done.stderr
    assert look(project) == first


@NEEDS_KILL
@NEEDS_CLOSED_FILES
def test_what_can_not_be_taken_away_again_is_named_and_can_be_removed_later(project: Repo) -> None:
    first, own = look(project), look_at_own_folder(project)
    closed = find_folder(project) / ".home-keeper"
    done = project.keeper(
        "try-out", "start", env=put_in_the_way(project, BETWEEN_COPY_AND_SETTINGS, f"chmod 555 '{closed}'")
    )
    closed.chmod(0o755)
    assert done.returncode == 2
    assert "Not all of it could be taken away again" in done.stderr
    assert "try-out remove" in done.stderr
    assert look_at_own_folder(project) == own
    assert remove(project, "--apply", "--lose-changes").returncode == 0
    assert look(project) == first


@NEEDS_KILL
@pytest.mark.parametrize(
    "words", ["worktree remove", "-D before-home-keeper-", "-D home-keeper-try-out-", "update-ref -d"]
)
def test_killed_while_it_goes_away_it_can_be_finished(project: Repo, words: str) -> None:
    first, own = look(project), look_at_own_folder(project)
    start(project)
    done = project.keeper("try-out", "remove", "--apply", env=put_in_the_way(project, words, KILL))
    assert done.returncode == -9
    assert look_at_own_folder(project) == own
    assert name_branch(project) in project.keeper("try-out").stdout
    assert remove(project, "--apply").returncode == 0
    assert look(project) == first


@NEEDS_KILL
@pytest.mark.usefixtures("hears_ctrl_c")
def test_a_person_who_stops_a_removal_can_finish_it(project: Repo) -> None:
    first = look(project)
    start(project)
    done = remove(project, "--apply", env=put_in_the_way(project, "-D before-home-keeper-", STOP))
    assert done.returncode == 2
    assert "it was stopped" in done.stderr
    assert "Traceback" not in done.stderr
    assert remove(project, "--apply").returncode == 0
    assert look(project) == first


def test_output_that_nobody_reads_is_not_blamed_on_git(project: Repo) -> None:
    start(project)
    reads, writes = os.pipe()
    os.close(reads)
    command = [sys.executable, "-u", str(SCRIPT), "try-out", "remove", "--apply"]
    done = subprocess.run(
        command, cwd=project.path, env=project.env, stdout=writes, stderr=subprocess.PIPE, text=True, check=False
    )
    os.close(writes)
    assert done.returncode != 0
    assert "Git's folder" not in done.stderr
    assert find_folder(project).is_dir()


@pytest.mark.parametrize("gone", [["docs/plan.md"], ["docs/plan.md", ".git"]])
def test_a_folder_that_was_half_deleted_can_be_finished(project: Repo, gone: list[str]) -> None:
    first = look(project)
    start(project)
    for name in gone:
        (find_folder(project) / name).unlink()
    assert remove(project, "--apply").returncode == 1
    assert remove(project, "--apply", "--lose-changes").returncode == 0
    assert look(project) == first


def test_two_starts_at_the_same_time_make_one_try_out(project: Repo) -> None:
    command = [sys.executable, str(SCRIPT), "try-out", "start"]
    pipe = subprocess.PIPE
    both = [subprocess.Popen(command, cwd=project.path, env=project.env, stdout=pipe, stderr=pipe) for _ in range(2)]
    for one in both:
        one.communicate(timeout=60)
    assert sorted(one.returncode for one in both) in ([0, 0], [0, 2])
    assert list_branches(project) == [name_start(project), name_branch(project), "main"]
    assert "home-keeper is set up in it" in project.keeper("try-out").stdout
