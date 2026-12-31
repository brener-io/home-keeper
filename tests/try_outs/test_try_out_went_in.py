"""
A try-out that went in as one new commit on the Git server, where work goes on after that.
"""

from __future__ import annotations

import re
from collections.abc import Callable

import pytest
from conftest import Repo
from with_try_outs import HOW, PLAN, Tried, add_server, commit, edit, find_folder, keep, keep_well, list_branches, read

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


def bring_in_newest(tried: Tried) -> None:
    """
    Into the try-out, where both sides added the settings by now, so those are settled by hand.
    """
    assert keep(tried, "--apply").returncode == 1
    tried.there.git("checkout", "--ours", "--", ".home-keeper/config.json")
    commit(tried.there, "Bring in the newest work")
    tried.mine.git("push", "-q", "origin", tried.branch)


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
    assert "nowhere else" not in ask(tried, "remove")
    remove_and_bring_back(tried)


def remove_and_bring_back(tried: Tried) -> None:
    """
    With the command that it gives, because by the files alone it can be wrong about what is in.
    """
    last = read(tried.mine, "rev-parse", tried.branch)
    asked = r"^No branch of your own has the last commit of the try-out itself\. .+: git (branch .+)$"
    assert re.search(asked, ask(tried, "remove"), re.MULTILINE)
    said = re.findall(asked, ask(tried, "remove", "--apply"), re.MULTILINE)
    assert list_branches(tried.mine) == [tried.starting_point, "main"]
    tried.mine.git(*said[0].split())
    assert read(tried.mine, "rev-parse", tried.branch) == last


def test_what_went_in_with_its_own_commits_needs_no_way_back_to_them(tried: Tried, server: Repo) -> None:
    server.git("merge", "-q", "--no-ff", "--no-edit", f"origin/{tried.branch}")
    bring_here(server, tried, is_pulled=True, is_deleted=True)
    assert "No branch of your own" not in ask(tried, "remove", "--apply")


def test_a_branch_that_was_only_seen_on_the_server_is_no_other_place_for_it(tried: Tried, server: Repo) -> None:
    """
    It can be gone there by now: Git keeps what it saw until somebody asks it to look again and clean up.
    """
    name = "chore/clean-notes"
    squash(server, tried)
    edit(tried.there, "docs/how.md", "Way 3 goes", "Way 3 now goes")
    tried.mine.git("push", "-q", "origin", f"{tried.branch}:{name}")
    server.git("push", "-q", "origin", "main", f":{name}", f":{tried.branch}")
    tried.mine.git("fetch", "-q")
    tried.mine.git("merge", "-q", "--ff-only", "origin/main")
    remove_and_bring_back(tried)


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
    bring_in_newest(tried)
    squash(server, tried)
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


def undo_a_line_beside_an_edit(theirs: Repo) -> None:
    theirs.write("docs/how.md", HOW.replace("Way 18 goes", "Way 18 now goes"))
    commit(theirs, "Way 19 is still needed")


def undo_one_number(theirs: Repo) -> None:
    theirs.write("docs/old.md", "# Old\n\nThis is finished.\n")
    commit(theirs, "Keep the old note")


@pytest.mark.parametrize(
    "undo",
    [
        undo_the_clean_up,
        undo_it_and_edit_the_same_lines,
        undo_it_and_set_home_keeper_up_again,
        undo_a_line_beside_an_edit,
        undo_one_number,
    ],
)
def test_what_was_undone_after_it_went_in_can_be_brought_back(
    tried: Tried, server: Repo, undo: Callable[[Repo], None]
) -> None:
    """
    Nothing looks for that, because the files can't show it for sure.
    """
    squash(server, tried)
    undo(server)
    bring_here(server, tried, is_pulled=True, is_deleted=True)
    remove_and_bring_back(tried)


def test_a_correction_that_was_undone_after_it_went_in_can_be_brought_back(tried: Tried, server: Repo) -> None:
    squash(server, tried)
    bring_here(server, tried, is_pulled=True, is_deleted=False)
    edit(tried.there, INDEX, SAID_THERE, "Begin with plan.md.")
    bring_in_newest(tried)
    squash(server, tried)
    server.git("revert", "--no-edit", "HEAD")
    bring_here(server, tried, is_pulled=True, is_deleted=True)
    remove_and_bring_back(tried)


def cut_it_by_themselves(theirs: Repo, tried: Tried) -> None:
    theirs.write("docs/how.md", HOW.replace("Way 19 goes like this.\n", ""))
    commit(theirs, "Way 19 is over")


@pytest.mark.parametrize("cut", [squash, cut_it_by_themselves])
@pytest.mark.parametrize("is_reworded", [False, True])
def test_work_that_git_left_out_while_it_joined_both_sides_is_not_said_to_be_in(
    tried: Tried, server: Repo, cut: Callable[[Repo, Tried], None], is_reworded: bool
) -> None:
    cut(server, tried)
    bring_here(server, tried, is_pulled=True, is_deleted=False)
    if is_reworded:
        tried.there.write("docs/how.md", HOW.replace("Way 19 goes like this.", "Way 19 is back."))
        commit(tried.there, "Way 19 is needed")
    take_a_line_back(tried.there)
    commit(tried.there, "Put way 19 back after all")
    if cut is squash:
        bring_in_newest(tried)
    else:
        keep_well(tried, "--apply")
        tried.mine.git("push", "-q", "origin", tried.branch)
    assert "Way 19" not in (tried.there.path / "docs/how.md").read_text(encoding="utf-8")  # without a word from Git
    squash(server, tried)
    bring_here(server, tried, is_pulled=True, is_deleted=True)
    assert "All that you keep" not in ask(tried, "keep")
    said = ask(tried, "remove")
    assert "Put way 19 back after all" in said
    assert "--lose-changes" in said


def test_a_number_that_was_taken_out_does_not_hide_that_the_rest_went_in(tried: Tried, server: Repo) -> None:
    edit(server, "docs/how.md", "Way 19 goes", "Way 19 now goes")
    edit(server, "docs/old.md", "is finished", "is nearly finished")
    bring_here(server, tried, is_pulled=True, is_deleted=False)
    keep_well(tried, "--apply", "--except", "1", "4")
    tried.mine.git("push", "-q", "origin", tried.branch)
    squash(server, tried)
    edit(server, INDEX, SAID_THERE, "Start with how.md.")
    bring_here(server, tried, is_pulled=True, is_deleted=True)
    assert "All that you keep of the try-out is in main.\n" in ask(tried, "keep")


def test_a_choice_of_the_person_does_not_hide_that_it_went_in(tried: Tried, server: Repo) -> None:
    edit(server, INDEX, "See how.md and old.md.", "Start with how.md.")
    bring_here(server, tried, is_pulled=True, is_deleted=False)
    assert keep(tried, "--apply").returncode == 1
    tried.there.git("checkout", "--theirs", "--", INDEX)
    commit(tried.there, "Bring in the newest work")
    tried.mine.git("push", "-q", "origin", tried.branch)
    squash(server, tried)
    bring_here(server, tried, is_pulled=True, is_deleted=True)
    assert "All that you keep of the try-out is in main.\n" in ask(tried, "keep")


@pytest.mark.parametrize("goes_in", ["before that", "after that", "after that, with that in it"])
def test_an_entry_that_they_take_out_of_their_own_note_later_does_not_hide_that_it_went_in(
    tried: Tried, server: Repo, goes_in: str
) -> None:
    edit(server, "docs/how.md", "Way 4 goes", "Busy with login.\nWay 4 goes")
    server.write("docs/new.md", "# New\n")
    commit(server, "A new note")
    bring_here(server, tried, is_pulled=True, is_deleted=False)
    keep_well(tried, "--apply")
    tried.mine.git("push", "-q", "origin", tried.branch)
    if goes_in == "before that":
        squash(server, tried)
    edit(server, "docs/how.md", "Busy with login.\n", "")
    server.git("rm", "-q", "docs/new.md")
    commit(server, "The new note is done")
    if goes_in == "after that, with that in it":
        bring_here(server, tried, is_pulled=True, is_deleted=False)
        keep_well(tried, "--apply")
        tried.mine.git("push", "-q", "origin", tried.branch)
    if goes_in != "before that":
        squash(server, tried)
    bring_here(server, tried, is_pulled=True, is_deleted=True)
    assert "All that you keep of the try-out is in main.\n" in ask(tried, "keep")
    assert "--lose-changes" not in ask(tried, "remove")


@pytest.mark.parametrize("rule", ["merge=union", "-merge"])
def test_another_way_of_joining_lines_than_that_of_git_makes_it_unsure(tried: Tried, server: Repo, rule: str) -> None:
    server.write(".gitattributes", f"docs/how.md {rule}\n")
    commit(server, "Join it in another way")
    squash(server, tried)
    edit(server, "docs/how.md", "Way 5 goes", "Way 5 now goes")
    bring_here(server, tried, is_pulled=True, is_deleted=True)
    edit(tried.there, "docs/how.md", "Way 5 goes like this.\n", "", "Way 5 is finished")
    assert "All that you keep" not in ask(tried, "keep")
    said = ask(tried, "remove")
    assert "Way 5 is finished" in said
    assert "--lose-changes" in said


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


def test_the_same_setup_is_not_all_of_a_try_out_that_has_nothing_else(bare_repo: Repo) -> None:
    bare_repo.write("AGENTS.md", "# Rules\n")
    bare_repo.commit()
    assert bare_repo.keeper("try-out", "start").returncode == 0
    folder = find_folder(bare_repo)
    tried = Tried(bare_repo, bare_repo.at(folder), folder.name.rpartition("-try-out-")[2])
    tried.mine.git("checkout", tried.branch, "--", ".")
    commit(tried.mine, "Set home-keeper up on my own")
    assert "is in main" not in ask(tried)
    assert "is in main" not in ask(tried, "keep")


def test_a_part_that_somebody_took_over_does_not_count_as_all_of_it(tried: Tried, server: Repo) -> None:
    server.git("cherry-pick", f"origin/{tried.branch}~5", f"origin/{tried.branch}~3")  # numbers 1 and 3
    edit(server, INDEX, SAID_THERE, "Start with how.md.")
    bring_here(server, tried, is_pulled=True, is_deleted=True)
    assert "is in main" not in ask(tried)
    assert "is in main" not in ask(tried, "keep")
    assert "Move the plan to docs" in ask(tried, "remove")
