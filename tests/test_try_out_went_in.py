"""
A try-out that went in as one new commit on the Git server, where work goes on after that.
"""

from __future__ import annotations

from collections.abc import Callable

import pytest
from conftest import Repo
from try_outs import HOW, PLAN, Tried, add_server, commit, edit, keep, keep_well, list_branches, read

INDEX = "docs/index.md"  # the clean-up changed its last line
SAID_THERE = "See how.md, old.md and plan.md."


@pytest.fixture
def server(tried: Tried) -> Repo:
    """
    Somebody else's folder of the same project, with the branch of the try-out on the Git server.
    """
    add_server(tried)
    keep_well(tried, "--apply")
    tried.mine.git("push", "-q", "origin", "main", tried.branch)
    theirs = tried.mine.path.with_name("theirs")
    tried.mine.git("clone", "-q", read(tried.mine, "remote", "get-url", "origin"), str(theirs))
    return tried.mine.at(theirs)


def squash(theirs: Repo, tried: Tried) -> None:
    theirs.git("fetch", "-q")
    theirs.git("merge", "-q", "--squash", f"origin/{tried.branch}")
    commit(theirs, "Set home-keeper up")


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


def write_and_take_out_a_thought(there: Repo) -> None:
    edit(there, INDEX, SAID_THERE, f"{SAID_THERE} A thought.")
    edit(there, INDEX, " A thought.", "")


def make_the_fix_that_main_has(there: Repo) -> None:
    edit(there, "docs/plan.md", "Step 9 of", "Step nine of")


@pytest.mark.parametrize("hide", [write_and_take_out_a_thought, make_the_fix_that_main_has])
@pytest.mark.parametrize("has_more", [False, True])
def test_work_that_is_not_in_is_named_also_when_what_came_after_it_is_in(
    tried: Tried, server: Repo, hide: Callable[[Repo], None], has_more: bool
) -> None:
    squash(server, tried)
    make_the_fix_that_main_has(server)
    bring_here(server, tried, is_pulled=True, is_deleted=True)
    take_a_line_back(tried.there)
    commit(tried.there, "Put way 19 back after all")
    hide(tried.there)
    if has_more:
        tried.there.write("docs/more.md", "# More\n")
        commit(tried.there, "One more note")
    assert "Work of the try-out is in main already." in ask(tried)
    assert "All that you keep" not in ask(tried, "keep")
    said = ask(tried, "remove")
    assert "Put way 19 back after all" in said
    assert ("One more note" in said) == has_more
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


def undo_the_clean_up(theirs: Repo) -> None:
    theirs.git("revert", "--no-commit", "HEAD")
    theirs.git("checkout", "HEAD", "--", ".home-keeper")
    commit(theirs, "Undo the clean-up")


def undo_it_and_edit_the_same_lines(theirs: Repo) -> None:
    undo_the_clean_up(theirs)
    edit(theirs, INDEX, "See how.md and old.md.", "Start with how.md.")
    edit(theirs, "docs/how.md", "Way 19 goes", "Way 19 now goes")


def undo_it_and_set_home_keeper_up_again(theirs: Repo) -> None:
    theirs.git("revert", "--no-edit", "HEAD")
    theirs.write(".home-keeper/config.json", "{}\n")
    commit(theirs, "Set home-keeper up by hand")


UNDO = pytest.mark.parametrize(
    "undo", [undo_the_clean_up, undo_it_and_edit_the_same_lines, undo_it_and_set_home_keeper_up_again]
)


@UNDO
def test_a_clean_up_that_was_undone_is_not_said_to_be_in(
    tried: Tried, server: Repo, undo: Callable[[Repo], None]
) -> None:
    squash(server, tried)
    undo(server)
    bring_here(server, tried, is_pulled=True, is_deleted=True)
    assert "is in main" not in ask(tried)
    assert "is in main" not in ask(tried, "keep")
    said = ask(tried, "remove")
    assert "Move the plan to docs" in said
    assert "--lose-changes" in said


def test_one_number_that_was_undone_is_not_said_to_be_in(tried: Tried, server: Repo) -> None:
    squash(server, tried)
    server.write("docs/old.md", "# Old\n\nThis is finished.\n")
    commit(server, "Keep the old note")
    bring_here(server, tried, is_pulled=True, is_deleted=True)
    assert "All of it is in" not in ask(tried)
    assert "Remove what is finished" in ask(tried, "remove")


def test_a_note_that_moved_on_later_does_not_hide_that_it_went_in(tried: Tried, server: Repo) -> None:
    squash(server, tried)
    server.git("mv", "docs/plan.md", "docs/the-plan.md")
    commit(server, "Give the plan another name")
    edit(server, "docs/the-plan.md", "Step 9 of", "Step nine of")
    bring_here(server, tried, is_pulled=True, is_deleted=True)
    assert "All that you keep of the try-out is in main.\n" in ask(tried, "keep")
    assert "nowhere else" not in ask(tried, "remove")


def test_the_same_setup_by_somebody_else_is_no_work_of_the_try_out(tried: Tried) -> None:
    setup = read(tried.mine, "rev-list", "--reverse", f"{tried.starting_point}..{tried.branch}").split()[0]
    tried.mine.git("checkout", setup, "--", ".")
    commit(tried.mine, "Set home-keeper up on my own")
    assert "is in main" not in ask(tried)
    done = keep(tried, "--apply", "--except", "4")
    assert (done.returncode, done.stderr) == (1, "")  # both sides added the settings, so those wait for a choice
    assert "Taken out: 4.\n" in done.stdout


def test_a_part_that_somebody_took_over_does_not_count_as_all_of_it(tried: Tried, server: Repo) -> None:
    server.git("cherry-pick", f"origin/{tried.branch}~5", f"origin/{tried.branch}~3")  # numbers 1 and 3
    edit(server, INDEX, SAID_THERE, "Start with how.md.")
    bring_here(server, tried, is_pulled=True, is_deleted=True)
    assert "is in main" not in ask(tried)
    assert "is in main" not in ask(tried, "keep")
    assert "Move the plan to docs" in ask(tried, "remove")
