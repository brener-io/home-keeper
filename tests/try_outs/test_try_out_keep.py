"""
A try-out that the person keeps, all of it or without some numbers of its clean-up.
"""

from __future__ import annotations

import json
import re
from collections.abc import Callable
from typing import Any

import pytest
from conftest import Repo
from with_try_outs import (
    HOW,
    PLAN,
    Tried,
    add_server,
    commit,
    edit,
    edit_mine,
    keep,
    keep_well,
    list_branches,
    merge_here,
    push_from_elsewhere,
    read,
    squash_here,
)


def leave_out(tried: Tried, *numbers: str) -> str:
    """
    Of numbers that a note which stays still names something of, so that has to be put right first.
    """
    done = keep(tried, "--apply", "--except", *numbers)
    assert (done.returncode, done.stderr) == (1, "")
    return done.stdout


def read_record(tried: Tried) -> dict[str, Any]:
    """
    What the settings in the try-out remember.
    """
    return json.loads((tried.there.path / ".home-keeper/config.json").read_text(encoding="utf-8"))["try_out"]


# Before the person chooses


def test_it_names_each_number_and_what_builds_on_it(tried: Tried) -> None:
    before = read(tried.mine, "for-each-ref")
    said = keep_well(tried)
    assert "  2: Move the plan to docs. Put back the third step\n" in said
    assert "     3 builds on it: docs/index.md links to docs/plan.md\n" in said
    assert said.count("builds on it") == 1
    assert "It goes into main." in said
    assert read(tried.mine, "for-each-ref") == before


def test_a_later_number_that_changes_the_same_note_builds_on_it(tried: Tried) -> None:
    tried.there.write("docs/how.md", HOW.replace("Way 18 goes like this.\n", ""))
    commit(tried.there, "5: Shorten it more")
    said = keep_well(tried)
    assert "     5 builds on it: it changes docs/how.md too\n" in said


# All of it except some numbers


def test_a_number_that_is_left_out_goes_with_all_of_its_commits(tried: Tried) -> None:
    head = read(tried.mine, "rev-parse", "HEAD")
    said = leave_out(tried, "2")
    assert "Taken out: 2.\n" in said
    assert (tried.there.path / "PLAN.md").read_text(encoding="utf-8") == PLAN
    assert not (tried.there.path / "docs/plan.md").exists()
    assert "PLAN.md" in (tried.there.path / "AGENTS.md").read_text(encoding="utf-8")
    assert not (tried.there.path / "docs/old.md").exists()
    assert "Way 19" not in (tried.there.path / "docs/how.md").read_text(encoding="utf-8")
    assert "  - docs/index.md names docs/plan.md\n" in said
    assert read(tried.mine, "rev-parse", "HEAD") == head
    assert read(tried.there, "status", "--short") == ""


def test_what_names_a_note_that_went_is_put_right_before_it_goes_on(tried: Tried) -> None:
    leave_out(tried, "2", "4")
    said = keep_well(tried)
    assert "Taken out: 2 and 4.\n" in said
    assert "docs/index.md names docs/plan.md" in said
    assert read_record(tried)["starting_commit"] == ""
    tried.there.write("docs/index.md", "# Index\n\nSee how.md, old.md and PLAN.md.\n")
    commit(tried.there, "Name the plan where it is")
    said = keep_well(tried, "--apply")
    assert "names docs/plan.md" not in said
    assert "It is ready to go into main" in said
    index = read(tried.there, "rev-parse", "HEAD:docs/index.md")
    assert read_record(tried)["notes"]["docs/index.md"] == index


def revert(tried: Tried, message: str) -> None:
    tried.there.git("revert", "--no-edit", read(tried.there, "log", "-1", "--format=%H", f"--grep=^{message}$"))


def test_a_number_that_was_put_back_is_in_again_and_can_be_left_out_again(tried: Tried) -> None:
    leave_out(tried, "2", "4")
    revert(tried, "Take out 2 and 4")
    assert "Taken out" not in keep_well(tried)
    said = leave_out(tried, "2")
    assert "Taken out: 2.\n" in said
    assert (tried.there.path / "PLAN.md").exists()
    assert not (tried.there.path / "docs/plan.md").exists()
    assert not (tried.there.path / "docs/old.md").exists()


def test_the_last_word_counts_when_a_number_goes_back_and_forth(tried: Tried) -> None:
    keep_well(tried, "--apply", "--except", "4")
    revert(tried, "Take out 4")
    revert(tried, 'Revert "Take out 4"')
    assert "Taken out: 4.\n" in keep_well(tried)
    tried.there.git("rm", "-q", "docs/old.md")
    commit(tried.there, "4: Remove it after all")
    assert "Taken out" not in keep_well(tried)
    assert "Taken out: 4.\n" in keep_well(tried, "--apply", "--except", "4")
    assert (tried.there.path / "docs/old.md").exists()


def test_a_note_that_still_names_it_does_not_hold_it_up_twice(tried: Tried) -> None:
    leave_out(tried, "2")
    assert "It is ready to go into main" in keep_well(tried, "--apply")


def test_a_number_that_cannot_go_alone_is_left_with_all_the_rest(tried: Tried) -> None:
    tried.there.write("docs/how.md", "# How\n\nAll in one line.\n")
    commit(tried.there, "5: Shorten it more")
    before = read(tried.there, "rev-parse", "HEAD")
    done = keep(tried, "--apply", "--except", "1")
    assert (done.returncode, done.stdout) == (2, "")
    assert "docs/how.md" in done.stderr
    assert "Nothing was changed" in done.stderr
    assert read(tried.there, "rev-parse", "HEAD") == before
    assert read(tried.there, "status") == f"On branch {tried.branch}\nnothing to commit, working tree clean"
    assert "Taken out: 1 and 5." in keep_well(tried, "--apply", "--except", "1", "5")


def test_a_number_that_is_not_there_is_named(tried: Tried) -> None:
    done = keep(tried, "--apply", "--except", "2", "7")
    assert done.returncode == 2
    assert "7" in done.stderr
    assert "docs/plan.md" in read(tried.there, "ls-files")


@pytest.mark.parametrize("more", [[], ["--except", "2"]])
def test_work_in_the_folder_that_is_not_committed_comes_first(tried: Tried, more: list[str]) -> None:
    tried.there.write("docs/how.md", "half a tho")
    before = read(tried.there, "rev-parse", "HEAD")
    done = keep(tried, "--apply", *more)
    assert done.returncode == 2
    assert "docs/how.md" in done.stderr
    assert read(tried.there, "rev-parse", "HEAD") == before
    assert (tried.there.path / "docs/how.md").read_text(encoding="utf-8") == "half a tho"


# What the settings remember


def test_the_settings_remember_the_starting_point_and_how_the_clean_up_left_each_note(tried: Tried) -> None:
    start = read(tried.mine, "rev-parse", "HEAD")
    left = {path: read(tried.there, "rev-parse", f"HEAD:{path}") for path in ("AGENTS.md", "docs/plan.md")}
    tried.mine.write("docs/plan-b.md", "# Another plan\n")
    commit(tried.mine, "My own work")
    keep_well(tried, "--apply")
    record = read_record(tried)
    assert record["starting_commit"] == start
    assert record["moved"] == {"docs/plan.md": "PLAN.md"}
    assert {path: record["notes"][path] for path in left} == left
    assert (record["notes"]["PLAN.md"], record["notes"]["docs/old.md"]) == ("", "")
    assert set(record["notes"]) == {
        "AGENTS.md",
        "PLAN.md",
        "docs/plan.md",
        "docs/how.md",
        "docs/index.md",
        "docs/old.md",
    }


# The person's newest work


def test_their_newest_work_comes_in_and_is_named_where_both_changed_a_note(tried: Tried) -> None:
    edit_mine(tried, "PLAN.md", "Step 30 of the plan", "Step 30, which is new,")
    edit_mine(tried, "docs/how.md", "Way 2 goes", "Way 2 now goes")
    tried.there.write("docs/plan.md", PLAN.replace("Step 5 of", "Step five of"))
    commit(tried.there, "2: Write a number in full")
    tried.mine.git("config", "merge.renames", "false")
    tried.mine.write("loose.md", "x")
    said = keep_well(tried, "--apply")
    text = (tried.there.path / "docs/plan.md").read_text(encoding="utf-8")
    assert "Step 30, which is new," in text
    assert "Step five of" in text
    assert "both changes are in now" in said
    assert "  - docs/plan.md (it was PLAN.md)\n" in said
    assert "  - docs/how.md\n" in said
    assert "docs/old.md" not in said
    assert "  - loose.md\n" in said
    assert keep_well(tried) == said


def test_what_git_cannot_join_waits_for_the_person(tried: Tried) -> None:
    tried.there.write("docs/how.md", HOW.replace("Way 2 goes like this.", "Way 2 is short."))
    commit(tried.there, "1: Shorten it more")
    edit_mine(tried, "docs/how.md", "Way 2 goes like this.", "Way 2 goes like that.")
    edit_mine(tried, "docs/old.md", "This is finished.", "This is not finished.")
    edit_mine(tried, "PLAN.md", "Step 30 of the plan", "Step 30, which is new,")
    done = keep(tried, "--apply")
    assert (done.returncode, done.stderr) == (1, "")
    assert "  - docs/how.md\n" in done.stdout
    texts = [
        text if text.startswith("it isn't") else read(tried.mine, *text.split()[1:])
        for text in re.findall(r"^      the (?:try-out|person): +(.+)$", done.stdout, re.MULTILINE)
    ]
    assert "Way 2 is short." in texts[0]
    assert "Way 2 goes like that." in texts[1]
    assert texts[2] == "it isn't there"
    assert "This is not finished." in texts[3]
    assert "docs/plan.md (it was PLAN.md)" in done.stdout.split("Git joined them")[1]
    assert keep(tried).stdout == done.stdout
    assert "is half done" in tried.mine.keeper("try-out").stdout
    tried.there.write("docs/how.md", HOW)
    tried.there.git("add", "--all")
    tried.there.git("commit", "-q", "--no-edit")
    assert "It is ready to go into main" in keep_well(tried)


def test_work_that_came_later_can_still_come_in(tried: Tried) -> None:
    edit_mine(tried, "docs/how.md", "Way 2 goes", "Way 2 now goes")
    keep_well(tried, "--apply")
    record = read_record(tried)
    edit_mine(tried, "docs/how.md", "Way 4 goes", "Way 4 now goes")
    assert "main has newer commits" in keep_well(tried)
    assert "It is ready to go into main" in keep_well(tried, "--apply")
    assert "Way 4 now goes" in (tried.there.path / "docs/how.md").read_text(encoding="utf-8")
    assert read_record(tried) == record
    assert "1 can't be taken out any more" in refuse(tried, "--apply", "--except", "1")


@pytest.mark.parametrize("has_newer_work", [False, True])
def test_a_correction_after_it_was_ready_still_belongs_to_the_clean_up(tried: Tried, has_newer_work: bool) -> None:
    if has_newer_work:
        edit_mine(tried, "docs/how.md", "Way 2 goes", "Way 2 now goes")
    keep_well(tried, "--apply")
    record = read_record(tried)
    tried.there.write("docs/plan.md", PLAN + "The rest is in more.md.\n")
    tried.there.write("docs/more.md", "# More\n\nA hinge.\n")
    commit(tried.there, "Put right what the check found")
    said = keep_well(tried)
    assert "It is ready" not in said
    assert "the settings don't have the latest corrections" in said
    assert read_record(tried) == record
    assert "It is ready to go into main" in keep_well(tried, "--apply")
    assert "It is ready to go into main" in keep_well(tried)
    left = {path: read(tried.there, "rev-parse", f"HEAD:{path}") for path in ("docs/plan.md", "docs/more.md")}
    assert read_record(tried) == {**record, "notes": {**record["notes"], **left}}


def test_a_correction_of_a_note_that_the_person_changed_too_leaves_it_theirs(tried: Tried) -> None:
    edit_mine(tried, "docs/how.md", "Way 2 goes", "Way 2 now goes")
    keep_well(tried, "--apply")
    record = read_record(tried)
    how = (tried.there.path / "docs/how.md").read_text(encoding="utf-8")
    tried.there.write("docs/how.md", how.replace("Way 2 now goes like this.\n", ""))
    tried.there.write("docs/index.md", "# Index\n\nWay 2 now goes like this. See how.md and plan.md.\n")
    commit(tried.there, "Their second way belongs in the index")
    assert "It is ready to go into main" in keep_well(tried)
    tried.there.write("docs/plan.md", PLAN + "The end.\n")
    commit(tried.there, "End the plan")
    assert "It is ready to go into main" in keep_well(tried, "--apply")
    plan = read(tried.there, "rev-parse", "HEAD:docs/plan.md")
    assert read_record(tried) == {**record, "notes": {**record["notes"], "docs/plan.md": plan}}


def test_making_it_ready_leaves_their_branch_alone_and_runs_no_hook(tried: Tried) -> None:
    for name in ("pre-commit", "post-commit", "post-merge", "commit-msg", "post-checkout"):
        tried.mine.write(f".git/hooks/{name}", f"#!/bin/sh\necho ran >>'{tried.mine.path.parent}/ran'\n")
        (tried.mine.path / ".git/hooks" / name).chmod(0o755)
    head = read(tried.mine, "rev-parse", "main")
    keep_well(tried, "--apply")
    assert not (tried.mine.path.parent / "ran").exists()
    assert read(tried.mine, "rev-parse", "main") == head


# Newer work on the Git server


def read_catch_up(said: str) -> list[str]:
    """
    The command that brings the person's own branch up to date.
    """
    return re.findall(r"^  git (.+ origin/main)$", said, re.MULTILINE)[0].split()


def test_newer_work_on_the_server_comes_before_ready(tried: Tried) -> None:
    push_from_elsewhere(tried, "docs/how.md", "Way 2 goes", "Way 2 now goes")
    done = keep(tried, "--apply")
    assert (done.returncode, done.stderr) == (1, "")
    assert "origin/main has work that main doesn't have yet.\n" in done.stdout
    assert "It is ready to go into" not in done.stdout
    assert "merge it here" not in done.stdout
    tried.mine.git(*read_catch_up(done.stdout))
    assert "main has newer commits" in keep_well(tried)
    assert "It is ready to go into main" in keep_well(tried, "--apply")
    assert "Way 2 now goes" in (tried.there.path / "docs/how.md").read_text(encoding="utf-8")


def look(tried: Tried) -> str:
    done = tried.mine.keeper("try-out")
    assert (done.returncode, done.stderr) == (0, "")
    return done.stdout.splitlines()[0]


def test_newer_work_on_the_server_is_named_before_the_choice_too(tried: Tried) -> None:
    push_from_elsewhere(tried, "docs/how.md", "Way 2 goes", "Way 2 now goes")
    ahead = "origin/main has work that main doesn't have yet"
    assert look(tried) == (
        f"How far it is: made, and you can choose. {ahead}. Before you keep it, bring main up to date. "
        "To see it and choose: home_keeper.py try-out result"
    )
    said = keep_well(tried)
    assert f"{ahead}.\n" in said
    assert "  2: Move the plan to docs. Put back the third step\n" in said
    assert "keep --apply" not in said
    tried.mine.git(*read_catch_up(said))
    assert ahead not in look(tried)
    assert "keep --apply" in keep_well(tried)


def test_newer_work_on_the_server_is_named_after_a_part_was_taken_out(tried: Tried) -> None:
    push_from_elsewhere(tried, "docs/how.md", "Way 2 goes", "Way 2 now goes")
    said = leave_out(tried, "2")
    assert "docs/index.md names docs/plan.md" in said
    assert "origin/main has work that main doesn't have yet.\n" in said
    assert "Before you keep it, bring main up to date. To go on: home_keeper.py try-out keep" in look(tried)
    tried.mine.git(*read_catch_up(said))
    assert "origin/main" not in keep_well(tried)


def test_with_nothing_newer_on_the_server_it_is_ready_as_ever(tried: Tried) -> None:
    push_from_elsewhere(tried, "docs/how.md", "Way 2 goes", "Way 2 now goes")
    tried.mine.git("merge", "-q", "--ff-only", "origin/main")
    edit_mine(tried, "docs/how.md", "Way 4 goes", "Way 4 now goes")  # so the server is behind
    said = keep_well(tried, "--apply")
    assert "It is ready to go into main" in said
    assert "doesn't have yet" not in said + look(tried)


@pytest.mark.parametrize("follows", [False, True])
def test_another_branch_only_counts_on_the_server_when_theirs_follows_it(tried: Tried, follows: bool) -> None:
    push_from_elsewhere(tried, "docs/how.md", "Way 2 goes", "Way 2 now goes")
    tried.mine.git("switch", "-q", "-c", "feature")
    if follows:
        tried.mine.git("branch", "-q", "--set-upstream-to=origin/main")
    said = keep(tried, "--apply").stdout
    assert ("origin/main has work that feature doesn't have yet.\n" in said) == follows
    assert ("It is ready to go into feature" in said) == (not follows)


def test_work_of_both_sides_comes_in_and_a_file_that_git_ignores_is_named_first(tried: Tried) -> None:
    edit_mine(tried, "docs/how.md", "Way 4 goes", "Way 4 now goes")
    tried.mine.write(".git/info/exclude", "docs/new.md\n")
    tried.mine.write("docs/new.md", "my own list, only here\n")
    push_from_elsewhere(tried, "docs/how.md", "Way 12 goes", "Way 12 now goes")
    theirs = tried.mine.at(tried.mine.path.with_name("theirs"))
    theirs.write("docs/new.md", "# New\n")
    commit(theirs, "A new note")
    theirs.git("push", "-q", "origin", "HEAD:main")
    tried.mine.git("fetch", "-q")
    said = keep(tried, "--apply").stdout
    assert "a file of origin/main would take their place:\n  - docs/new.md\n" in said
    assert " merge " not in said
    assert said.count("home_keeper.py try-out keep\n") == 1
    (tried.mine.path / "docs/new.md").unlink()
    tried.mine.git(*read_catch_up(keep_well(tried)))
    assert "It is ready to go into main" in keep_well(tried, "--apply")
    how = (tried.there.path / "docs/how.md").read_text(encoding="utf-8")
    assert "Way 4 now goes" in how
    assert "Way 12 now goes" in how


@pytest.mark.parametrize("allowed", ["only", "false"])
def test_every_merge_works_whatever_they_set_for_their_own(tried: Tried, allowed: str) -> None:
    tried.mine.git("config", "merge.ff", allowed)
    edit_mine(tried, "docs/how.md", "Way 4 goes", "Way 4 now goes")
    push_from_elsewhere(tried, "docs/how.md", "Way 2 goes", "Way 2 now goes")
    edit_mine(tried, "PLAN.md", "Step 30 of the plan", "Step 30, which is new,")
    tried.mine.git(*read_catch_up(keep_well(tried)))
    assert "It is ready to go into main" in keep_well(tried, "--apply")
    merge_here(tried)
    assert "All that you keep of the try-out is in main." in keep_well(tried)


def push_and_rewrite(tried: Tried) -> None:
    tried.mine.git("switch", "-q", "-c", "feature")
    tried.mine.write("app.py", "x = 1\n")
    commit(tried.mine, "Mine")
    tried.mine.git("push", "-q", "-u", "origin", "feature")
    tried.mine.write("app.py", "x = 2\n")
    tried.mine.git("commit", "-q", "-a", "--amend", "--no-verify", "-m", "Mine, better")


def test_what_they_rewrote_themselves_is_no_newer_work_on_the_server(tried: Tried) -> None:
    push_from_elsewhere(tried, "docs/how.md", "Way 2 goes", "Way 2 now goes")
    push_and_rewrite(tried)
    assert "doesn't have yet" not in look(tried)
    said = keep_well(tried, "--apply")
    assert "It is ready to go into feature" in said
    assert "origin/feature" not in said


def test_work_of_somebody_else_on_top_of_what_they_rewrote_is_newer(tried: Tried) -> None:
    push_from_elsewhere(tried, "docs/how.md", "Way 2 goes", "Way 2 now goes")
    push_and_rewrite(tried)
    theirs = tried.mine.at(tried.mine.path.with_name("theirs"))
    theirs.git("fetch", "-q")
    theirs.git("switch", "-q", "feature")
    edit(theirs, "docs/how.md", "Way 4 goes", "Way 4 now goes")
    theirs.git("push", "-q", "origin", "feature")
    tried.mine.git("fetch", "-q")
    assert "origin/feature has work that feature doesn't have yet." in look(tried)


def test_work_of_somebody_else_that_they_had_and_went_back_from_is_newer(tried: Tried) -> None:
    push_from_elsewhere(tried, "docs/how.md", "Way 2 goes", "Way 2 now goes")
    tried.mine.git("merge", "-q", "--ff-only", "origin/main")
    tried.mine.write("app.py", "x = 1\n")
    commit(tried.mine, "Mine, on top of that")
    tried.mine.git("reset", "-q", "--hard", "HEAD~2")
    ahead = "origin/main has work that main doesn't have yet."
    assert ahead in look(tried)
    done = keep(tried, "--apply")
    assert ahead in done.stdout
    assert "ready to go into" not in done.stdout


def test_uncommitted_work_that_stops_the_merge_stays_as_it_is(tried: Tried) -> None:
    push_from_elsewhere(tried, "docs/how.md", "Way 2 goes", "Way 2 now goes")
    asked = read_catch_up(keep_well(tried))
    mine = HOW.replace("Way 8 goes", "Way 8 now go")
    tried.mine.write("docs/how.md", mine)
    done = tried.mine.run("git", *asked)
    assert done.returncode != 0
    assert "docs/how.md" in done.stderr
    assert (tried.mine.path / "docs/how.md").read_text(encoding="utf-8") == mine
    commit(tried.mine, "Save what I had")
    tried.mine.git(*read_catch_up(keep_well(tried)))
    assert "It is ready to go into main" in keep_well(tried, "--apply")


# What it says no to, and where it sends a later session


def refuse(tried: Tried, *more: str) -> str:
    """
    What it says when it does nothing at all.
    """
    before = read(tried.mine, "for-each-ref"), read(tried.there, "status", "--short")
    done = keep(tried, *more)
    assert (done.returncode, done.stdout) == (2, "")
    assert "Nothing was changed." in done.stderr
    assert (read(tried.mine, "for-each-ref"), read(tried.there, "status", "--short")) == before
    return done.stderr


def test_newer_commits_do_not_hide_that_a_pull_request_can_be_open(tried: Tried) -> None:
    add_server(tried)
    keep_well(tried, "--apply")
    tried.mine.git("push", "-q", "origin", tried.branch)
    edit_mine(tried, "docs/how.md", "Way 2 goes", "Way 2 now goes")
    said = keep_well(tried)
    assert "main has newer commits" in said
    assert "is on a Git server already" in said


def test_from_the_separate_folder_it_says_where_to_do_this(tried: Tried) -> None:
    done = tried.there.keeper("try-out", "keep")
    assert done.returncode == 2
    assert f"Go to your own folder, {tried.mine.path}, and do this there." in done.stderr


@pytest.mark.parametrize("more", [[], ["--apply", "--except", "2"]])
def test_another_branch_in_the_separate_folder_stops_it(tried: Tried, more: list[str]) -> None:
    tried.there.git("switch", "-q", "-c", "something-else")
    assert f"git switch {tried.branch}" in refuse(tried, *more)
    tried.there.git("switch", "-q", tried.branch)
    assert "It goes into main." in keep_well(tried)


@pytest.mark.parametrize(
    ("text", "said"), [("{,}\n", "not valid JSON"), ('{"new_thing": 1}\n', "unknown setting new_thing"), (None, "")]
)
def test_settings_that_cannot_be_read_stop_it_before_a_number_goes(tried: Tried, text: str | None, said: str) -> None:
    file = tried.there.path / ".home-keeper/config.json"
    if text is None:
        file.unlink()
    else:
        file.write_text(text, encoding="utf-8")
    commit(tried.there, "Edit the settings by hand")
    for more in ([], ["--apply", "--except", "4"]):
        problem = refuse(tried, *more)
        assert said in problem
        assert f"{file}" in problem


def refuse_unread_settings(tried: Tried) -> None:
    for more in ([], ["--apply"]):
        problem = refuse(tried, *more)
        assert "not valid JSON" in problem
        assert f"{tried.there.path / '.home-keeper/config.json'}" in problem


def test_settings_that_cannot_be_read_stop_it_while_a_merge_is_half_done(tried: Tried) -> None:
    tried.there.write("docs/how.md", HOW.replace("Way 2 goes like this.", "Way 2 is short."))
    tried.there.write(".home-keeper/config.json", "{,}\n")
    commit(tried.there, "1: Shorten it more, and break the settings")
    edit_mine(tried, "docs/how.md", "Way 2 goes like this.", "Way 2 goes like that.")
    assert tried.there.run("git", "merge", "-q", "main").returncode == 1
    assert read(tried.there, "rev-parse", "MERGE_HEAD") == read(tried.mine, "rev-parse", "main")
    refuse_unread_settings(tried)


def test_settings_that_cannot_be_read_stop_it_when_all_of_it_is_in_their_branch(tried: Tried) -> None:
    tried.there.write(".home-keeper/config.json", "{,}\n")
    commit(tried.there, "Break the settings")
    tried.mine.git("merge", "-q", "--ff-only", tried.branch)
    refuse_unread_settings(tried)


def test_broken_settings_that_come_in_with_their_newest_work_are_not_called_ready(tried: Tried) -> None:
    keep_well(tried, "--apply")
    merge_here(tried)
    tried.mine.write(".home-keeper/config.json", "{,}\n")
    commit(tried.mine, "Break the settings")
    tried.there.write("more.txt", "x\n")
    commit(tried.there, "Add a file")
    done = keep(tried, "--apply")
    assert done.returncode == 2
    assert "not valid JSON" in done.stderr
    assert "It is ready" not in done.stdout


def refuse_as_a_whole(tried: Tried) -> str:
    """
    Where it says the same with and without a yes, and has nothing that it could have changed.
    """
    before = read(tried.mine, "for-each-ref")
    done, applied = keep(tried), keep(tried, "--apply")
    assert (done.returncode, done.stdout) == (applied.returncode, applied.stdout) == (2, "")
    assert done.stderr == applied.stderr
    assert read(tried.mine, "for-each-ref") == before
    return done.stderr


def test_one_that_was_stopped_while_it_was_being_made_cannot_be_kept(tried: Tried) -> None:
    mark = read(tried.mine, "for-each-ref", "--format=%(refname)", "refs/home-keeper")
    tried.mine.git("update-ref", mark, "HEAD")  # where it is until the setup is in
    assert "a part of the try-out is gone, so it can't be kept" in refuse_as_a_whole(tried)


@pytest.mark.parametrize("part", ["branch", "starting_point"])
def test_one_without_all_of_its_branches_cannot_be_kept(tried: Tried, part: str) -> None:
    tried.there.git("switch", "-q", "--detach")
    tried.mine.git("branch", "-q", "-D", getattr(tried, part))
    assert "a part of the try-out is gone, so it can't be kept" in refuse_as_a_whole(tried)


def test_without_a_branch_of_their_own_there_is_nothing_for_it_to_go_into(tried: Tried) -> None:
    tried.mine.git("switch", "-q", "--detach")
    assert "you are not on a branch of your own" in refuse_as_a_whole(tried)
    tried.mine.git("switch", "-q", "main")
    keep_well(tried, "--apply")
    tried.mine.git("switch", "-q", "--detach")
    assert "you are not on a branch of your own" in refuse_as_a_whole(tried)


def test_numbers_to_leave_out_are_never_dropped_without_a_word(tried: Tried) -> None:
    assert "--apply" in refuse(tried, "--except", "4")
    edit_mine(tried, "docs/how.md", "Way 19 goes", "Way 19 now goes")
    leave_out(tried, "2")
    tried.there.write("docs/index.md", "# Index\n\nSee how.md, old.md and PLAN.md.\n")
    commit(tried.there, "Name the plan where it is")
    assert "Git can't join these" in keep(tried, "--apply", "--except", "2").stdout
    assert "4 can't be taken out any more" in refuse(tried, "--apply", "--except", "4")
    tried.there.git("add", "-A")
    tried.there.git("commit", "-q", "--no-verify", "--no-edit")
    assert "4 can't be taken out any more" in refuse(tried, "--apply", "--except", "2", "4")
    merge_here(tried)
    assert "4 can't be taken out any more" in refuse(tried, "--apply", "--except", "4")
    assert "is in main." in keep_well(tried, "--apply", "--except", "2")


# Into their branch, and what is left then


def look_at_remove(tried: Tried, *more: str) -> str:
    done = tried.mine.keeper("try-out", "remove", *more)
    assert (done.returncode, done.stderr) == (0, "")
    return done.stdout


def add_status(tried: Tried) -> None:
    """
    The person has a list that Git ignores, and the try-out makes a note in the same place.
    """
    tried.mine.write(".git/info/exclude", "STATUS.md\n")
    tried.mine.write("STATUS.md", "my own list, only here\n")
    tried.there.write("STATUS.md", "# Status\n\nNothing yet.\n")
    tried.there.git("add", "-f", "STATUS.md")
    tried.there.git("commit", "-q", "--no-verify", "-m", "5: A note for where it stands")


def test_a_file_that_git_ignores_is_named_before_the_yes_and_never_overwritten(tried: Tried) -> None:
    keep_well(tried, "--apply")
    asked = re.findall(r"^  merge it here: git (.+)$", keep_well(tried), re.MULTILINE)[0]
    add_status(tried)
    for more in (["--apply"], []):
        said = keep_well(tried, *more)
        assert "  - STATUS.md\n" in said
        assert "merge it here: git" not in said
    done = tried.mine.run("git", *asked.split())  # found earlier, before that note was there
    assert done.returncode != 0
    assert "STATUS.md" in done.stderr
    assert (tried.mine.path / "STATUS.md").read_text(encoding="utf-8") == "my own list, only here\n"
    (tried.mine.path / "STATUS.md").rename(tried.mine.path.parent / "my-list.md")
    merge_here(tried)
    assert "Nothing yet." in (tried.mine.path / "STATUS.md").read_text(encoding="utf-8")


def test_it_is_named_in_the_first_look_too_also_when_it_has_the_name_of_a_folder(tried: Tried) -> None:
    tried.mine.write(".git/info/exclude", "ideas\nlater.md\n")
    tried.mine.write("ideas", "my own list, only here\n")
    tried.mine.write("later.md/mine.txt", "only here too\n")
    tried.there.write("ideas/new.md", "# New\n")
    tried.there.write("later.md", "# Later\n")
    tried.there.git("add", "-f", "ideas/new.md", "later.md")
    tried.there.git("commit", "-q", "--no-verify", "-m", "5: Two new notes")
    said = keep_well(tried)
    assert "  - ideas\n" in said
    assert "  - later.md/mine.txt\n" in said


@pytest.mark.parametrize("has_own_work", [False, True])
def test_bringing_their_branch_up_to_date_does_not_overwrite_it_either(tried: Tried, has_own_work: bool) -> None:
    add_server(tried)
    add_status(tried)
    keep_well(tried, "--apply")
    tried.mine.git("push", "-q", "origin", f"{tried.branch}:main")
    if has_own_work:  # then Git can't be told to leave the file alone
        edit_mine(tried, "docs/how.md", "Way 2 goes", "Way 2 now goes")
    said = keep_well(tried)
    assert "is in origin/main." in said
    assert "  - STATUS.md\n" in said
    assert "merge" not in said.split("STATUS.md")[1]
    (tried.mine.path / "STATUS.md").unlink()
    asked = re.findall(r"^  git (.+ origin/main)$", keep_well(tried), re.MULTILINE)[0]
    assert ("--no-overwrite-ignore" in asked) != has_own_work
    tried.mine.git(*asked.split())
    assert "is in main." in keep_well(tried)


ONLY_THERE = "a list that is only in the separate folder\n"


def test_their_newest_work_never_overwrites_a_file_that_git_ignores_in_the_folder(tried: Tried) -> None:
    tried.mine.write(".git/info/exclude", "STATUS.md\n")
    tried.there.write("STATUS.md", ONLY_THERE)
    tried.mine.write("STATUS.md", "# Status\n\nNothing yet.\n")
    tried.mine.git("add", "-f", "STATUS.md")
    tried.mine.git("commit", "-q", "--no-verify", "-m", "My own work")
    for more in ([], ["--except", "4"]):
        assert "STATUS.md" in refuse(tried, "--apply", *more)
        assert (tried.there.path / "STATUS.md").read_text(encoding="utf-8") == ONLY_THERE
    (tried.there.path / "STATUS.md").rename(tried.mine.path.parent / "my-list.md")
    keep_well(tried, "--apply")
    assert "Nothing yet." in (tried.there.path / "STATUS.md").read_text(encoding="utf-8")


def test_taking_a_number_out_never_overwrites_one_either(tried: Tried) -> None:
    tried.mine.write(".git/info/exclude", "docs/old.md\n")
    tried.there.write("docs/old.md", ONLY_THERE)  # where number 4 removed a note
    edit_mine(tried, "docs/how.md", "Way 2 goes", "Way 2 now goes")
    assert "docs/old.md" in refuse(tried, "--apply", "--except", "1", "4")
    keep_well(tried, "--apply")  # nothing comes in its place, so it holds nothing up
    assert (tried.there.path / "docs/old.md").read_text(encoding="utf-8") == ONLY_THERE


def test_it_is_also_found_where_the_clean_up_gave_the_folder_another_name(tried: Tried) -> None:
    tried.mine.write(".git/info/exclude", "notes/new.md\nnotes/old.md\n")
    tried.there.git("mv", "docs", "notes")
    commit(tried.there, "5: Give the folder a better name")
    tried.mine.write("docs/new.md", "# New\n")
    commit(tried.mine, "My own work")
    tried.there.write("notes/old.md", ONLY_THERE)
    tried.there.write("notes/new.md", ONLY_THERE)
    assert "notes/new.md, notes/old.md" in refuse(tried, "--apply", "--except", "4")
    said = refuse(tried, "--apply")
    assert "notes/new.md" in said
    assert "notes/old.md" not in said
    for name in ("new.md", "old.md"):
        assert (tried.there.path / "notes" / name).read_text(encoding="utf-8") == ONLY_THERE


# Merged by hand, without the command


def merge_by_hand(tried: Tried) -> None:
    edit_mine(tried, "docs/how.md", "Way 2 goes", "Way 2 now goes")
    tried.there.git("merge", "-q", "--no-edit", "main")


def test_a_merge_by_hand_does_not_make_it_forget_how_the_clean_up_left_the_notes(tried: Tried) -> None:
    left = {path: read(tried.there, "rev-parse", f"HEAD:{path}") for path in ("docs/how.md", "docs/plan.md")}
    start = read(tried.mine, "rev-parse", "HEAD")
    merge_by_hand(tried)
    tried.there.write("docs/index.md", "# Index\n\nOnly how.md.\n")
    commit(tried.there, "3: Shorten the index")
    index = read(tried.there, "rev-parse", "HEAD:docs/index.md")
    assert "It is ready" not in keep_well(tried)
    assert "It is ready to go into main" in keep_well(tried, "--apply")
    record = read_record(tried)
    assert record["starting_commit"] == start
    assert record["moved"] == {"docs/plan.md": "PLAN.md"}
    assert {path: record["notes"][path] for path in left} == left
    assert record["notes"]["docs/index.md"] == index
    assert (record["notes"]["PLAN.md"], record["notes"]["docs/old.md"]) == ("", "")


def test_when_nobody_can_tell_any_more_what_the_clean_up_left_it_says_how_to_get_there(tried: Tried) -> None:
    merge_by_hand(tried)
    tried.there.write("docs/how.md", "# How\n\nWay 2 now goes like this.\n")
    commit(tried.there, "1: Shorten it more")
    tried.there.write("docs/index.md", "# Index\n\nOnly how.md.\n")
    commit(tried.there, "3: Shorten the index")
    before = read(tried.there, "rev-parse", "HEAD")
    done = keep(tried, "--apply")
    assert (done.returncode, done.stdout) == (2, "")
    assert "docs/how.md" in done.stderr
    assert read(tried.there, "rev-parse", "HEAD") == before
    reset, pick = re.findall(r"git (reset --hard \w+), and then git (cherry-pick(?: \w+)+)", done.stderr)[0]
    tried.there.git(*reset.split())
    assert tried.there.run("git", *pick.split()).returncode == 1  # the same lines, so somebody looks at them
    tried.there.write("docs/how.md", "# How\n\nShort.\n")
    tried.there.git("add", "-A")
    tried.there.git("-c", "core.editor=true", "cherry-pick", "--continue")
    how = read(tried.there, "rev-parse", "HEAD:docs/how.md")
    assert "docs/how.md" in keep(tried, "--apply").stdout
    assert read_record(tried)["notes"]["docs/how.md"] == how


def test_what_went_into_their_branch_without_the_command_is_remembered_after_all(tried: Tried) -> None:
    start = read(tried.mine, "rev-parse", "HEAD")
    tried.mine.git("merge", "-q", "--ff-only", tried.branch)
    said = keep_well(tried)
    assert "is in main." in said
    assert "remember" in said
    assert "It is ready to go into main" in keep_well(tried, "--apply")
    merge_here(tried)
    assert "remember" not in keep_well(tried)
    settings = json.loads((tried.mine.path / ".home-keeper/config.json").read_text(encoding="utf-8"))
    assert settings["try_out"]["starting_commit"] == start


# The starting point stays


def break_settings(tried: Tried) -> None:
    path = tried.mine.path / ".home-keeper/config.json"
    path.write_text(path.read_text(encoding="utf-8").rstrip().rstrip("}") + ",}\n", encoding="utf-8")


def forget_try_out(tried: Tried) -> None:
    path = tried.mine.path / ".home-keeper/config.json"
    settings = json.loads(path.read_text(encoding="utf-8"))
    del settings["try_out"]
    path.write_text(json.dumps(settings), encoding="utf-8")


@pytest.mark.parametrize("go_in", [merge_here, squash_here])
@pytest.mark.parametrize("change", [break_settings, forget_try_out])
def test_the_starting_point_stays_whatever_happened_to_their_settings_since(
    tried: Tried, go_in: Callable[[Tried], None], change: Callable[[Tried], None]
) -> None:
    keep_well(tried, "--apply")
    go_in(tried)
    change(tried)
    commit(tried.mine, "Edit the settings by hand")
    tried.mine.git("switch", "-q", "-c", "another", tried.starting_point)
    look_at_remove(tried, "--apply", "--lose-changes")
    assert tried.starting_point in list_branches(tried.mine)


def test_it_stays_when_the_work_is_only_in_a_branch_that_nobody_is_on(tried: Tried) -> None:
    tried.mine.git("switch", "-q", "-c", "another")
    squash_here(tried)  # without the command, so no settings remember it
    tried.mine.git("switch", "-q", "main")
    assert f"This stays: {tried.starting_point}" in look_at_remove(tried)
    look_at_remove(tried, "--apply", "--lose-changes")
    assert list_branches(tried.mine) == ["another", tried.starting_point, "main"]


# Work that would come along


def test_work_of_the_branch_that_it_began_on_is_named_before_each_yes(bare_repo: Repo) -> None:
    mine = bare_repo
    mine.write("AGENTS.md", "# Rules\n")
    mine.commit()
    mine.git("switch", "-q", "-c", "feature")
    mine.write("half.py", "x = 1\n")
    commit(mine, "Half a feature")
    mine.keeper("try-out", "start")
    first = mine.keeper("try-out", "keep").stdout
    assert "Half a feature" not in first  # it goes back to where that is already
    mine.git("switch", "-q", "main")
    for more in ([], ["--apply"], []):
        said = mine.keeper("try-out", "keep", *more).stdout
        named = said.split("would come along into main:\n")[1]
        assert re.match(r"  - [0-9a-f]+ Half a feature\n\S", named), "and nothing else"
        assert "a yes of its own" in named


def test_work_that_came_in_from_another_branch_is_named_too(tried: Tried) -> None:
    tried.mine.git("switch", "-q", "-c", "feature")
    tried.mine.write("half.py", "x = 1\n")
    commit(tried.mine, "Half a feature")
    keep_well(tried, "--apply")
    tried.mine.git("switch", "-q", "main")
    said = keep_well(tried)
    assert "Half a feature" in said.split("would come along into main:\n")[1]


def test_a_pull_request_is_compared_with_the_branch_on_the_git_server(tried: Tried) -> None:
    add_server(tried)
    tried.mine.git("push", "-q", "origin", "main")
    keep_well(tried, "--apply")
    assert "come along" not in keep_well(tried)
    edit_mine(tried, "docs/how.md", "Way 2 goes", "Way 2 now goes")
    said = keep_well(tried, "--apply")
    named = said.split("would come along into origin/main:\n")[1]
    assert "My own work" in named
    assert "Move the plan" not in named
    assert "only before a pull request" in named, "a merge here sends nothing"


@pytest.mark.parametrize("go_in", [merge_here, squash_here])
def test_once_it_is_in_their_branch_it_goes_without_a_second_yes(tried: Tried, go_in: Callable[[Tried], None]) -> None:
    start = read(tried.mine, "rev-parse", "HEAD")
    edit_mine(tried, "docs/how.md", "Way 2 goes", "Way 2 now goes")
    keep_well(tried, "--apply", "--except", "4")
    tried.mine.write("loose.md", "half a tho")
    go_in(tried)
    assert "is in main" in keep_well(tried)
    said = look_at_remove(tried)
    assert "nowhere else" not in said
    assert "--lose-changes" not in said
    said = look_at_remove(tried, "--apply")
    assert list_branches(tried.mine) == [tried.starting_point, "main"]
    assert read(tried.mine, "rev-parse", tried.starting_point) == start
    assert not tried.there.path.exists()
    assert "There is no try-out here" in tried.mine.keeper("try-out").stdout
    assert (tried.mine.path / "loose.md").read_text(encoding="utf-8") == "half a tho"
    assert (tried.mine.path / "docs/plan.md").read_text(encoding="utf-8") == PLAN
    assert (tried.mine.path / "docs/old.md").exists()
    back = re.findall(r"git (show .+:)", said)[0]
    assert read(tried.mine, *f"{back}PLAN.md".split()) == PLAN.strip()


def test_when_it_is_not_sure_that_all_of_it_is_in_the_second_yes_stays(tried: Tried) -> None:
    keep_well(tried, "--apply")
    squash_here(tried)
    tried.there.write("docs/how.md", "# How\n\nShort.\n")
    commit(tried.there, "One more thing")
    said = look_at_remove(tried)
    assert "One more thing" in said
    assert "--lose-changes" in said
    look_at_remove(tried, "--apply", "--lose-changes")
    assert list_branches(tried.mine) == [tried.starting_point, "main"]


def test_a_way_of_merging_that_the_person_made_up_makes_it_unsure(tried: Tried) -> None:
    keep_well(tried, "--apply")
    squash_here(tried)
    assert "--lose-changes" not in look_at_remove(tried)
    tried.mine.git("config", "merge.mine.driver", "true")
    tried.mine.git("config", "merge.default", "mine")
    assert "--lose-changes" in look_at_remove(tried)


def test_work_in_the_folder_still_needs_a_second_yes_when_the_rest_is_in(tried: Tried) -> None:
    keep_well(tried, "--apply")
    squash_here(tried)
    tried.there.write("new.md", "x")
    said = look_at_remove(tried)
    assert "  - new.md\n" in said
    assert "Move the plan to docs" not in said
    assert "--lose-changes" in said


def test_the_starting_point_also_stays_when_only_the_git_server_has_the_result(tried: Tried) -> None:
    add_server(tried)
    keep_well(tried, "--apply")
    tried.mine.git("push", "-q", "origin", tried.branch)
    assert "This stays" not in look_at_remove(tried)
    assert "is on a Git server already" in keep_well(tried)
    tried.mine.git("push", "-q", "origin", f"{tried.branch}:main")
    assert f"This stays: {tried.starting_point}" in look_at_remove(tried)
    assert "is in origin/main." in keep_well(tried)
    look_at_remove(tried, "--apply")
    assert list_branches(tried.mine) == [tried.starting_point, "main"]


def test_a_kept_starting_point_stays_on_the_git_server_too(tried: Tried) -> None:
    add_server(tried)
    sent = tried.mine.keeper("try-out", "send", "--apply", "--without-names")
    assert sent.returncode == 0, sent.stdout + sent.stderr
    assert "send --delete" in look_at_remove(tried)
    keep_well(tried, "--apply")
    merge_here(tried)
    assert "send --delete" not in look_at_remove(tried)
    assert "that branch is on the Git server origin too" in look_at_remove(tried, "--apply")
    assert tried.starting_point in read(tried.mine, "ls-remote", "origin")


def test_a_try_out_that_nobody_kept_in_the_end_leaves_no_starting_point(tried: Tried) -> None:
    keep_well(tried, "--apply")
    look_at_remove(tried, "--apply", "--lose-changes")
    assert list_branches(tried.mine) == ["main"]


def test_from_its_own_folder_its_work_does_not_count_as_kept(tried: Tried) -> None:
    keep_well(tried, "--apply")
    assert "--lose-changes" in tried.there.keeper("try-out", "remove").stdout
