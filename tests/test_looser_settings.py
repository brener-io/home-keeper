"""
A commit that makes the settings of the sweep, the handoff or the review looser says so in one line.
"""

from __future__ import annotations

from collections.abc import Mapping

import pytest
from conftest import Repo

ON = {
    "sweep": {"after_reply": True, "at_commit": True},
    "handoff": {"pick_up": True},
    "review": {"before_push": True},
}


def change(repo: Repo, before: Mapping[str, Mapping[str, object]], group: str, **changes: object) -> str:
    """
    What a commit says that changes one group of the settings.
    """
    repo.configure(mode="warn", **before)
    repo.commit()
    repo.configure(mode="warn", **{**before, group: {**before.get(group, {}), **changes}})
    done = repo.check_staged()
    assert done.returncode == 0
    return done.stdout


@pytest.mark.parametrize(
    ("setting", "value", "said"),
    [
        ("sweep.words", 1, "the sweep reads 1 word at a time, was 8000"),
        ("sweep.words", 0, "the sweep reads 0 words at a time, was 8000"),
        ("sweep.seconds", 1, "the sweep waits 1 second for the model, was 60"),
        ("sweep.model", "claude haiku", "sweep.model is claude haiku, was the usual one"),
        ("sweep.keep_cleaned_days", 0, "a copy of a cleaned-up file is kept 0 days, was 30"),
        ("sweep.keep_cleaned_days", 1, "a copy of a cleaned-up file is kept 1 day, was 30"),
        ("handoff.old_after_days", 1, "a used handoff is deleted after 1 day, was 14"),
        ("handoff.delete_after_days", 1, "a handoff that was never used is deleted after 1 day, was 30"),
        ("review.after_days", 0, "code that isn't pushed is never reviewed because of its age, was after 1 day"),
        ("review.after_days", 9, "code that isn't pushed is reviewed after 9 days, was 1"),
        ("review.after_lines", 0, "code that isn't pushed is never reviewed because of its size, was at 500 lines"),
        ("review.after_lines", 900, "code that isn't pushed is reviewed at 900 lines, was 500"),
        ("setup.kept_lists", ["docs/todo.md"], "docs/todo.md may hold open work beside the tickets"),
    ],
)
def test_a_looser_setting_is_named(repo: Repo, setting: str, value: object, said: str) -> None:
    group, name = setting.split(".")
    lines = change(repo, ON, group, **{name: value}).splitlines()
    assert [line for line in lines if "new exceptions" in line] == [
        f"home-keeper: new exceptions in the settings, tell the person: {said}"
    ]


def test_a_list_that_the_sweep_left_alone_already_is_no_new_exception(repo: Repo) -> None:
    """
    It has a limit of its own, which is one of the ways to agree on a list of open work.
    """
    said = change(repo, {**ON, "limits": {"docs/todo.md": 50}}, "setup", kept_lists=["docs/todo.md"])
    assert "new exceptions" not in said


def test_a_copy_that_may_be_renewed_by_itself_is_named_and_switching_that_off_is_not(repo: Repo) -> None:
    repo.configure(setup={"done": True})
    repo.commit()
    repo.configure(setup={"done": True, "renew_copy": True})
    said = repo.check_staged().stdout
    assert "tell the person: setup.renew_copy is on, so a newer home-keeper takes the place of the copy here" in said
    repo.commit()
    repo.configure(setup={"done": True, "renew_copy": False})
    assert "new exceptions" not in repo.check_staged().stdout


@pytest.mark.parametrize(
    ("setting", "value"),
    [
        ("sweep.words", 9000),
        ("sweep.seconds", 90),
        ("sweep.keep_cleaned_days", 60),
        ("handoff.old_after_days", 20),
        ("handoff.delete_after_days", 60),
        ("review.after_lines", 100),
    ],
)
def test_a_stricter_setting_is_not(repo: Repo, setting: str, value: object) -> None:
    group, name = setting.split(".")
    assert "new exceptions" not in change(repo, ON, group, **{name: value})


@pytest.mark.parametrize(
    ("setting", "value"),
    [
        ("sweep.words", 1),
        ("sweep.model", "claude haiku"),
        ("handoff.old_after_days", 1),
        ("review.after_days", 0),
        ("setup.kept_lists", ["docs/todo.md"]),
    ],
)
def test_a_setting_of_something_that_is_off_is_not_named(repo: Repo, setting: str, value: object) -> None:
    group, name = setting.split(".")
    assert "new exceptions" not in change(repo, {}, group, **{name: value})


def test_a_handoff_that_goes_sooner_is_named_when_only_the_handoff_is_on(repo: Repo) -> None:
    before = {"rules": {"on_save": False, "on_commit": False}, "handoff": {"pick_up": True}}
    assert "a used handoff is deleted after 1 day" in change(repo, before, "handoff", old_after_days=1)


def test_a_number_below_zero_is_an_error(repo: Repo) -> None:
    repo.configure(mode="warn", sweep={"keep_cleaned_days": -1})
    done = repo.keeper("check")
    assert done.returncode == 2
    assert "sweep.keep_cleaned_days must be 0 or more" in done.stderr


@pytest.mark.parametrize("command", ["remove", "copy"])
def test_a_file_that_nothing_would_keep_stays(repo: Repo, command: str) -> None:
    repo.configure(mode="warn", sweep={"keep_cleaned_days": 0})
    repo.commit()
    repo.write("docs/kiln.md", "# Kiln\n")
    done = repo.keeper(command, "docs/kiln.md")
    assert done.returncode == 1
    assert (repo.path / "docs/kiln.md").read_text(encoding="utf-8") == "# Kiln\n"
    assert "ask the person" in done.stderr
    assert "undo" not in done.stdout + done.stderr


def test_a_file_that_git_has_goes_also_when_no_copy_is_kept(repo: Repo) -> None:
    repo.configure(mode="warn", sweep={"keep_cleaned_days": 0})
    repo.write("docs/kiln.md", "# Kiln\n")
    repo.commit()
    done = repo.keeper("remove", "docs/kiln.md")
    assert done.returncode == 0
    assert not (repo.path / "docs/kiln.md").exists()
    assert "git checkout" in done.stdout
