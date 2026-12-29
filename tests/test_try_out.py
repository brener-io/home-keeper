"""
A try-out that starts, is looked at and goes away again, beside a project that must not notice it.
"""

from __future__ import annotations

import datetime
import shutil
import subprocess
import sys
from collections.abc import Callable
from pathlib import Path

import pytest
from conftest import SCRIPT, Repo
from programs import NEEDS_CLOSED_FILES, NEEDS_LINKS, WINDOWS

DAY = datetime.date.today().isoformat()
BRANCH = f"home-keeper-try-out-{DAY}"
START = f"before-home-keeper-{DAY}"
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
    All that is there, in the project and beside it, but for the objects that only Git's own clean-up may delete.
    """
    seen: Seen = {}
    for path in sorted(repo.path.parent.rglob("*")):
        name = path.relative_to(repo.path.parent).as_posix()
        if "/.git/" in name and "/objects/" in name:
            continue
        seen[name] = None if path.is_dir() else (path.read_bytes(), path.stat().st_mode)
        if path.is_file() and "/.git/" not in name:
            seen[f"{name}, when"] = path.stat().st_mtime_ns
    return seen


def look_at_own_folder(repo: Repo) -> Seen:
    """
    Without what a try-out may add while it is there: its two branches, and what Git keeps about its folder.
    """
    extra = ("/.git/refs/heads/", "/.git/logs/refs/heads/", "/.git/worktrees")
    own = f"{repo.path.name}/"
    return {
        name: what for name, what in look(repo).items() if name.startswith(own) and not any(p in name for p in extra)
    }


def find_folder(repo: Repo) -> Path:
    return repo.path.parent / f"{repo.path.name}-{BRANCH}"


def read(repo: Repo, *args: str) -> str:
    done = repo.run("git", *args)
    assert done.returncode == 0, done.stderr
    return done.stdout.strip()


def list_branches(repo: Repo) -> list[str]:
    return read(repo, "for-each-ref", "--format=%(refname:short)", "refs/heads").splitlines()


def start(repo: Repo) -> str:
    done = repo.keeper("try-out", "start")
    assert (done.returncode, done.stderr) == (0, "")
    return done.stdout


def remove(repo: Repo, *more: str) -> subprocess.CompletedProcess[str]:
    return repo.keeper("try-out", "remove", *more)


def at(folder: Path, repo: Repo) -> Repo:
    other = Repo(folder)
    other.env = repo.env
    return other


# Starting


def test_it_starts_in_a_folder_and_on_a_branch_of_its_own(project: Repo) -> None:
    first, commit = look_at_own_folder(project), read(project, "rev-parse", "HEAD")
    said = start(project)
    folder = find_folder(project)
    assert list_branches(project) == [START, BRANCH, "main"]
    assert read(project, "rev-parse", START) == commit
    assert read(project, "-C", str(folder), "branch", "--show-current") == BRANCH
    assert at(folder, project).run(sys.executable, ".home-keeper/home_keeper.py", "check").returncode == 0
    assert "Leave out personal details" in (folder / "AGENTS.md").read_text(encoding="utf-8")
    assert read(project, "-C", str(folder), "status", "--porcelain") == ""  # all of the setup is one commit
    assert read(project, "rev-list", "--count", f"{START}..{BRANCH}") == "1"
    assert look_at_own_folder(project) == first
    assert not (project.path.parent.parent / "ran").exists()  # none of the project's own hooks
    for named in (str(folder), BRANCH, START):
        assert named in said


def test_it_names_the_files_that_are_not_part_of_it(project: Repo) -> None:
    said = start(project)
    about = said[said.index("Not part of") :]
    assert all(f"  - {name}\n" in about for name in ("AGENTS.md", "staged.md", "loose.md"))
    assert "docs/plan.md" not in about
    assert not (find_folder(project) / "loose.md").exists()


def test_a_long_list_of_those_files_is_cut(project: Repo) -> None:
    for number in range(40):
        project.write(f"many/{number}.txt", "x")
    said = start(project)
    assert "43 files" in said
    assert "  - and 23 more\n" in said


@pytest.mark.parametrize("taken", ["branch", "tag", "folder"])
def test_a_name_that_is_taken_gets_a_number_and_stays_as_it_was(project: Repo, taken: str) -> None:
    project.git("commit", "-q", "--allow-empty", "--no-verify", "-m", "newer")
    if taken == "folder":
        project.write(f"../{project.path.name}-{BRANCH}/mine.txt", "mine")
    else:
        project.git(taken, START, "HEAD~1")
    before = read(project, "for-each-ref", f"refs/heads/{START}", f"refs/tags/{START}")
    start(project)
    assert read(project, "for-each-ref", f"refs/heads/{START}", f"refs/tags/{START}") == before
    assert read(project, "rev-parse", f"{START}-2") == read(project, "rev-parse", "HEAD")
    assert remove(project, "--apply").returncode == 0
    assert read(project, "for-each-ref", f"refs/heads/{START}", f"refs/tags/{START}") == before
    assert taken != "folder" or (find_folder(project) / "mine.txt").exists()


def test_a_second_start_shows_the_one_that_is_there(project: Repo) -> None:
    start(project)
    first = look(project)
    said = start(project)
    assert "There is a try-out here already" in said
    assert str(find_folder(project)) in said
    assert "home-keeper is set up in it" in said
    assert look(project) == first
    assert "There is a try-out here already" in start(at(find_folder(project), project))


def test_without_a_commit_it_does_not_start(bare_repo: Repo) -> None:
    bare_repo.write("AGENTS.md", "x")
    first = look(bare_repo)
    done = bare_repo.keeper("try-out", "start")
    assert (done.returncode, done.stdout) == (2, "")
    assert "has no commit yet" in done.stderr
    assert "Commit your work first" in done.stderr
    assert look(bare_repo) == first


def test_without_a_branch_it_does_not_start(project: Repo) -> None:
    project.git("-c", "core.hooksPath=/dev/null", "checkout", "-q", "--detach")
    first = look(project)
    done = project.keeper("try-out", "start")
    assert (done.returncode, done.stdout) == (2, "")
    assert "not on a branch" in done.stderr
    assert "git switch" in done.stderr
    assert look(project) == first


@pytest.mark.parametrize("is_committed", [True, False])
def test_a_project_with_home_keeper_has_nothing_to_try(project: Repo, is_committed: bool) -> None:
    project.keeper("install", ".", "--without-hooks")
    if is_committed:
        project.git("add", "-A")
        project.git("-c", "core.hooksPath=/dev/null", "commit", "-q", "-m", "x")
        shutil.rmtree(project.path / ".home-keeper")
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
@pytest.mark.parametrize("command", [["start"], ["remove", "--apply"]])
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
    project.git("-c", "core.hooksPath=/dev/null", "commit", "-qam", "x")
    start(project)
    held = read(project, "ls-tree", "-r", "--name-only", BRANCH, ".home-keeper").splitlines()
    assert {".home-keeper/config.json", ".home-keeper/home_keeper.py", ".home-keeper/keeper/git.py"} <= {*held}
    assert not [path for path in held if path.startswith(".home-keeper/work")]


def test_a_project_of_which_git_shows_only_a_part_gets_all_of_it(project: Repo) -> None:
    project.git("-c", "core.hooksPath=/dev/null", "sparse-checkout", "set", "docs")
    first = look(project)
    start(project)
    assert ".home-keeper/config.json" in read(project, "ls-tree", "-r", "--name-only", BRANCH)
    assert remove(project, "--apply").returncode == 0
    assert look(project) == first


def test_from_a_worktree_inside_the_project_it_still_comes_beside_the_project(project: Repo) -> None:
    project.git("-c", "core.hooksPath=/dev/null", "worktree", "add", "-q", "trees/side", "-b", "side")
    side = at(project.path / "trees/side", project)
    first = look(project)
    start(side)
    assert find_folder(project).is_dir()
    assert "try-out" not in read(project, "status", "--porcelain", "--untracked-files=all")
    assert remove(side, "--apply").returncode == 0
    assert look(project) == first


def test_a_submodule_gets_it_beside_the_project_that_it_is_in(tmp_path: Path, project: Repo) -> None:
    around = tmp_path.resolve() / "other" / "whole"
    around.mkdir(parents=True)
    whole = at(around, project)
    whole.git("init", "-q", "-b", "main")
    whole.git("-c", "protocol.file.allow=always", "submodule", "--quiet", "add", str(project.path), "part")
    whole.commit()
    first = look(whole)
    part = at(around / "part", project)
    start(part)
    assert (around.parent / f"whole-{BRANCH}/.home-keeper/config.json").is_file()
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
    assert "outside the project" in done.stderr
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
    there = at(find_folder(project), project)
    there.write("docs/plan.md", "word " * 5)
    there.git("-c", "core.hooksPath=/dev/null", "commit", "-qam", "Shorten the plan")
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
    there = at(find_folder(project), project)
    there.set_home(project.path.parent.parent / "home")
    there.write("docs/mine.md", "mine")
    for command in (["check"], ["list"], ["skills"], ["cost"], ["review", "status"], ["remove", "docs/mine.md"]):
        assert there.keeper(*command).returncode == 0, command
    assert look_at_own_folder(project) == first
    assert "docs/mine.md" in there.keeper("undo").stdout
    done = remove(project, "--apply")
    assert done.returncode == 1
    assert "what home-keeper kept there itself, in .home-keeper/work" in done.stdout


# Removing


def test_it_goes_after_a_yes_and_the_project_is_as_it_was(project: Repo) -> None:
    first = look(project)
    start(project)
    there = look(project)
    done = remove(project)
    assert done.returncode == 0
    assert all(f"{named}" in done.stdout for named in (str(find_folder(project)), BRANCH, START))
    assert "try-out remove --apply" in done.stdout
    assert look(project) == there
    done = remove(project, "--apply")
    assert (done.returncode, done.stderr) == (0, "")
    assert "removed" in done.stdout
    assert look(project) == first
    assert not (project.path.parent.parent / "ran").exists()


def test_a_project_that_was_worked_in_meanwhile_keeps_all_of_that(project: Repo) -> None:
    start(project)
    project.git("-c", "core.hooksPath=/dev/null", "commit", "-qam", "Meanwhile")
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


def commit_on_no_branch(there: Repo) -> str:
    there.git("-c", "core.hooksPath=/dev/null", "checkout", "-q", "--detach")
    there.git("-c", "core.hooksPath=/dev/null", "commit", "-q", "--allow-empty", "-m", "x")
    return "1 commit on no branch"


def lose_the_link_to_git(there: Repo) -> str:
    (there.path / ".git").unlink()
    return "everything in that folder"


@pytest.mark.parametrize(
    "work", [change_a_file, add_a_file, add_an_ignored_file, commit_on_no_branch, lose_the_link_to_git]
)
def test_work_in_the_folder_that_is_nowhere_else_needs_a_yes_of_its_own(
    project: Repo, work: Callable[[Repo], str]
) -> None:
    first = look(project)
    start(project)
    named = work(at(find_folder(project), project))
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
    newer = read(project, "commit-tree", tree, "-p", START, "-m", "x")
    project.git("-c", "core.hooksPath=/dev/null", "update-ref", f"refs/heads/{START}", newer)
    done = remove(project, "--apply")
    assert done.returncode == 1
    assert f"1 commit on {START}" in done.stdout


def test_a_branch_of_it_that_is_open_somewhere_else_is_left_with_all_the_rest(project: Repo) -> None:
    """
    That can be the person's own folder.
    """
    start(project)
    project.git("-c", "core.hooksPath=/dev/null", "switch", "-q", "--merge", START)
    first = look(project)
    done = remove(project, "--apply")
    assert done.returncode == 2
    assert f"{START} is open in {project.path}" in done.stderr
    assert look(project) == first


def test_a_person_who_opened_its_branch_in_a_folder_of_their_own_keeps_that_folder(project: Repo) -> None:
    start(project)
    shutil.rmtree(find_folder(project))
    project.git("worktree", "prune")
    own = project.path.parent / "own"
    project.git("-c", "core.hooksPath=/dev/null", "worktree", "add", "-q", str(own), BRANCH)
    first = look(project)
    done = remove(project, "--apply", "--lose-changes")
    assert done.returncode == 2
    assert f"{BRANCH} is open in {own}" in done.stderr
    assert look(project) == first


def test_it_is_not_removed_from_inside_its_own_folder(project: Repo) -> None:
    start(project)
    first = look(project)
    for place in (find_folder(project), find_folder(project) / "docs"):
        done = at(place, project).keeper("try-out", "remove", "--apply")
        assert done.returncode == 2
        assert str(project.path) in done.stderr
        assert look(project) == first
    assert BRANCH in at(find_folder(project), project).keeper("try-out", "remove").stdout


@pytest.mark.parametrize("more", [["worktree", "lock"], []])
def test_a_folder_that_is_locked_or_gone_does_not_hold_it_up(project: Repo, more: list[str]) -> None:
    first = look(project)
    start(project)
    if more:
        project.git(*more, str(find_folder(project)))
    else:
        shutil.rmtree(find_folder(project))
        assert "folder is gone" in project.keeper("try-out").stdout
    assert remove(project, "--apply").returncode == 0
    assert look(project) == first


def test_another_worktree_that_is_away_for_a_while_stays_known(project: Repo) -> None:
    """
    Such as one on a disk that isn't connected now.
    """
    away = project.path.parent / "away"
    project.git("-c", "core.hooksPath=/dev/null", "worktree", "add", "-q", str(away), "-b", "side")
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
STEPS = [
    FIRST_STEP,
    "worktree add",
    "check-ignore",  # between the copy of the script and the settings
    "update-index",
    "commit --quiet",
]


@NEEDS_KILL
@pytest.mark.parametrize("words", STEPS)
def test_killed_at_any_step_it_can_be_seen_and_removed(project: Repo, words: str) -> None:
    first, own = look(project), look_at_own_folder(project)
    done = project.keeper("try-out", "start", env=put_in_the_way(project, words, KILL))
    assert done.returncode == -9
    assert look_at_own_folder(project) == own
    if words != FIRST_STEP:
        for command in (["try-out"], ["try-out", "start"]):
            assert "stopped while it was being made" in project.keeper(*command).stdout
    done = remove(project, "--apply")
    if done.returncode == 1:  # it names what is in the folder, which can't be told from the person's own work
        done = remove(project, "--apply", "--lose-changes")
    assert done.returncode == 0
    assert look(project) == first
    start(project)  # and a new one is as good as any
    assert remove(project, "--apply").returncode == 0
    assert look(project) == first


@NEEDS_KILL
def test_a_person_who_stops_it_gets_all_of_it_taken_away_again(project: Repo) -> None:
    first = look(project)
    env = put_in_the_way(project, "commit --quiet", "kill -INT $PPID; sleep 1; exit 1")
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
@pytest.mark.parametrize("words", STEPS)
def test_when_a_step_fails_it_takes_all_of_it_away_again(project: Repo, words: str) -> None:
    first = look(project)
    does = "echo 'made-up trouble' >&2; exit 1"
    if words == "check-ignore":  # which may say no, so this puts something in the place of the settings
        does = 'ln -s /nowhere/x "$2/.home-keeper/config.json"; exit 1'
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
    done = project.keeper("try-out", "start", env=put_in_the_way(project, "check-ignore", f"chmod 555 '{closed}'"))
    closed.chmod(0o755)
    assert done.returncode == 2
    assert "Not all of it could be taken away again" in done.stderr
    assert "try-out remove" in done.stderr
    assert look_at_own_folder(project) == own
    assert remove(project, "--apply", "--lose-changes").returncode == 0
    assert look(project) == first


@NEEDS_KILL
@pytest.mark.parametrize("words", ["worktree remove", f"-D {START}", f"-D {BRANCH}"])
def test_killed_while_it_goes_away_it_can_be_finished(project: Repo, words: str) -> None:
    first, own = look(project), look_at_own_folder(project)
    start(project)
    done = project.keeper("try-out", "remove", "--apply", env=put_in_the_way(project, words, "kill -9 $PPID; exit 1"))
    assert done.returncode == -9
    assert look_at_own_folder(project) == own
    assert BRANCH in project.keeper("try-out").stdout
    assert remove(project, "--apply").returncode == 0
    assert look(project) == first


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
    assert list_branches(project) == [START, BRANCH, "main"]
    assert "home-keeper is set up in it" in project.keeper("try-out").stdout
