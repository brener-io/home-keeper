"""
How many numbers of its plan a try-out has done, and that it doesn't look finished before that.
"""

from __future__ import annotations

import json
import re
import shlex
import shutil
from pathlib import Path

import pytest
from with_try_outs import STEPS, Tried, commit, edit_mine, keep, keep_well, merge_here, read

TWO_OF_FOUR = "Numbers of the plan that are done: 2 of 4. Still open: 3 and 4."
NO_PLAN = "There is no plan to compare it with, so nobody can tell if all of it is done."
LEAVE_OUT = "home_keeper.py try-out keep --apply --except"


def go_back_to_the_second_number(tried: Tried) -> None:
    """
    As when the session stopped there: 3 and 4 have no commit yet.
    """
    tried.there.git("reset", "-q", "--hard", "HEAD~3")


def find_plan(tried: Tried) -> Path:
    return tried.there.path / ".home-keeper/work/try-out/plan.json"


def look(tried: Tried) -> str:
    done = tried.mine.keeper("try-out")
    assert (done.returncode, done.stderr) == (0, "")
    return done.stdout


def read_first(tried: Tried) -> str:
    return look(tried).splitlines()[0]


def read_result(tried: Tried) -> str:
    """
    The screen as one line, for a sentence that goes on.
    """
    done = tried.mine.keeper("try-out", "result", env={"COLUMNS": "80"})
    assert (done.returncode, done.stderr) == (0, "")
    return " ".join(done.stdout.replace("║", " ").split())


def refuse(tried: Tried, *more: str) -> str:
    """
    What it says when it does nothing.
    """
    before = read(tried.there, "rev-parse", "HEAD")
    done = keep(tried, *more)
    assert (done.returncode, done.stdout) == (2, "")
    assert read(tried.there, "rev-parse", "HEAD") == before
    return done.stderr


def test_with_numbers_still_open_it_says_how_many_are_done_and_what_goes_on(tried: Tried) -> None:
    assert read_first(tried) == (
        "How far it is: made, and you can choose. To see it and choose: home_keeper.py try-out result"
    )
    go_back_to_the_second_number(tried)
    assert read_first(tried) == (
        f"How far it is: not all of it is done. {TWO_OF_FOUR} home-setup goes on with number 3. "
        "To see what there is so far: home_keeper.py try-out result"
    )


def test_before_the_first_number_none_is_done(tried: Tried) -> None:
    tried.there.git("reset", "-q", "--hard", "HEAD~5")
    assert "0 of 4. Still open: 1, 2, 3 and 4. home-setup goes on with number 1." in read_first(tried)


@pytest.mark.parametrize(
    ("text", "reason"),
    [
        (None, NO_PLAN),
        ("{", "The plan is not valid JSON: "),
        ("[]", "The plan has no list of steps that can be read, so nobody can tell if all of it is done."),
        ('{"notes": ["PLAN.md"]}', "The plan has no list of steps that can be read"),
        ('{"notes": [{"do": ["fix"]}]}', "The plan has a step that this version doesn't know: ['fix']"),
        ('{"notes": [{"note": "PLAN.md", "do": "burn"}]}', "The plan has a step that this version doesn't know: burn"),
    ],
)
def test_without_a_plan_that_can_be_read_it_is_told_as_that(tried: Tried, text: str | None, reason: str) -> None:
    find_plan(tried).unlink()
    if text is not None:
        find_plan(tried).write_text(text, encoding="utf-8")
    first = read_first(tried)
    assert first.startswith(f"How far it is: made, but maybe not all of it. {reason}")
    assert first.endswith(" To see it and choose: home_keeper.py try-out result")
    assert reason.partition(":")[0] in read_result(tried)
    assert reason in keep_well(tried)
    keep_well(tried, "--apply")  # the work can be fine, so this is for the person to judge
    assert reason in read_first(tried)


# The screen with the result


def test_the_screen_does_not_look_finished_while_numbers_are_open(tried: Tried) -> None:
    drawn = read_result(tried)
    assert "THE RESULT ╠" in drawn
    assert "Still open" not in drawn
    go_back_to_the_second_number(tried)
    drawn = read_result(tried)
    assert "2 of 2 · THE RESULT SO FAR ╠" in drawn
    assert drawn.index(TWO_OF_FOUR) < drawn.index("BEFORE")
    assert "[1] Go on [2] Keep only what is done [3] Keep nothing ╚" in drawn


def test_with_half_a_number_that_is_not_committed_it_can_only_go_on_or_go(tried: Tried) -> None:
    go_back_to_the_second_number(tried)
    tried.there.write("docs/index.md", "# Index\n")
    drawn = read_result(tried)
    assert "It can't be kept like this: there is work in" in drawn
    assert "[1] Go on [2] Keep nothing ╚" in drawn


# Keeping only what is done


def test_open_numbers_are_never_kept_without_a_word(tried: Tried) -> None:
    go_back_to_the_second_number(tried)
    said = keep_well(tried)
    assert f"{TWO_OF_FOUR}\n" in said
    assert "  2: Move the plan to docs\n" in said
    assert f"{LEAVE_OUT} 3 4\n" in said
    assert "keep --apply.\n" not in said
    said = refuse(tried, "--apply")
    assert "not all of it is done. Still open: 3 and 4. home-setup goes on with that. " in said
    assert f"{LEAVE_OUT} 3 4. Nothing was changed." in said
    assert f"{LEAVE_OUT} 2 3 4. Nothing was changed." in refuse(tried, "--apply", "--except", "2", "3")
    assert "--except only counts together with --apply" in refuse(tried, "--except", "3", "4")
    assert "the clean-up has no number 5" in refuse(tried, "--apply", "--except", "3", "4", "5")


def test_what_was_left_out_on_purpose_is_no_longer_open(tried: Tried) -> None:
    go_back_to_the_second_number(tried)
    said = keep_well(tried, "--apply", "--except", "3", "4")
    assert "Taken out: 3 and 4.\n" in said
    assert "It is ready to go into main" in said
    assert read_first(tried) == "How far it is: ready. To go on: home_keeper.py try-out keep"
    assert "SO FAR" not in read_result(tried)
    assert keep_well(tried, "--apply", "--except", "3", "4") == said  # so the same command can run twice
    merge_here(tried)
    assert read_first(tried).startswith("How far it is: in your project. ")


def test_one_that_is_done_and_one_that_is_open_can_be_left_out_together(tried: Tried) -> None:
    go_back_to_the_second_number(tried)
    assert "Taken out: 1, 3 and 4.\n" in keep_well(tried, "--apply", "--except", "1", "3", "4")
    assert "Way 19 goes" in (tried.there.path / "docs/how.md").read_text(encoding="utf-8")


def test_a_number_that_was_left_out_can_be_done_after_all(tried: Tried) -> None:
    go_back_to_the_second_number(tried)
    keep_well(tried, "--apply", "--except", "3", "4")
    tried.there.git("commit", "-q", "--allow-empty", "-m", 'Revert "Take out 3 and 4"')
    assert TWO_OF_FOUR in read_first(tried)
    tried.there.git("rm", "-q", "docs/old.md")
    commit(tried.there, "4: Remove what is finished")
    assert "3 of 4. Still open: 3. home-setup goes on with number 3." in read_first(tried)
    assert keep(tried, "--apply", "--except", "3").returncode == 0
    assert read_first(tried).startswith("How far it is: ready. ")


def test_an_open_number_that_was_left_out_counts_again_once_it_is_done(tried: Tried) -> None:
    """
    Nothing was taken out of a note, so there is nothing that git revert can put back.
    """
    go_back_to_the_second_number(tried)
    keep_well(tried, "--apply", "--except", "3", "4")
    left_out = read(tried.there, "log", "-1", "--format=%H", "--grep=^Take out 3 and 4")
    assert "nothing to commit" in tried.there.run("git", "revert", "--no-edit", left_out).stdout
    tried.there.git("rm", "-q", "docs/old.md")
    commit(tried.there, "4: Remove what is finished")
    said = keep_well(tried, "--apply")
    assert "Taken out: 3.\n" in said
    assert "It is ready to go into main" in said


def test_a_link_to_what_an_open_number_would_have_made_is_named_when_that_is_left_out(tried: Tried) -> None:
    tried.there.git("reset", "-q", "--hard", "HEAD~4")
    tried.there.write("docs/index.md", "# Index\n\nSee how.md, old.md and plan.md.\n")
    commit(tried.there, "3: Name the plan in the index")
    assert "  - docs/index.md names docs/plan.md\n" in keep(tried, "--apply", "--except", "2", "4").stdout
    tried.there.write("docs/index.md", "# Index\n\nSee how.md and old.md.\n")
    commit(tried.there, "3: Name only what is there")
    said = keep_well(tried, "--apply")
    assert "names docs/plan.md" not in said
    assert "It is ready to go into main" in said


def test_a_link_that_led_nowhere_before_the_try_out_stops_nothing(tried: Tried) -> None:
    """
    The index names how.md, which can also be one in the root. The open number would have made that one.
    """
    go_back_to_the_second_number(tried)
    plan = find_plan(tried)
    steps = json.loads(plan.read_text(encoding="utf-8"))
    steps["notes"][2] = {"note": "how.md", "do": "add", "why": "parts"}
    plan.write_text(json.dumps(steps), encoding="utf-8")
    said = keep_well(tried, "--apply", "--except", "3", "4")
    assert "names how.md" not in said
    assert "It is ready to go into main" in said


# Started with an older version, which didn't look at the plan


def make_ready_as_before(tried: Tried) -> None:
    """
    An older version did that with numbers open. This one does it where it finds no plan.
    """
    plan = find_plan(tried).read_bytes()
    find_plan(tried).unlink()
    keep_well(tried, "--apply")
    find_plan(tried).write_bytes(plan)


@pytest.mark.parametrize("has_newer_work", [False, True])
def test_one_that_an_older_version_made_ready_too_early_is_not_ready(tried: Tried, has_newer_work: bool) -> None:
    go_back_to_the_second_number(tried)
    if has_newer_work:
        edit_mine(tried, "docs/how.md", "Way 2 goes", "Way 2 now goes")
    make_ready_as_before(tried)
    assert read_first(tried).startswith(f"How far it is: not all of it is done. {TWO_OF_FOUR} ")
    assert "THE RESULT SO FAR" in read_result(tried)
    assert "Still open: 3 and 4." in refuse(tried, "--apply")
    assert "It is ready to go into main" in keep_well(tried, "--apply", "--except", "3", "4")


def test_a_plan_that_this_version_would_refuse_still_counts(tried: Tried) -> None:
    """
    The rules for a plan can be stricter by now, and the notes are no longer what they were.
    """
    steps = [{**STEPS[0], "words": 5000}, STEPS[1], STEPS[1], {"note": "gone.md", "do": "remove"}, *STEPS[2:]]
    find_plan(tried).write_text(json.dumps({"notes": steps}), encoding="utf-8")
    assert "4 of 6. Still open: 5 and 6. home-setup goes on with number 5." in read_first(tried)


# In a branch already, before all of it was done


def test_what_is_in_a_branch_too_early_can_be_finished_and_still_says_what_is_open(tried: Tried) -> None:
    go_back_to_the_second_number(tried)
    tried.mine.git("merge", "-q", "--no-ff", "--no-edit", tried.branch)
    tried.there.write("docs/index.md", "# Index\n\nSee how.md, old.md and plan.md.\n")
    commit(tried.there, "3: Name the plan in the index")
    open_now = "Numbers of the plan that are done: 3 of 4. Still open: 4."
    first = read_first(tried)
    assert first.startswith("How far it is: not all of it is done. Work of the try-out is in main already")
    assert open_now in first
    assert "SO FAR ╠" in read_result(tried)
    assert open_now in keep_well(tried, "--apply")
    first = read_first(tried)
    assert first.startswith("How far it is: ready. ")
    assert open_now in first
    merge_here(tried)
    assert read_first(tried).startswith("How far it is: in your project. ")


def merge_by_hand(tried: Tried) -> None:
    """
    As Git does it by itself: the branch of the person goes forward to the try-out.
    """
    tried.mine.git("merge", "-q", "--no-edit", tried.branch)


def test_once_it_is_joined_every_screen_still_says_what_is_open(tried: Tried) -> None:
    go_back_to_the_second_number(tried)
    merge_by_hand(tried)
    assert TWO_OF_FOUR in look(tried)
    assert TWO_OF_FOUR in keep_well(tried)
    drawn = read_result(tried)
    assert "THE RESULT SO FAR ╠" in drawn
    assert TWO_OF_FOUR in drawn
    assert "[1] Finish it [2] Remove the separate folder ╚" in drawn


def test_once_it_is_joined_a_lost_plan_is_still_named(tried: Tried) -> None:
    go_back_to_the_second_number(tried)
    merge_by_hand(tried)
    shutil.rmtree(tried.there.path)
    asked = re.findall(r"Bring it back first: git (.+?)\. After that", look(tried))[0]
    tried.mine.git(*shlex.split(asked))
    assert look(tried).count(NO_PLAN) == 1
    assert keep_well(tried).count(NO_PLAN) == 1
    assert NO_PLAN in read_result(tried)


def test_an_open_number_is_never_called_unknown_once_it_is_joined(tried: Tried) -> None:
    go_back_to_the_second_number(tried)
    merge_by_hand(tried)
    assert f"{LEAVE_OUT} 3 4. Nothing was changed." in refuse(tried, "--except", "3", "4")
    said = keep_well(tried, "--apply", "--except", "3", "4")
    assert "Taken out: 3 and 4.\n" in said
    assert "It is ready to go into main" in said
    merge_here(tried)
    assert "Still open" not in look(tried)


def test_once_all_of_it_is_finished_there_is_nothing_left_to_leave_out(tried: Tried) -> None:
    go_back_to_the_second_number(tried)
    merge_by_hand(tried)
    keep_well(tried, "--apply")
    merge_here(tried)
    for applies in ([], ["--apply"]):
        said = refuse(tried, *applies, "--except", "3", "4")
        assert "3 and 4 can't be taken out, because that was never done, and the rest is in main already." in said


# A second branch with the same work


@pytest.mark.parametrize("has_work_of_its_own", [False, True])
def test_a_copy_of_its_branch_does_not_let_open_numbers_through(tried: Tried, has_work_of_its_own: bool) -> None:
    go_back_to_the_second_number(tried)
    tried.mine.git("branch", "backup", tried.branch)
    if has_work_of_its_own:  # also when the try-out went on in another way since
        tried.there.git("commit", "-q", "--amend", "-m", "2: Move the plan")
    assert "home-setup goes on with number 3." in read_first(tried)
    said = keep_well(tried)
    assert said.count(TWO_OF_FOUR) == 1
    assert f"{LEAVE_OUT} 3 4\n" in said
    assert "keep --apply.\n" not in said
    assert "[1] Go on [2] Keep only what is done [3] Remove the separate folder ╚" in read_result(tried)
    assert f"{LEAVE_OUT} 3 4. Nothing was changed." in refuse(tried, "--apply")
    assert "It is ready to go into main" in keep_well(tried, "--apply", "--except", "3", "4")


@pytest.mark.parametrize("how", ["--ff-only", "--no-ff"])
def test_beside_a_copy_a_branch_that_it_was_joined_into_still_counts(tried: Tried, how: str) -> None:
    """
    Also when more was done in the try-out since.
    """
    go_back_to_the_second_number(tried)
    tried.mine.git("branch", "backup", tried.branch)
    tried.mine.git("merge", "-q", "--no-edit", how, tried.branch)
    tried.there.write("docs/index.md", "# Index\n\nSee how.md, old.md and plan.md.\n")
    commit(tried.there, "3: Name the plan in the index")
    assert "Work of the try-out is in main already" in read_first(tried)
    assert "It is ready to go into main" in keep_well(tried, "--apply")


# One commit for more than one number


def do_two_at_once(tried: Tried, message: str) -> None:
    go_back_to_the_second_number(tried)
    tried.there.git("rm", "-q", "docs/old.md")
    tried.there.write("docs/index.md", "# Index\n\nSee how.md and plan.md.\n")
    commit(tried.there, message)


@pytest.mark.parametrize("named", ["3 and 4", "3, 4", "3 & 4", "3+4"])
def test_a_commit_for_two_numbers_counts_for_both_and_goes_with_both(tried: Tried, named: str) -> None:
    do_two_at_once(tried, f"{named}: Tidy the index")
    assert read_first(tried).startswith("How far it is: made, and you can choose. ")
    assert "  3: Tidy the index\n     4 builds on it: one commit did both\n" in keep_well(tried)
    said = refuse(tried, "--apply", "--except", "3")
    assert "3 can't be taken out like this, because this commit isn't for that alone: " in said
    assert f'"{named}: Tidy the index". Nothing was changed. Take out 4 too, or take 3 out by hand in ' in said
    assert "Taken out: 3 and 4.\n" in keep_well(tried, "--apply", "--except", "3", "4")
    assert (tried.there.path / "docs/old.md").exists()


@pytest.mark.parametrize("message", ["3-4: Tidy the index", "Numbers 3 and 4: Tidy the index", "3 and 4 are done"])
def test_work_that_a_commit_names_in_another_way_is_never_said_to_be_out(tried: Tried, message: str) -> None:
    do_two_at_once(tried, message)
    said = refuse(tried, "--apply", "--except", "3", "4")
    assert "3 and 4 can't be taken out like this, because this commit isn't for that alone: " in said
    assert f'"{message}". Nothing was changed. Take 3 and 4 out by hand in ' in said
    tried.there.git("revert", "--no-commit", "HEAD")
    commit(tried.there, "Take out 3 and 4")
    assert "Taken out: 3 and 4.\n" in keep_well(tried, "--apply")
