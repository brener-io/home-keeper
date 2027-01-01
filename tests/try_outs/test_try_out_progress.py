"""
How many numbers of its plan a try-out has done, and that it doesn't look finished before that.
"""

from __future__ import annotations

import json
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
