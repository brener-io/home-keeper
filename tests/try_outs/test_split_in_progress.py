"""
A note that is split counts as done only once each of its new notes is there.
"""

from __future__ import annotations

import pytest
from conftest import Repo
from with_splits import BIG, LABELS, PRICES, SMALL, SPLIT, split, start, write_notes
from with_try_outs import commit, read

HALF = f"Numbers of the plan that are done: 1 of 2. Still open: 1. Number 1 has no {LABELS} yet."
LEAVE_OUT = "home_keeper.py try-out keep --apply --except 1"


@pytest.fixture
def there(bare_repo: Repo) -> Repo:
    """
    The separate folder of a try-out in which one new note of the split isn't made yet.
    """
    write_notes(bare_repo)
    there = start(bare_repo, SPLIT, {"note": "README.md", "do": "fix"})
    split(there, {PRICES: BIG})
    there.write("README.md", "# The bakery\n")
    commit(there, "2: Name it")
    return there


def run(repo: Repo, *args: str) -> str:
    done = repo.keeper("try-out", *args, env={"COLUMNS": "80"})
    assert (done.returncode, done.stderr) == (0, "")
    return " ".join(done.stdout.replace("║", " ").split())


def refuse(repo: Repo, *args: str) -> str:
    done = repo.keeper("try-out", "keep", *args)
    assert (done.returncode, done.stdout) == (2, "")
    return done.stderr


def test_every_screen_says_that_it_is_open_and_which_new_note_is_missing(bare_repo: Repo, there: Repo) -> None:
    said = run(bare_repo)
    assert said.startswith(f"How far it is: not all of it is done. {HALF} home-setup goes on with number 1. ")
    drawn = run(bare_repo, "result")
    assert "THE RESULT SO FAR" in drawn
    assert HALF in drawn
    assert "[1] Go on [2] Keep only what is done [3] Keep nothing ╚" in drawn
    said = run(bare_repo, "keep")
    assert HALF in said
    assert said.endswith(f"after the person's yes: {LEAVE_OUT}")
    there.write(LABELS, SMALL)
    commit(there, "1: The labels too")
    assert run(bare_repo).startswith("How far it is: made, and you can choose. ")
    assert "Still open" not in run(bare_repo, "keep")


def test_it_is_not_kept_without_a_word_and_can_be_left_out(bare_repo: Repo, there: Repo) -> None:
    said = refuse(bare_repo, "--apply")
    assert f"Still open: 1. Number 1 has no {LABELS} yet. home-setup goes on with that." in said
    assert f"{LEAVE_OUT}. Nothing was changed." in said
    said = run(bare_repo, "keep", "--apply", "--except", "1")
    assert "Taken out: 1. " in said
    assert "It is ready to go into main" in said
    assert (there.path / "docs/shop.md").read_text(encoding="utf-8") == f"{BIG}\n{SMALL}"
    assert not (there.path / PRICES).exists()


def test_what_is_in_a_branch_already_is_not_taken_out_and_can_be_finished(bare_repo: Repo, there: Repo) -> None:
    branch = read(there, "branch", "--show-current")
    bare_repo.git("merge", "-q", "--no-ff", "--no-edit", branch)
    assert f"{HALF} - 1: docs/shop.md" in run(bare_repo)
    assert "1 can't be taken out any more, because " in refuse(bare_repo, "--apply", "--except", "1")
    there.write(LABELS, SMALL)
    commit(there, "1: The labels too")
    assert "Still open" not in run(bare_repo, "keep", "--apply")


def test_with_the_newest_work_in_it_already_nothing_is_offered_that_is_refused(bare_repo: Repo, there: Repo) -> None:
    bare_repo.write("more.md", "# More\n")
    bare_repo.commit()
    there.git("merge", "-q", "--no-edit", "main")
    assert "can't be taken out any more, because your newest work is in" in refuse(
        bare_repo, "--apply", "--except", "1"
    )
    assert "--except" not in run(bare_repo, "keep")
    assert "--except" not in refuse(bare_repo, "--apply")
    assert "[1] Go on [2] Keep nothing ╚" in run(bare_repo, "result")


def test_with_half_a_split_and_nothing_else_there_is_nothing_done_to_keep(bare_repo: Repo) -> None:
    write_notes(bare_repo)
    split(start(bare_repo, SPLIT), {PRICES: BIG})
    assert "[1] Go on [2] Keep nothing ╚" in run(bare_repo, "result")


HOW, OTHER = "docs/how.md", "docs/labels.md"
MOVE: dict[str, object] = {"note": HOW, "do": "move", "to": "docs/ovens.md"}


def test_a_new_note_with_the_path_of_the_old_one_is_there_only_once_it_was_written(bare_repo: Repo) -> None:
    write_notes(bare_repo)
    there = start(bare_repo, {**SPLIT, "to": ["docs/shop.md", OTHER]})
    there.write(OTHER, SMALL)
    commit(there, "1: The labels")
    waits = "0 of 1. Still open: 1. Number 1 isn't done while docs/shop.md is as it was."
    assert waits in run(bare_repo)
    assert waits in run(bare_repo, "result")
    assert waits in run(bare_repo, "keep")
    assert "Number 1 isn't done while docs/shop.md is as it was." in refuse(bare_repo, "--apply")
    there.write("docs/shop.md", BIG)
    commit(there, "1: The prices")
    assert run(bare_repo).startswith("How far it is: made, and you can choose. ")


def test_another_old_note_that_waits_to_be_moved_is_not_taken_for_a_new_one(bare_repo: Repo) -> None:
    """
    Or the text about the prices would be nowhere once the move is left out.
    """
    write_notes(bare_repo)
    there = start(bare_repo, {**SPLIT, "to": [HOW, OTHER]}, MOVE)
    split(there, {OTHER: SMALL})
    assert f"Still open: 1 and 2. Number 1 isn't done while {HOW} is as it was." in run(bare_repo)
    said = refuse(bare_repo, "--apply", "--except", "2")
    assert f"Still open: 1. Number 1 isn't done while {HOW} is as it was." in said
    assert "--except 1 2. Nothing was changed." in said
    run(bare_repo, "keep", "--apply", "--except", "1", "2")
    assert (there.path / "docs/shop.md").read_text(encoding="utf-8") == f"{BIG}\n{SMALL}"


@pytest.mark.parametrize("step", [MOVE, {"note": HOW, "do": "remove", "why": "finished"}])
def test_a_split_that_wrote_over_another_old_note_is_open_until_the_step_of_that_one_is_done(
    bare_repo: Repo, step: dict[str, object]
) -> None:
    """
    Or its text would be nowhere once that step is left out.
    """
    write_notes(bare_repo)
    before = (bare_repo.path / HOW).read_text(encoding="utf-8")
    there = start(bare_repo, {**SPLIT, "to": [HOW, OTHER]}, step)
    split(there, {HOW: BIG, OTHER: SMALL})
    over = f"Number 1 took the place of {HOW} before number 2 was done."
    assert f"Still open: 1 and 2. {over}" in run(bare_repo)
    said = refuse(bare_repo, "--apply", "--except", "2")
    assert f"2 can't be left out without 1, because number 1 took the place of {HOW}." in said
    assert "--except 1 2. Nothing was changed." in said
    run(bare_repo, "keep", "--apply", "--except", "1", "2")
    assert (there.path / HOW).read_text(encoding="utf-8") == before
    assert (there.path / "docs/shop.md").read_text(encoding="utf-8") == f"{BIG}\n{SMALL}"


def test_a_split_that_wrote_over_another_old_note_is_done_once_that_one_has_its_new_place(bare_repo: Repo) -> None:
    write_notes(bare_repo)
    before = (bare_repo.path / HOW).read_text(encoding="utf-8")
    there = start(bare_repo, {**SPLIT, "to": [HOW, OTHER]}, MOVE)
    split(there, {HOW: BIG, OTHER: SMALL})
    there.write(f"{MOVE['to']}", before)
    commit(there, "2: Name it after what is in it")
    assert run(bare_repo).startswith("How far it is: made, and you can choose. ")


def test_an_old_note_that_is_still_there_beside_its_new_ones_is_not_split_yet(bare_repo: Repo) -> None:
    write_notes(bare_repo)
    there = start(bare_repo, SPLIT)
    there.write(PRICES, BIG)
    there.write(LABELS, SMALL)
    commit(there, "1: The new notes")
    assert "Still open: 1. Number 1 isn't done while docs/shop.md is as it was." in run(bare_repo)
    there.git("rm", "-q", "docs/shop.md")
    commit(there, "1: And the old one goes")
    assert "Still open" not in run(bare_repo)


def test_an_old_note_that_was_changed_and_is_still_there_is_not_split_yet(bare_repo: Repo) -> None:
    write_notes(bare_repo)
    there = start(bare_repo, SPLIT)
    there.write(PRICES, BIG)
    there.write(LABELS, SMALL)
    there.write("docs/shop.md", f"{BIG}\n{SMALL}\nSee the folder shop.\n")
    commit(there, "1: The new notes")
    assert "Still open: 1. Number 1 isn't done while docs/shop.md is still there." in run(bare_repo)
    assert "Number 1 isn't done while docs/shop.md is still there." in refuse(bare_repo, "--apply")
    there.git("rm", "-q", "docs/shop.md")
    commit(there, "1: And the old one goes")
    assert "Still open" not in run(bare_repo)


def test_an_old_note_that_came_back_with_the_newest_work_keeps_nobody_waiting(bare_repo: Repo) -> None:
    """
    The split took it out, and the person chose to have their own changed one beside the new notes.
    """
    write_notes(bare_repo)
    there = start(bare_repo, SPLIT)
    split(there, {PRICES: BIG, LABELS: SMALL})
    mine = f"{BIG}\n{SMALL}\nMine.\n"
    bare_repo.write("docs/shop.md", mine)
    bare_repo.commit()
    assert there.run("git", "merge", "-q", "--no-edit", "main").returncode == 1
    there.write("docs/shop.md", mine)
    commit(there, "Bring in the newest work")
    assert "Still open" not in run(bare_repo)


INTO: dict[str, object] = {"note": HOW, "do": "split", "to": ["docs/ovens/heat.md", "docs/ovens/clean.md"]}


def test_a_split_that_wrote_over_a_note_that_is_half_split_is_open_too(bare_repo: Repo) -> None:
    """
    Or it is open only after the other one was left out, and its text is nowhere by then.
    """
    write_notes(bare_repo)
    before = (bare_repo.path / HOW).read_text(encoding="utf-8")
    there = start(bare_repo, {**SPLIT, "to": [HOW, OTHER]}, INTO)
    split(there, {HOW: BIG, OTHER: SMALL})
    there.write("docs/ovens/heat.md", before)
    commit(there, "2: The first half")
    over = f"Number 1 took the place of {HOW} before number 2 was done."
    said = run(bare_repo)
    assert f"0 of 2. Still open: 1 and 2. {over} Number 2 has no docs/ovens/clean.md yet." in said
    assert f"{HOW} is still there" not in said
    assert "--except 1 2. Nothing was changed." in refuse(bare_repo, "--apply", "--except", "2")
    there.write("docs/ovens/clean.md", "# Clean\n")
    commit(there, "2: The other half")
    assert run(bare_repo).startswith("How far it is: made, and you can choose. ")


def test_a_split_waits_for_one_that_waits_for_another(bare_repo: Repo) -> None:
    write_notes(bare_repo)
    bare_repo.write("docs/third.md", "# Third\n")
    bare_repo.commit()
    onward = {**INTO, "to": ["docs/third.md", "docs/clean.md"]}
    there = start(
        bare_repo, {**SPLIT, "to": [HOW, OTHER]}, onward, {"note": "docs/third.md", "do": "move", "to": "docs/last.md"}
    )
    split(there, {HOW: BIG, OTHER: SMALL})
    there.write("docs/third.md", "# Heat\n")
    there.write("docs/clean.md", "# Clean\n")
    commit(there, "2: Split the note about the ovens")
    said = run(bare_repo)
    assert "0 of 3. Still open: 1, 2 and 3." in said
    assert f"Number 1 took the place of {HOW} before number 2 was done." in said
    assert "Number 2 took the place of docs/third.md before number 3 was done." in said


def test_several_missing_notes_are_all_named_and_an_accent_can_be_written_in_another_way(bare_repo: Repo) -> None:
    write_notes(bare_repo)
    to = ["docs/shop/cafe\u0301.md", LABELS, "docs/shop/opening.md"]
    there = start(bare_repo, {**SPLIT, "to": to})
    split(there, {"docs/shop/caf\u00e9.md": BIG})
    assert f"Number 1 has no {LABELS} and docs/shop/opening.md yet." in run(bare_repo)


@pytest.mark.parametrize("does_the_move_first", [False, True])
def test_a_note_whose_place_a_split_took_is_not_left_out_without_that_split(
    bare_repo: Repo, *, does_the_move_first: bool
) -> None:
    """
    Its text is only in its new place, so that can't go while the old place is taken.
    """
    write_notes(bare_repo)
    ovens = (bare_repo.path / HOW).read_text(encoding="utf-8")
    there = start(bare_repo, {**SPLIT, "to": [HOW, OTHER]}, {"note": HOW, "do": "move", "to": "docs/ovens.md"})
    if does_the_move_first:
        there.git("mv", HOW, "docs/ovens.md")
        commit(there, "2: Name it after what is in it")
    split(there, {HOW: BIG, OTHER: SMALL})
    if not does_the_move_first:
        there.write("docs/ovens.md", ovens)
        commit(there, "2: Name it after what is in it")
    assert run(bare_repo).startswith("How far it is: made, and you can choose. ")
    before = read(there, "rev-parse", "HEAD")
    said = refuse(bare_repo, "--apply", "--except", "2")
    assert f"number 1 took the place of {HOW}" in said
    assert "try-out keep --apply --except 1 2. Nothing was changed." in said
    assert read(there, "rev-parse", "HEAD") == before
    run(bare_repo, "keep", "--apply", "--except", "1", "2")
    assert (there.path / HOW).read_text(encoding="utf-8") == ovens
