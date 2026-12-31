"""
A copy that renews itself in a project that others work in too, in worktrees, and after somebody undid it.
"""

from __future__ import annotations

import pytest
from conftest import SCRIPT, Repo
from newer import install_from, make_version, read_now, renew
from with_skills import SILENT, check_nothing_happens, put_skills, read_version, start


@pytest.fixture
def team(shop: Repo) -> Repo:
    """
    The same project, with a Git server that others use too.
    """
    shop.git("init", "-q", "--bare", "-b", "main", "../server")
    shop.git("remote", "add", "origin", "../server")
    shop.git("push", "-q", "-u", "origin", "main")
    put_skills(shop, 1012, "../home/.agents/skills")
    return shop


def push_as_somebody_else(team: Repo, version: int) -> None:
    team.git("clone", "-q", "../server", "../other")
    other = Repo(team.path.parent / "other")
    start_file = make_version(other, version)
    (start_file.parent / "keeper/oven.py").write_text(f"# from version {version}\n", encoding="utf-8")
    install_from(other, start_file)
    other.commit()
    other.git("push", "-q")
    team.git("fetch", "-q")


def is_clean(repo: Repo) -> bool:
    return repo.run("git", "status", "--porcelain").stdout == ""


# When somebody else was first


@pytest.mark.parametrize("version", [1011, 1012, 1013], ids=["on the way there", "the same", "newer"])
def test_a_copy_that_somebody_pushed_is_pulled_and_not_made_here_again(team: Repo, version: int) -> None:
    push_as_somebody_else(team, version)
    line = start(team)["person"]
    assert f"origin/main already has version {version}" in line
    assert "git pull" in line
    assert (read_version(team), is_clean(team)) == (read_now(), True)
    assert start(team) == SILENT
    team.git("pull", "-q")
    assert read_version(team) == version


def test_on_another_branch_it_says_to_merge_the_main_branch(team: Repo) -> None:
    team.git("switch", "-q", "-c", "bread")
    push_as_somebody_else(team, 1012)
    assert "git merge origin/main" in start(team)["person"]
    assert (read_version(team), is_clean(team)) == (read_now(), True)
    team.git("merge", "-q", "origin/main")
    assert read_version(team) == 1012


def test_after_a_merge_of_that_branch_a_newer_version_is_put_in_here(team: Repo) -> None:
    push_as_somebody_else(team, 1011)
    team.git("pull", "-q")
    assert "is version 1012 now" in start(team)["person"]


@pytest.mark.parametrize("is_added", [False, True], ids=["not added", "added to Git"])
def test_the_line_says_what_puts_the_old_copy_back_for_a_pull(team: Repo, is_added: bool) -> None:
    """
    Also when the new version has a module more, which a checkout leaves behind.
    """
    module = team.path / "../home/.agents/skills/home-repair/keeper/oven.py"
    module.write_text("# from version 1012\n", encoding="utf-8")
    line = start(team)["person"]
    push_as_somebody_else(team, 1012)
    if is_added:
        assert team.run_line(line.partition("come along with: `")[2].partition("`")[0]).returncode == 0
    else:
        assert team.run("git", "pull").returncode != 0
    done = team.run_line(line.partition("puts the old one back: ")[2])
    assert (done.returncode, done.stderr) == (0, "")
    assert (read_version(team), is_clean(team)) == (read_now(), True)
    team.git("pull", "-q")
    assert read_version(team) == 1012


def test_a_copy_that_was_never_committed_gets_no_such_line(shop: Repo) -> None:
    shop.git("rm", "-q", "-r", "--cached", ".home-keeper")
    shop.git("commit", "-q", "-m", "x")
    put_skills(shop, 1012)
    line = start(shop)["person"]
    assert "is version 1012 now" in line
    assert "git checkout" not in line


# Worktrees


def test_an_added_worktree_stays_clean_and_gets_its_copy_through_git(team: Repo) -> None:
    team.git("worktree", "add", "-q", "-b", "bread", "../tree")
    tree = Repo(team.path.parent / "tree")
    tree.env = team.env
    check_nothing_happens(tree)
    assert is_clean(tree)
    assert "is version 1012 now" in start(team)["person"]
    team.git("worktree", "remove", "../tree")


def test_an_added_worktree_can_still_be_renewed_by_hand(team: Repo) -> None:
    team.git("worktree", "add", "-q", "-b", "bread", "../tree")
    tree = Repo(team.path.parent / "tree")
    tree.env = team.env
    done = renew(tree, team.path / "../home/.agents/skills/home-repair" / SCRIPT.name)
    assert (done.returncode, read_version(tree), read_version(team)) == (0, 1012, read_now())


# When somebody undid it


def check_it_stays_undone(repo: Repo) -> None:
    line = start(repo)["person"]
    assert f"version {read_now()} again after version 1012" in line
    assert f"renew {repo.path}" in line
    check_nothing_happens(repo)
    put_skills(repo, 1013, "../home/.agents/skills")
    assert "is version 1013 now" in start(repo)["person"]


def test_a_renewal_that_was_undone_before_a_commit_stays_undone(team: Repo) -> None:
    start(team)
    team.git("checkout", "--", ".home-keeper")
    check_it_stays_undone(team)


def test_a_renewal_that_somebody_else_reverted_stays_undone(team: Repo) -> None:
    push_as_somebody_else(team, 1012)
    team.git("pull", "-q")
    team.git("revert", "--no-edit", "HEAD")
    team.git("push", "-q")
    team.git("clone", "-q", "../server", "../third")
    third = Repo(team.path.parent / "third")
    third.env = team.env
    check_it_stays_undone(third)


def test_a_renewal_that_is_on_another_branch_stands_in_the_way_of_nothing(shop: Repo) -> None:
    put_skills(shop, 1012, "../home/.agents/skills")
    shop.git("switch", "-q", "-c", "bread")
    start(shop)
    shop.commit()
    shop.git("switch", "-q", "main")
    start(shop)
    assert (read_version(shop), is_clean(shop)) == (read_now(), True)
    shop.git("switch", "-q", "bread")


def test_what_an_undo_leaves_behind_is_nobodys_change(team: Repo) -> None:
    skills = team.path / "../home/.agents/skills/home-repair"
    (skills / "keeper/oven.py").write_text("# from version 1012\n", encoding="utf-8")
    start(team)
    team.git("checkout", "--", ".home-keeper")
    assert (team.path / ".home-keeper/keeper/oven.py").exists()
    put_skills(team, 1013, "../home/.agents/skills")
    assert "is version 1013 now" in start(team)["person"]
