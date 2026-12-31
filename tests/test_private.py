"""
What a model finds that may be private: the commit waits for it, and only the person can say that it is fine.
"""

from __future__ import annotations

import json
import shlex
import sys
from pathlib import Path
from typing import Any

import pytest
from conftest import Repo, start_apart
from hooks_apart import end_event, start_hook
from programs import LIMIT, find_plain_path, wait_for, wait_until
from stand_in import StandIn
from test_sweep import wait_for_calls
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
    models.put_first(repo.env)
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
    told = say(shop, "fine finding 1 in repo")
    assert "Fine in repo from now on: finding 1" in told["agent"]
    assert "asked again before that text goes into issues, pull requests and comments" in told["person"]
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
    done = repo.keeper("hook", *flags, stdin=json.dumps(describe(repo, event, tool, **more)))
    return done.returncode, done.stdout, done.stderr


def describe(repo: Repo, event: str, tool: str = "claude", **more: object) -> dict[str, Any]:
    turn = "prompt_id" if tool == "claude" else "turn_id"
    return {"hook_event_name": event, "session_id": "s1", "cwd": str(repo.path), turn: "t1", **more}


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


def test_waking_it_is_written_down_for_the_cost(shop: Repo) -> None:
    write_in_a_reply(shop, f"{ADDRESS}\n")
    told = tell(shop, "Stop", "--wake")[2]
    (woken,) = shop.read_runs("woken agent")
    assert (woken["tool"], woken["session"], woken["caused"]) == ("claude", "s1", "turn")
    assert "home-keeper: " in told  # by this, the cost command finds the turn
    tell(shop, "Stop", "--wake")
    assert len(shop.read_runs("woken agent")) == 1


def test_what_waits_for_the_person_is_counted_once(shop: Repo) -> None:
    shop.write("docs/club.md", f"{ADDRESS}\n")
    assert is_held(shop)
    assert [(run["session"], run["caused"]) for run in shop.read_runs("held commit")] == [("s1", "answer")]
    command = f"gh issue create --title Club --body '{ADDRESS}'"
    assert "wasn't sent" in tell(shop, "PreToolUse", tool_input={"command": command})[1]
    assert [(run["session"], run["caused"]) for run in shop.read_runs("held text")] == [("s1", "answer")]


def test_nothing_else_wakes_it(shop: Repo, models: StandIn) -> None:
    models.behave(find(kind="not-needed"))
    write_in_a_reply(shop, f"{ADDRESS}\n")
    assert tell(shop, "Stop", "--wake") == (0, "", "")
    assert "docs/club.md may be a leftover" in tell(shop, "UserPromptSubmit", prompt="Go on")[1]


def test_where_the_agent_cant_be_woken_it_comes_with_the_next_message(shop: Repo) -> None:
    write_in_a_reply(shop, f"{ADDRESS}\n")
    assert tell(shop, "Stop", tool="codex") == (0, "", "")
    told = tell(shop, "UserPromptSubmit", tool="codex", prompt="Go on")[1]
    assert "finding 1: docs/club.md, line 1, may hold something private" in told
    assert "Jo Example" not in told
    assert "finding" not in tell(shop, "UserPromptSubmit", tool="codex", prompt="Go on")[1]  # it is told once
    assert is_held(shop)  # and the commit waits all the same


def test_a_sweep_after_a_reply_holds_the_commit_without_reading_again(shop: Repo, models: StandIn) -> None:
    write_in_a_reply(shop, f"{ADDRESS}\n")
    tell(shop, "Stop")
    switch_on(shop)
    assert is_held(shop)
    assert len(models.calls()) == 1


def test_what_a_tool_says_gets_no_second_full_stop(shop: Repo, models: StandIn) -> None:
    models.behave(does="fail")
    shop.write("docs/club.md", f"{ADDRESS}\n")
    said = shop.try_commit()
    assert "There's an issue with the selected model.\n" in said.stdout + said.stderr


def test_a_limit_of_one_word_is_told_as_one(shop: Repo) -> None:
    switch_on(shop, words=1)
    shop.write("docs/club.md", f"{ADDRESS}\n")
    said = shop.try_commit()
    assert "more than 1 word is new, so nobody read docs/club.md." in said.stdout + said.stderr


# A private name in the path


@pytest.fixture
def heron(shop: Repo, names: Path) -> Repo:
    """
    A project in which each path that is written holds a private name.
    """
    shop.configure(mode="warn", rules={"names": True}, sweep={"after_reply": True, "at_commit": True})
    shop.commit()
    tell(shop, "UserPromptSubmit", prompt="Go on")
    shop.write("docs/blue-heron.md", f"{ADDRESS}\n")
    return shop


def test_a_private_name_in_the_path_is_told_by_no_hook_and_no_commit(heron: Repo, models: StandIn) -> None:
    models.behave(find(file="docs/blue-heron.md"))
    code, said, told = tell(heron, "Stop", "--wake")
    assert (code, said) == (2, "")
    assert "finding 1: docs/***.md, line 1, may hold something private" in told
    held = heron.try_commit()
    assert "docs/***.md" in held.stdout + held.stderr
    answer = say(heron, "fine finding 1 in repo")
    assert "finding 1, in docs/***.md" in answer["person"]
    for text in (told, held.stdout, held.stderr, *answer.values()):
        assert "heron" not in text.lower()


def test_where_the_agent_cant_be_woken_the_path_is_told_the_same_way(heron: Repo, models: StandIn) -> None:
    models.behave(find(file="docs/blue-heron.md"))
    tell(heron, "Stop", tool="codex")
    told = tell(heron, "UserPromptSubmit", prompt="Go on", tool="codex")[1]
    assert "docs/***.md, line 1, may hold something private" in told
    assert "heron" not in told.lower()


def test_a_leftover_with_a_private_name_in_its_path_is_told_the_same_way(heron: Repo, models: StandIn) -> None:
    models.behave(find(kind="not-needed", file="docs/blue-heron.md"))
    tell(heron, "Stop", "--wake")
    told = tell(heron, "UserPromptSubmit", prompt="Go on")[1]
    assert "docs/***.md may be a leftover" in told
    answer = say(heron, "fine file docs/blue-heron.md")
    assert "Fine in repo from now on: docs/***.md." in answer["person"]
    gone = say(heron, "fine file docs/blue-heron-2.md")
    assert "there is no file docs/***-2.md here" in gone["person"]
    for text in (told, *answer.values(), *gone.values()):
        assert "heron" not in text.lower()


def test_a_file_that_wasnt_read_is_told_the_same_way(heron: Repo, models: StandIn) -> None:
    models.behave(does="fail")
    tell(heron, "Stop", "--wake")
    told = tell(heron, "UserPromptSubmit", prompt="Go on")[1]
    assert "No model read what is new in docs/***.md" in told
    assert "heron" not in told.lower()


# The time limit, and the other reasons to go ahead


def commit_docs(repo: Repo, text: str = f"{ADDRESS}\n") -> tuple[int, str]:
    repo.write("docs/club.md", text)
    done = repo.try_commit()
    return done.returncode, done.stdout + done.stderr


def wait_for_finding(repo: Repo, folder: str) -> None:
    """
    Until it is kept: what may be private in the folder "private", and anything else in "waiting".
    """
    kept = repo.path / ".home-keeper/work" / folder
    wait_until(lambda: list(kept.glob("*.json")), "the late reader never kept what it found")


def test_after_the_time_limit_the_commit_goes_ahead_and_the_reading_goes_on(
    shop: Repo, models: StandIn, tmp_path: Path
) -> None:
    switch_on(shop, commit_seconds=1)
    shop.commit()
    answer, waits = tmp_path / "answer", tmp_path / "waits"
    models.behave(find(), until=answer)
    code, said = commit_docs(shop)
    assert code == 0
    assert said.count("\n") == 1
    assert "wasn't checked for private things: the model needs more than 1 second, and goes on in the backgr" in said
    (waited,) = shop.read_runs("commit")
    assert waited["waited"] >= 1
    wait_for_calls(models, 1)
    assert shop.read_runs("read for a commit") == []  # the reader is still busy
    reply = start_hook(shop, describe(shop, "Stop"), "--wake", sign=waits)
    end_event(reply)
    wait_for(waits)
    answer.touch()
    _, told = reply.communicate(timeout=LIMIT)
    assert reply.returncode == 2
    assert "finding 1: docs/club.md, line 1, may hold something private" in told
    assert "It is in a commit already." in told
    assert "push nothing with it" in told


def test_what_a_late_reader_finds_comes_with_the_next_message_too(shop: Repo, models: StandIn, tmp_path: Path) -> None:
    switch_on(shop, commit_seconds=1)
    shop.commit()
    models.behave(find(), find(kind="not-needed"), until=tmp_path / "answer")
    assert commit_docs(shop)[0] == 0
    (tmp_path / "answer").touch()
    wait_for_finding(shop, "private")
    wait_for_finding(shop, "waiting")
    told = tell(shop, "UserPromptSubmit", prompt="Go on")[1]
    assert "finding 1: docs/club.md" in told
    assert "docs/club.md may be a leftover" in told


def test_a_late_finding_is_told_when_only_the_commit_still_has_it(shop: Repo, models: StandIn, tmp_path: Path) -> None:
    switch_on(shop, commit_seconds=1)
    shop.commit()
    models.behave(find(), until=tmp_path / "answer")
    assert commit_docs(shop)[0] == 0
    shop.write("docs/club.md", "Somebody lives at a canal.\n")
    (tmp_path / "answer").touch()
    told = tell(shop, "Stop", "--wake")[2]
    assert "finding 1: docs/club.md, line 1, may hold something private" in told
    assert "It is in a commit already." in told


def test_a_finding_is_told_in_the_worktree_where_it_was_written(shop: Repo, models: StandIn, tmp_path: Path) -> None:
    switch_on(shop, after_reply=True, commit_seconds=1)
    shop.commit()
    beside, main = shop.path.parent / "beside", shop.path
    shop.git("worktree", "add", "-q", str(beside))
    models.behave(find(), until=tmp_path / "answer")
    shop.path = beside
    assert commit_docs(shop)[0] == 0
    shop.path = main
    (tmp_path / "answer").touch()
    wait_for_finding(shop, "private")
    assert tell(shop, "UserPromptSubmit", prompt="Go on") == (0, "", "")
    shop.path = beside
    assert "finding 1: docs/club.md" in tell(shop, "UserPromptSubmit", prompt="Go on")[1]


def test_a_late_reader_that_fails_is_told(shop: Repo, models: StandIn, tmp_path: Path) -> None:
    switch_on(shop, commit_seconds=1)
    shop.commit()
    models.behave(does="fail", until=tmp_path / "answer")
    assert commit_docs(shop)[0] == 0
    (tmp_path / "answer").touch()
    wait_for_finding(shop, "waiting")
    assert "No model read what is new in docs/club.md" in tell(shop, "UserPromptSubmit", prompt="Go on")[1]


def test_a_model_that_fails_or_is_missing_holds_nothing(shop: Repo, models: StandIn) -> None:
    models.behave(does="fail")
    code, said = commit_docs(shop)
    assert (code, said.count("\n")) == (0, 1)
    assert "wasn't checked for private things: Claude Code says" in said
    models.remove("claude")
    shop.env["PATH"] = find_plain_path()
    models.put_first(shop.env)
    code, said = commit_docs(shop, f"{ADDRESS} Too.\n")
    assert (code, said.count("\n")) == (0, 1)
    assert "wasn't checked for private things: claude isn't installed here." in said


@pytest.mark.parametrize("sweep", [{"after_reply": True}, {}])
def test_a_commit_says_nothing_of_a_check_that_is_switched_off(
    shop: Repo, models: StandIn, sweep: dict[str, object]
) -> None:
    shop.configure(mode="warn", sweep=sweep)
    shop.commit()
    assert commit_docs(shop) == (0, "")
    assert models.calls() == []


def test_what_is_over_the_limit_of_words_is_named(shop: Repo, models: StandIn) -> None:
    switch_on(shop, words=50)
    shop.write("docs/long.md", "Clay is fired twice. " * 40)
    code, said = commit_docs(shop, "Open on Tuesdays.\n")
    assert code == 0
    assert "more than 50 words are new, so nobody read docs/long.md." in said
    assert "Open on Tuesdays." in models.calls()[0]["asked"]


def test_how_long_a_commit_waited_is_recorded(shop: Repo, models: StandIn) -> None:
    models.behave(find(), after=1)
    commit_docs(shop)
    commit_docs(shop)
    first, second = shop.read_runs("commit")
    assert first["waited"] >= 1
    assert len(models.calls()) == 1  # the second commit had nobody to wait for
    assert second["waited"] < first["waited"]
    assert (first["held"], first["unread"]) == (1, "")


# A commit by hand


def commit_by_hand(repo: Repo) -> tuple[int, str]:
    repo.git("add", "-A")
    done = start_apart(["git", "commit", "-q", "-m", "x"], repo.path, repo.env)
    return done.returncode, done.stdout + done.stderr


def test_a_person_who_commits_by_hand_gets_the_findings_there(shop: Repo, models: StandIn) -> None:
    tell(shop, "UserPromptSubmit", prompt="Go on")
    models.behave(find(), find(kind="not-needed"))
    shop.write("docs/club.md", f"{ADDRESS}\n")
    code, said = commit_by_hand(shop)
    assert code == 1
    assert "docs/club.md may be a leftover that nobody needs" in said
    assert "finding 1: docs/club.md, line 1, may hold something private" in said
    assert "leftover" not in tell(shop, "UserPromptSubmit", prompt="Go on")[1]


def test_by_hand_where_no_agent_was_before_it_isnt_known_which_model_to_ask(shop: Repo, models: StandIn) -> None:
    shop.write("docs/club.md", f"{ADDRESS}\n")
    code, said = commit_by_hand(shop)
    assert code == 0
    assert "no agent worked here before, so it isn't known which model to ask" in said
    assert models.calls() == []


# In Codex, whose sandbox lets a commit reach no model


def commit_in_a_sandbox(repo: Repo, command: str) -> tuple[int, str]:
    """
    A command of Codex that commits: first its hook outside the sandbox, then the command inside it.
    """
    asked = {"tool_name": "Bash", "tool_input": {"command": command}}
    assert tell(repo, "PreToolUse", tool="codex", **asked) == (0, "", "")
    repo.env.update(RUN_BY["codex"], CODEX_SANDBOX_NETWORK_DISABLED="1")
    done = repo.run_line(command)
    del repo.env["CODEX_SANDBOX_NETWORK_DISABLED"]
    return done.returncode, done.stdout + done.stderr


@pytest.mark.parametrize(
    "command",
    [
        "git add docs/club.md && git commit -q -m x",
        "git add -A && git commit -q -m x",
        "git add docs; git commit -q -m x",
        "cd docs && git add club.md && git commit -q -m x",
        "git add 'docs/*.md' && git commit -q -m x",
    ],
)
def test_codex_has_it_read_before_the_command(shop: Repo, models: StandIn, command: str) -> None:
    shop.write("docs/club.md", f"{ADDRESS}\n")
    shop.write("docs/mine.txt", "Not for this commit.\n")
    code, said = commit_in_a_sandbox(shop, command)
    assert code == 1
    assert "finding 1: docs/club.md, line 1, may hold something private" in said
    (call,) = models.calls()
    assert call["tool"] == "codex"
    if "club.md" in command:
        assert "Not for this commit" not in call["asked"]


def test_codex_has_it_read_when_the_same_command_writes_it(shop: Repo, models: StandIn) -> None:
    command = (
        f"cat > hours.md <<'END'\n# Hours\n\n{ADDRESS}\nEND\n"
        "printf '\\n- [Hours](hours.md)\\n' >> README.md\n"
        "git add README.md hours.md && git commit -q -m x"
    )
    code, said = commit_in_a_sandbox(shop, command)
    assert code == 1
    assert "finding 1: hours.md, line 3, may hold something private" in said
    assert "wasn't checked" not in said
    (call,) = models.calls()
    assert "[Hours](hours.md)" in call["asked"]


def test_codex_says_so_when_a_script_writes_a_part_in_the_same_command(shop: Repo, models: StandIn) -> None:
    models.behave()
    write = f'{shlex.quote(sys.executable)} -c \'open("hours.md", "w").write(chr(65) * 9)\''
    command = f"{write}; git add -A && git commit -q -m x"
    code, said = commit_in_a_sandbox(shop, command)
    assert (code, said.count("wasn't checked")) == (0, 1)
    assert "wasn't checked for private things: some of it wasn't there yet when the hook read it" in said


def test_codex_says_why_nobody_read_it(shop: Repo, models: StandIn) -> None:
    models.behave(does="fail")
    shop.write("docs/club.md", f"{ADDRESS}\n")
    code, said = commit_in_a_sandbox(shop, "git add -A && git commit -q -m x")
    assert (code, said.count("\n")) == (0, 1)
    assert "wasn't checked for private things: Codex says" in said
    shop.write("docs/other.md", "Open on Tuesdays.\n")
    shop.env.update(CODEX_SANDBOX_NETWORK_DISABLED="1")
    assert "no hook read it before the command" in shop.try_commit().stderr


# Text on its way to a Git server


def send(repo: Repo, command: str, tool: str = "claude") -> dict[str, Any]:
    code, said, _ = tell(repo, "PreToolUse", tool=tool, tool_name="Bash", tool_input={"command": command})
    assert code == 0
    return json.loads(said) if said else {}


@pytest.mark.parametrize("tool", ["claude", "codex"])
def test_text_on_its_way_to_a_git_server_waits_too(shop: Repo, models: StandIn, tool: str) -> None:
    command = f"gh issue create --title 'A wheel' --body 'It broke. {ADDRESS}'"
    answer = send(shop, command, tool)["hookSpecificOutput"]
    assert answer["permissionDecision"] == "deny"
    said = answer["permissionDecisionReason"]
    assert "this wasn't sent, because a second model found something in it that may be private" in said
    assert "finding 1: " in said
    assert 'type "fine finding 1 in repo"' in said
    assert "Jo Example" not in said
    assert models.calls()[0]["tool"] == tool
    say(shop, "fine finding 1")
    assert send(shop, command, tool) == {}
    assert len(models.calls()) == 1


def comment(repo: Repo, text: str = ADDRESS) -> str:
    """
    Why a comment with this text wasn't sent, or nothing when it was.
    """
    answer = send(repo, f"gh pr comment 3 --body {shlex.quote(text)}")
    return str(answer["hookSpecificOutput"]["permissionDecisionReason"]) if answer else ""


def test_a_yes_about_a_note_does_not_let_its_text_out_to_a_git_server(shop: Repo, models: StandIn) -> None:
    shop.write("docs/club.md", f"{ADDRESS}\n")
    assert is_held(shop)
    said = say(shop, "fine finding 1")["agent"]
    assert (
        "It counts for the project's files. The person is asked again before that text goes into issues, pull requests"
        in said
    )
    assert not is_held(shop)
    held = comment(shop)
    assert "this wasn't sent" in held
    assert "finding 2: " in held
    assert "finding 1" not in held
    assert "said yes to the same text in a file" in held
    assert "Jo Example" not in held
    said = say(shop, "fine finding 2")["agent"]
    assert "It counts for the project's files, and for issues, pull requests and comments with that text" in said
    assert comment(shop) == ""
    assert len(models.calls()) == 1  # the text was known all along
    assert comment(shop, f"The wheel broke.\n\n{ADDRESS}\nAsk there.") == ""


def test_a_commit_does_not_wait_for_what_was_only_asked_about_a_comment(shop: Repo) -> None:
    shop.write("docs/club.md", f"{ADDRESS}\n")
    assert is_held(shop)
    say(shop, "fine finding 1")
    assert "finding 2: " in comment(shop)
    assert not is_held(shop)


def test_a_yes_about_a_comment_settles_the_same_text_in_a_file(shop: Repo) -> None:
    shop.write("docs/club.md", f"{ADDRESS}\n")
    assert is_held(shop)
    held = comment(shop)
    assert "finding 2: " in held
    assert "finding 1" not in held
    assert "said yes" not in held
    say(shop, "fine finding 2")
    assert comment(shop) == ""
    assert not is_held(shop)


def test_nothing_else_in_a_sent_text_stops_it(shop: Repo, models: StandIn) -> None:
    text = shop.path.parent / "comment.txt"
    text.write_text(ADDRESS, encoding="utf-8")
    models.behave(find(kind="not-needed", file=str(text)))
    assert send(shop, f"gh pr comment 3 --body-file {text}") == {}
    assert len(models.calls()) == 1
    # It is no file of the project, so there is nothing to put right either.
    assert "leftover" not in tell(shop, "UserPromptSubmit", prompt="Go on")[1]


def test_a_sent_text_waits_no_longer_than_a_commit(shop: Repo, models: StandIn, tmp_path: Path) -> None:
    switch_on(shop, commit_seconds=1)
    models.behave(find(), until=tmp_path / "answer")
    said = send(shop, f"gh pr comment 3 --body '{ADDRESS}'")
    assert "permissionDecision" not in said["hookSpecificOutput"]
    assert "wasn't checked for private things: the model needs more than 1 second," in said["systemMessage"]
    (tmp_path / "answer").touch()
    code, _, told = tell(shop, "Stop", "--wake")
    assert code == 2
    assert "It was sent already." in told
    assert shop.read_runs("send")[0]["waited"] >= 1


def test_what_a_script_sends_unseen_is_said(shop: Repo) -> None:
    said = send(shop, 'gh pr comment 3 --body "$(cat notes.txt)"')
    assert "wasn't checked for private things" in said["systemMessage"]


# A yes that could mean two things


def test_a_number_that_could_mean_a_name_or_a_finding_is_asked_about(shop: Repo) -> None:
    names = shop.path.parent / "names.txt"
    names.write_text("Blue Heron\n", encoding="utf-8")
    shop.git("config", "home-keeper.names", str(names))
    shop.configure(mode="warn", rules={"names": True}, sweep={"at_commit": True})
    shop.commit()
    commit_docs(shop)
    told = say(shop, "fine 1")["agent"]
    assert 'Type "fine finding 1" for what it found, or "fine 1 in repo" for the name' in told
    assert names.read_text(encoding="utf-8") == "Blue Heron\n"
    assert "Fine in repo" in say(shop, "fine 1 in repo")["agent"]
    assert "Fine in repo" in say(shop, "fine finding 1")["agent"]
    assert "Blue Heron" in names.read_text(encoding="utf-8")


# The settings


def test_a_shorter_wait_and_a_sweep_that_goes_off_are_told(shop: Repo) -> None:
    switch_on(shop, commit_seconds=5)
    assert "a commit waits 5 seconds for the sweep, was 20" in shop.check_staged().stdout
    shop.configure(mode="warn")
    assert "sweep.at_commit is off" in shop.check_staged().stdout
