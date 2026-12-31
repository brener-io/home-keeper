"""
A try-out that went in as one new commit on the Git server, where work goes on after that.
"""

from __future__ import annotations

from collections.abc import Callable

import pytest
from conftest import Repo
from try_outs import HOW, PLAN, Tried, commit, keep, keep_well, list_branches

INDEX = "docs/index.md"  # the clean-up changed its last line
SAID_THERE = "See how.md, old.md and plan.md."


@pytest.fixture
def server(tried: Tried) -> Repo:
    """
    Somebody else's folder of the same project, with the branch of the try-out on the Git server.
    """
    place = tried.mine.path.parent / "server.git"
    tried.mine.git("init", "-q", "--bare", "-b", "main", str(place))
    tried.mine.git("remote", "add", "origin", str(place))
    keep_well(tried, "--apply")
    tried.mine.git("push", "-q", "origin", "main", tried.branch)
    tried.mine.git("clone", "-q", str(place), str(place.with_name("theirs")))
    return tried.mine.at(place.with_name("theirs"))


def squash(theirs: Repo, tried: Tried) -> None:
    theirs.git("fetch", "-q")
    theirs.git("merge", "-q", "--squash", f"origin/{tried.branch}")
    commit(theirs, "Set home-keeper up")


def edit(theirs: Repo, path: str, old: str, new: str) -> None:
    text = (theirs.path / path).read_text(encoding="utf-8")
    assert old in text
    theirs.write(path, text.replace(old, new))
    commit(theirs, "Work that came later")


def bring_here(theirs: Repo, tried: Tried, *, is_pulled: bool, is_deleted: bool) -> None:
    theirs.git("push", "-q", "origin", "main", *([f":{tried.branch}"] if is_deleted else []))
    tried.mine.git("fetch", "-q", "--prune")
    if is_pulled:
        tried.mine.git("merge", "-q", "--ff-only", "origin/main")


def ask(tried: Tried, *more: str) -> str:
    done = tried.mine.keeper("try-out", *more)
    assert (done.returncode, done.stderr) == (0, "")
    return done.stdout


@pytest.mark.parametrize("is_pulled", [False, True])
@pytest.mark.parametrize("is_deleted", [False, True])
def test_a_later_edit_of_the_same_line_does_not_hide_that_it_went_in(
    tried: Tried, server: Repo, is_pulled: bool, is_deleted: bool
) -> None:
    squash(server, tried)
    edit(server, INDEX, SAID_THERE, "Start with how.md.")
    bring_here(server, tried, is_pulled=is_pulled, is_deleted=is_deleted)
    place = "main" if is_pulled else "origin/main"
    assert f"How far it is: in your project. All of it is in {place}." in ask(tried)
    kept = ask(tried, "keep")
    assert f"All that you keep of the try-out is in {place}.\n" in kept
    assert "ready to go into" not in kept
    assert tried.branch not in kept  # so nothing offers to merge it
    said = ask(tried, "remove")
    assert "nowhere else" not in said
    ask(tried, "remove", "--apply")
    assert list_branches(tried.mine) == [tried.starting_point, "main"]


def add_a_line(there: Repo) -> None:
    there.write("docs/how.md", (there.path / "docs/how.md").read_text(encoding="utf-8") + "One more way.\n")


def take_a_line_back(there: Repo) -> None:
    """
    As it was before the clean-up, so the try-out has less than what went in.
    """
    there.write("docs/how.md", HOW)


@pytest.mark.parametrize("change", [add_a_line, take_a_line_back])
@pytest.mark.parametrize("is_edited", [False, True])
def test_work_in_the_try_out_after_it_went_in_is_the_only_work_that_would_be_lost(
    tried: Tried, server: Repo, change: Callable[[Repo], None], is_edited: bool
) -> None:
    squash(server, tried)
    if is_edited:
        edit(server, INDEX, SAID_THERE, "Start with how.md.")
    bring_here(server, tried, is_pulled=True, is_deleted=True)
    change(tried.there)
    commit(tried.there, "One more thing")
    looked = ask(tried)
    assert "Work of the try-out is in main already." in looked
    assert "in your project" not in looked
    kept = ask(tried, "keep")
    assert "Work of the try-out is in main already.\n" in kept
    assert "All that you keep" not in kept
    said = ask(tried, "remove")
    assert "1 commit that no other branch or folder has" in said
    assert "One more thing" in said
    assert "Move the plan to docs" not in said
    assert "--lose-changes" in said


def one_by_one(theirs: Repo, tried: Tried) -> None:
    """
    Each commit again, after work that isn't in the try-out, as a Git server does with a rebase.
    """
    theirs.write("app.py", "x = 1\n")
    commit(theirs, "Other work")
    theirs.git("cherry-pick", f"origin/main..origin/{tried.branch}")


def with_more_in_it(theirs: Repo, tried: Tried) -> None:
    theirs.git("merge", "-q", "--squash", f"origin/{tried.branch}")
    theirs.write("app.py", "x = 1\n")
    edit(theirs, "docs/how.md", "Way 2 goes", "Way 2 now goes")


def through_another_branch(theirs: Repo, tried: Tried) -> None:
    theirs.git("switch", "-q", "-c", "develop")
    squash(theirs, tried)
    theirs.git("switch", "-q", "main")
    theirs.write("app.py", "x = 1\n")
    commit(theirs, "Other work")
    theirs.git("merge", "-q", "--no-edit", "develop")


@pytest.mark.parametrize("go_in", [one_by_one, with_more_in_it, through_another_branch])
def test_other_ways_in_are_recognised_after_a_later_edit_too(
    tried: Tried, server: Repo, go_in: Callable[[Repo, Tried], None]
) -> None:
    go_in(server, tried)
    edit(server, INDEX, SAID_THERE, "Start with how.md.")
    bring_here(server, tried, is_pulled=True, is_deleted=True)
    assert "All that you keep of the try-out is in main.\n" in ask(tried, "keep")
    assert "nowhere else" not in ask(tried, "remove")


def test_what_went_in_again_after_a_correction_is_recognised_too(tried: Tried, server: Repo) -> None:
    squash(server, tried)
    bring_here(server, tried, is_pulled=True, is_deleted=False)
    tried.there.write("docs/plan.md", PLAN.replace("Step 9 of", "Step nine of"))
    commit(tried.there, "One more thing")
    assert keep(tried, "--apply").returncode == 1  # both sides added the settings
    tried.there.git("checkout", "--ours", "--", ".home-keeper/config.json")
    commit(tried.there, "Bring in the newest work")
    tried.mine.git("push", "-q", "origin", tried.branch)
    server.git("fetch", "-q")
    server.git("merge", "-q", "--squash", f"origin/{tried.branch}")
    commit(server, "Correct the clean-up")
    edit(server, "docs/plan.md", "Step nine of", "The ninth step of")
    bring_here(server, tried, is_pulled=True, is_deleted=True)
    assert "All that you keep of the try-out is in main.\n" in ask(tried, "keep")
    assert "nowhere else" not in ask(tried, "remove")


def test_what_was_taken_out_of_the_branch_again_is_not_said_to_be_in(tried: Tried, server: Repo) -> None:
    squash(server, tried)
    server.git("revert", "--no-edit", "HEAD")
    bring_here(server, tried, is_pulled=True, is_deleted=True)
    assert "is in main" not in ask(tried)
    assert "is in main" not in ask(tried, "keep")
    assert "Move the plan to docs" in ask(tried, "remove")


def test_a_part_that_somebody_took_over_does_not_count_as_all_of_it(tried: Tried, server: Repo) -> None:
    server.git("cherry-pick", f"origin/{tried.branch}~5", f"origin/{tried.branch}~3")  # numbers 1 and 3
    edit(server, INDEX, SAID_THERE, "Start with how.md.")
    bring_here(server, tried, is_pulled=True, is_deleted=True)
    assert "is in main" not in ask(tried)
    assert "is in main" not in ask(tried, "keep")
    assert "Move the plan to docs" in ask(tried, "remove")
