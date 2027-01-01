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


def test_several_missing_notes_are_all_named_and_an_accent_can_be_written_in_another_way(bare_repo: Repo) -> None:
    write_notes(bare_repo)
    to = ["docs/shop/cafe\u0301.md", LABELS, "docs/shop/opening.md"]
    there = start(bare_repo, {**SPLIT, "to": to})
    split(there, {"docs/shop/caf\u00e9.md": BIG})
    assert f"Number 1 has no {LABELS} and docs/shop/opening.md yet." in run(bare_repo)
