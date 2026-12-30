"""
Home-keeper's own project, where many agents try a half-finished version, each in a worktree of its own. They all share
one folder of Git hooks.
"""

from __future__ import annotations

import shutil
import subprocess
import sys
from pathlib import Path

import pytest
from conftest import SCRIPT, Repo
from programs import NEEDS_LINKS
from windows import add_worktree

SOURCE = "skills/home-repair"
HOOKS = ("pre-commit", "commit-msg")
FROM_BEFORE = """#!/bin/sh
# home-keeper
[ -f .home-keeper/home_keeper.py ] || exit 0
exec python3 .home-keeper/home_keeper.py check --staged
"""
THEIRS = "#!/bin/sh\necho theirs\n"

pytestmark = NEEDS_LINKS


def link(repo: Repo, path: str, to: str) -> None:
    place = repo.path / path
    place.parent.mkdir(parents=True, exist_ok=True)
    place.symlink_to(to)


def put_skill(repo: Repo, folder: str) -> None:
    shutil.copytree(SCRIPT.parent, repo.path / folder, ignore=shutil.ignore_patterns("__pycache__"))


def add_tree(repo: Repo) -> Repo:
    tree = Repo(add_worktree(repo, "../tree"))
    tree.env = repo.env
    return tree


@pytest.fixture(params=["links", "text files"])
def own(repo: Repo, request: pytest.FixtureRequest) -> Repo:
    """
    A project with what home-keeper's own has. On some computers Git makes a text file of each link in it.
    """
    home = repo.path.parent / "home"
    home.mkdir()
    repo.set_home(home)
    put_skill(repo, SOURCE)
    link(repo, "home_keeper.py", f"{SOURCE}/home_keeper.py")
    link(repo, ".home-keeper/home_keeper.py", "../home_keeper.py")
    repo.configure(rules={"names": True}, setup={"done": True})
    repo.commit()
    if request.param == "text files":
        repo.git("config", "core.symlinks", "false")
        for path in ("home_keeper.py", ".home-keeper/home_keeper.py"):
            (repo.path / path).unlink()
        repo.git("checkout", "-q", "--", ".")
        assert not (repo.path / "home_keeper.py").is_symlink()
    return repo


@pytest.fixture
def tree(own: Repo) -> Repo:
    return add_tree(own)


def read_all(*folders: Path) -> dict[str, bytes]:
    files = (file for folder in folders for file in folder.rglob("*") if file.is_file())
    return {str(file): file.read_bytes() for file in files if "__pycache__" not in file.parts}


def check_it_changes_nothing(tree: Repo, *command: str, script: Path = SCRIPT) -> None:
    git_folder = tree.path.parent / "repo/.git"
    before = read_all(tree.path, git_folder)
    done = tree.run(sys.executable, str(script), *command)
    assert read_all(tree.path, git_folder) == before
    assert (done.returncode, done.stdout) == (2, "")
    (line,) = done.stderr.splitlines()
    assert line.startswith("home-keeper: nothing was changed")
    assert "worktree of home-keeper's own project" in line
    assert "in a throwaway project" in line


def test_install_changes_nothing_in_a_worktree(tree: Repo) -> None:
    check_it_changes_nothing(tree, "install", ".")


def test_install_leaves_the_hooks_of_everybody_as_they_are(tree: Repo) -> None:
    hooks = tree.path.parent / "repo/.git/hooks"
    hooks.mkdir(exist_ok=True)
    (hooks / "pre-commit").write_bytes(FROM_BEFORE.encode())
    check_it_changes_nothing(tree, "install", ".")


def test_install_with_the_half_finished_version_of_the_worktree_changes_nothing(tree: Repo) -> None:
    check_it_changes_nothing(tree, "install", SOURCE, script=tree.path / SOURCE / SCRIPT.name)


UNFINISHED = {
    "the skill has another name": ("mv", SOURCE, "skills/home-fix"),
    "no script in the root": ("rm", "-q", "home_keeper.py"),
    "no link in place of a copy": ("rm", "-q", ".home-keeper/home_keeper.py"),
}


@pytest.mark.parametrize("is_committed", [False, True])
@pytest.mark.parametrize("change", UNFINISHED.values(), ids=UNFINISHED)
def test_a_worktree_where_a_part_was_moved_or_taken_out_is_still_one_of_this_project(
    tree: Repo, change: tuple[str, ...], is_committed: bool
) -> None:
    tree.git(*change)
    if is_committed:
        tree.git("commit", "-q", "--no-verify", "-m", "Half of it")
    check_it_changes_nothing(tree, "install", ".")
    check_it_changes_nothing(tree, "hooks", "claude", "--write")


@pytest.mark.parametrize("tool", ["claude", "codex"])
def test_the_hooks_of_an_agent_are_shown_in_a_worktree_and_not_written(tree: Repo, tool: str) -> None:
    check_it_changes_nothing(tree, "hooks", tool, "--write")
    done = tree.apart("hooks", tool)
    assert done.returncode == 0
    assert "would add PreToolUse" in done.stdout


def test_in_the_main_folder_install_adds_the_hooks_that_are_missing(own: Repo) -> None:
    hooks = own.path / ".git/hooks"
    shutil.rmtree(hooks, ignore_errors=True)
    done = own.keeper("install", ".")
    assert done.returncode == 0, done.stderr
    assert "check --staged" in (hooks / "pre-commit").read_text(encoding="utf-8")
    assert "check --message" in (hooks / "commit-msg").read_text(encoding="utf-8")


@pytest.mark.parametrize("there", [FROM_BEFORE, THEIRS, ""], ids=["from before", "theirs", "emptied"])
def test_in_the_main_folder_install_leaves_a_hook_that_is_there(own: Repo, there: str) -> None:
    hook = own.path / ".git/hooks/pre-commit"
    hook.parent.mkdir(exist_ok=True)
    hook.write_bytes(there.encode())
    done = own.keeper("install", ".")
    assert done.returncode == 0, done.stderr
    assert hook.read_bytes() == there.encode()
    assert "put this line" in done.stdout or "Add this line" in done.stdout


def test_in_the_main_folder_a_hook_stays_also_while_the_skill_is_being_moved(own: Repo) -> None:
    hook = own.path / ".git/hooks/pre-commit"
    hook.parent.mkdir(exist_ok=True)
    hook.write_bytes(FROM_BEFORE.encode())
    own.git("mv", SOURCE, "skills/home-fix")
    own.keeper("install", ".")
    assert hook.read_bytes() == FROM_BEFORE.encode()


def test_in_the_main_folder_the_hooks_of_an_agent_are_still_written(own: Repo) -> None:
    done = own.apart("hooks", "claude", "--write")
    assert done.returncode == 0
    assert (own.path / ".claude/settings.json").exists()


def install_in(tree: Repo) -> subprocess.CompletedProcess[str]:
    done = tree.keeper("install", ".")
    assert done.returncode == 0, done.stderr
    assert (tree.path.parent / "repo/.git/hooks/pre-commit").exists()
    return done


def test_a_worktree_of_another_project_is_set_up_as_before(repo: Repo) -> None:
    repo.commit()
    tree = add_tree(repo)
    assert "Copied into" in install_in(tree).stdout


def test_an_empty_hook_of_another_project_is_filled_as_before(repo: Repo) -> None:
    repo.commit()
    hook = repo.path / ".git/hooks/pre-commit"
    hook.parent.mkdir(exist_ok=True)
    hook.touch()
    assert "Added the pre-commit check" in repo.keeper("install", ".").stdout
    assert "check --staged" in hook.read_text(encoding="utf-8")


def test_a_project_that_links_to_the_skill_among_its_own_skills_is_another_project(repo: Repo) -> None:
    skill = ".agents/skills/home-repair"
    put_skill(repo, skill)
    link(repo, ".home-keeper/home_keeper.py", f"../{skill}/home_keeper.py")
    repo.commit()
    assert "is a link to" in install_in(add_tree(repo)).stdout


def test_a_project_that_keeps_the_skill_in_the_same_place_is_another_project(repo: Repo) -> None:
    put_skill(repo, SOURCE)
    repo.commit()
    assert "Copied into" in install_in(add_tree(repo)).stdout


@pytest.mark.parametrize("more", [(), ("--apply",), ("--apply", "--lose-changes")])
@pytest.mark.parametrize("is_in_worktree", [False, True])
def test_home_keeper_is_never_taken_out_of_its_own_project(
    own: Repo, more: tuple[str, ...], is_in_worktree: bool
) -> None:
    place = add_tree(own) if is_in_worktree else own
    before = read_all(place.path, own.path)
    done = place.keeper("uninstall", *more)
    assert read_all(place.path, own.path) == before
    assert (done.returncode, done.stdout) == (2, "")
    assert "nothing was taken out" in done.stderr
    assert "home-keeper's own project" in done.stderr
