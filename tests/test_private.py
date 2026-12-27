"""
What a model finds that may be private: the commit waits for it, and only the person can say that it is fine.
"""

from __future__ import annotations

import json
import os
from typing import Any

import pytest
from conftest import MARKS, Repo
from stand_in import StandIn
from test_yes import say

ADDRESS = "Jo Example lives at Canal 1."
# What each tool puts in the environment of a command that its agent runs.
RUN_BY = {
    "claude": {"CLAUDECODE": "1", "CLAUDE_CODE_SESSION_ID": "s1"},
    "codex": {"CODEX_THREAD_ID": "s1"},
}


def find(words: str = "Jo Example", kind: str = "private", file: str = "docs/club.md") -> tuple[str, dict[str, str]]:
    return words, {"file": file, "kind": kind, "words": words, "why": "Because."}


@pytest.fixture
def shop(repo: Repo, models: StandIn) -> Repo:
    """
    A project with the sweep at a commit, in which Claude Code is at work.
    """
    for mark in MARKS:
        repo.env.pop(mark, None)
    repo.env["PATH"] = f"{models.folder}{os.pathsep}{repo.env['PATH']}"
    switch_on(repo)
    repo.write("README.md", "# Kiln Club\n\nMembers book a wheel in the [club](docs/club.md).\n")
    repo.write("kiln.py", "FIRST = 1\n")
    repo.commit()
    assert repo.keeper("install", ".").returncode == 0
    repo.commit()
    repo.env.update(RUN_BY["claude"])
    models.behave(find())
    return repo


def switch_on(repo: Repo, **more: object) -> None:
    repo.configure(mode="warn", sweep={"at_commit": True, **more})


def read_runs(repo: Repo, step: str) -> list[dict[str, Any]]:
    kept = (repo.path / ".home-keeper/work/runs.jsonl").read_text(encoding="utf-8")
    return [run for run in map(json.loads, kept.splitlines()) if run["step"] == step]


def is_held(repo: Repo) -> bool:
    return repo.try_commit().returncode != 0


# The commit


def test_a_commit_with_something_private_waits_for_the_person(shop: Repo) -> None:
    shop.write("docs/club.md", f"# The club\n\n{ADDRESS}\n")
    held = shop.try_commit()
    said = held.stdout + held.stderr
    assert held.returncode == 1
    assert "finding 1: docs/club.md, line 3, may hold something private" in said
    assert 'type "fine finding 1 in repo" as their whole message' in said
    assert "home_keeper.py fine finding 1" in said
    assert "Jo Example" not in said
    assert "Fine in repo from now on: finding 1" in say(shop, "fine finding 1 in repo")["agent"]
    assert not is_held(shop)


@pytest.mark.parametrize("kind", ["copy", "not-needed", "wrong-place", "task-list"])
def test_any_other_finding_holds_nothing(shop: Repo, models: StandIn, kind: str) -> None:
    models.behave(find(kind=kind))
    shop.write("docs/club.md", f"{ADDRESS}\n")
    assert not is_held(shop)


def test_the_same_text_waits_under_another_name_and_with_the_same_number(shop: Repo) -> None:
    shop.write("docs/club.md", f"# The club\n\n{ADDRESS}\n")
    assert is_held(shop)
    shop.git("mv", "docs/club.md", "docs/people.md")
    held = shop.try_commit()
    assert held.returncode == 1
    assert "finding 1: docs/people.md, line 3," in held.stdout + held.stderr


def test_nothing_waits_once_the_text_is_out_of_the_commit(shop: Repo, models: StandIn) -> None:
    shop.write("docs/club.md", f"# The club\n\n{ADDRESS}\n")
    assert is_held(shop)
    shop.git("reset", "-q")
    shop.write("docs/hours.md", "Open on Tuesdays.\n")
    shop.git("add", "docs/hours.md")
    assert shop.run("git", "commit", "-q", "-m", "x").returncode == 0  # the other file isn't in it
    shop.write("docs/club.md", "# The club\n\nSomebody lives at a canal.\n")
    assert not is_held(shop)


def test_when_it_is_taken_out_the_rest_is_read_again(shop: Repo, models: StandIn) -> None:
    models.behave(find(), find("Kim Example"))
    shop.write("docs/club.md", f"# The club\n\n{ADDRESS}\nKim Example lives there too.\n")
    assert is_held(shop)
    shop.write("docs/club.md", "# The club\n\nKim Example lives there too.\n")
    held = shop.try_commit()
    assert held.returncode == 1
    assert "docs/club.md, line 3," in held.stdout + held.stderr


def test_without_an_answer_it_goes_on_waiting(shop: Repo, models: StandIn) -> None:
    shop.write("docs/club.md", f"{ADDRESS}\n")
    assert is_held(shop)
    assert is_held(shop)
    models.behave(does="fail")  # and no model is needed for that
    assert is_held(shop)
    assert len(models.calls()) == 1


def test_an_answer_counts_in_every_worktree(shop: Repo) -> None:
    shop.write("docs/club.md", f"{ADDRESS}\n")
    assert is_held(shop)
    beside = shop.path.parent / "beside"
    shop.git("worktree", "add", "-q", str(beside))
    main, shop.path = shop.path, beside
    shop.write("docs/club.md", f"{ADDRESS}\n")
    assert is_held(shop)
    assert "Fine in repo" in say(shop, "fine finding 1")["agent"]
    shop.path = main
    assert not is_held(shop)


# What waits for nothing


def test_text_that_was_read_is_not_read_again(shop: Repo, models: StandIn) -> None:
    models.behave()
    shop.write("docs/hours.md", "Open on Tuesdays.\nAnd on Fridays.\n")
    assert not is_held(shop)
    assert not is_held_after(shop, "docs/open.md", "Open on Tuesdays.\n")
    assert len(models.calls()) == 1


def is_held_after(repo: Repo, path: str, text: str) -> bool:
    repo.write(path, text)
    return is_held(repo)


def test_an_edit_of_existing_code_and_text_that_only_moves_are_not_read(shop: Repo, models: StandIn) -> None:
    shop.write("docs/club.md", f"{ADDRESS}\nOpen on Tuesdays.\n")
    shop.commit()
    assert not is_held_after(shop, "kiln.py", f"FIRST = 1\n# {ADDRESS}\n")
    shop.git("mv", "docs/club.md", "docs/people.md")
    assert not is_held(shop)
    shop.write("docs/people.md", "Open on Tuesdays.\n")
    assert not is_held_after(shop, "docs/moved.md", f"{ADDRESS}\n")
    assert models.calls() == []


def test_what_a_merge_brings_in_is_not_read(shop: Repo, models: StandIn) -> None:
    shop.git("checkout", "-q", "-b", "other")
    shop.write("docs/club.md", f"{ADDRESS}\n")
    shop.commit()
    shop.git("checkout", "-q", "main")
    shop.write("docs/hours.md", "Open on Tuesdays.\n")
    shop.commit()
    shop.git("merge", "-q", "--no-commit", "other")
    assert not is_held(shop)
    assert models.calls() == []


# The person's answer


@pytest.mark.parametrize(
    "message", ["Fine finding 1.", "`fine finding 1 in repo`", "fine findings 1", "fine finding 1!"]
)
def test_the_answer_may_be_written_in_more_ways(shop: Repo, message: str) -> None:
    shop.write("docs/club.md", f"{ADDRESS}\n")
    assert is_held(shop)
    assert "Fine in repo" in say(shop, message)["person"]
    assert not is_held(shop)


def test_more_than_one_can_be_answered_at_once(shop: Repo, models: StandIn) -> None:
    models.behave(find(), find("Kim Example"))
    shop.write("docs/club.md", f"{ADDRESS}\nKim Example lives there too.\n")
    assert is_held(shop)
    assert "Fine in repo" in say(shop, "fine findings 1 and 2")["agent"]
    assert not is_held(shop)


def test_an_agent_cant_give_the_answer(shop: Repo) -> None:
    shop.write("docs/club.md", f"{ADDRESS}\n")
    assert is_held(shop)
    done = shop.keeper("fine", "finding", "1")
    assert done.returncode == 2
    assert "Only the person can say this" in done.stderr
    event = {"hook_event_name": "UserPromptSubmit", "cwd": str(shop.path), "prompt": "fine finding 1"}
    shop.env["CLAUDE_CODE_EXECPATH"] = "claude"  # of a command that an agent runs
    told = shop.keeper("hook", stdin=json.dumps(event)).stdout
    del shop.env["CLAUDE_CODE_EXECPATH"]
    assert "nothing was changed: Only the person can say this" in told
    assert is_held(shop)


def test_the_person_can_answer_in_a_terminal(shop: Repo) -> None:
    shop.write("docs/club.md", f"{ADDRESS}\n")
    assert is_held(shop)
    done = shop.apart("fine", "finding", "1")
    assert (done.returncode, done.stderr) == (0, "")
    assert not is_held(shop)


def test_an_answer_about_nothing_is_told(shop: Repo) -> None:
    assert "nothing was changed: there is no finding 4 here" in say(shop, "fine finding 4")["agent"]


# Telling the agent


def tell(repo: Repo, event: str, *flags: str, tool: str = "claude", **more: object) -> tuple[int, str, str]:
    """
    What a hook answers: how it ends, what it says, and what it says as an error.
    """
    turn = "prompt_id" if tool == "claude" else "turn_id"
    told = {"hook_event_name": event, "session_id": "s1", "cwd": str(repo.path), turn: "t1", **more}
    done = repo.keeper("hook", *flags, stdin=json.dumps(told))
    return done.returncode, done.stdout, done.stderr


def write_in_a_reply(repo: Repo, text: str, path: str = "docs/club.md") -> None:
    repo.configure(mode="warn", sweep={"after_reply": True})
    tell(repo, "UserPromptSubmit", prompt="Go on")
    repo.write(path, text)


def test_something_private_wakes_an_agent_that_can_be_woken(shop: Repo) -> None:
    write_in_a_reply(shop, f"# The club\n\n{ADDRESS}\n")
    code, said, told = tell(shop, "Stop", "--wake")
    assert (code, said) == (2, "")
    assert "finding 1: docs/club.md, line 3, may hold something private" in told
    assert "ask them now" in told
    assert 'type "fine finding 1 in repo"' in told
    assert "Jo Example" not in told
    assert tell(shop, "Stop", "--wake") == (0, "", "")  # it is told once
    assert "finding" not in tell(shop, "UserPromptSubmit", prompt="Go on")[1]


def test_nothing_else_wakes_it(shop: Repo, models: StandIn) -> None:
    models.behave(find(kind="not-needed"))
    write_in_a_reply(shop, f"{ADDRESS}\n")
    assert tell(shop, "Stop", "--wake") == (0, "", "")
    assert "docs/club.md may be a leftover" in tell(shop, "UserPromptSubmit", prompt="Go on")[1]


def test_where_the_agent_cant_be_woken_it_comes_with_the_next_message(shop: Repo) -> None:
    write_in_a_reply(shop, f"{ADDRESS}\n")
    assert tell(shop, "Stop", tool="codex") == (0, "", "")
    assert is_held(shop)  # and the commit waits all the same
    write_in_a_reply(shop, f"{ADDRESS}\nKim Example.\n")


def test_a_sweep_after_a_reply_holds_the_commit_without_reading_again(shop: Repo, models: StandIn) -> None:
    write_in_a_reply(shop, f"{ADDRESS}\n")
    tell(shop, "Stop")
    switch_on(shop)
    assert is_held(shop)
    assert len(models.calls()) == 1
