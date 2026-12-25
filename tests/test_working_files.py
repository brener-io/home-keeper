from __future__ import annotations

import json

import pytest
from conftest import Repo

TOO_LONG = "- [x] done\n" * 4  # 12 words, limit 10


@pytest.fixture
def tidied(repo: Repo) -> Repo:
    """
    A repo whose person agreed that finished entries may be taken out of STATUS.md.
    """
    repo.configure(working_files=["STATUS.md"])
    repo.write("STATUS.md", "- [x] done\n")
    repo.commit()
    return repo


def head(repo: Repo) -> str:
    return repo.run("git", "rev-parse", "--short=12", "HEAD").stdout.strip()


def told(repo: Repo, path: str) -> str:
    """
    What the agent hears after it saves the file.
    """
    return json.loads(repo.save_event(path).stdout)["hookSpecificOutput"]["additionalContext"]


def test_the_agent_is_told_which_copy_holds_the_entries_it_may_take_out(tidied: Repo) -> None:
    tidied.write("STATUS.md", TOO_LONG)
    said = told(tidied, "STATUS.md")
    assert "STATUS.md is 12 words, limit 10" in said
    assert f"git show {head(tidied)}:STATUS.md" in said


def test_entries_the_git_server_has_no_copy_of_stay(tidied: Repo) -> None:
    tidied.git("init", "-q", "--bare", "../server.git")
    tidied.git("remote", "add", "origin", "../server.git")
    tidied.write("STATUS.md", TOO_LONG)
    said = told(tidied, "STATUS.md")
    assert "stay" in said
    assert "git show" not in said


def test_after_a_push_only_the_pushed_copy_counts(tidied: Repo) -> None:
    tidied.git("init", "-q", "--bare", "../server.git")
    tidied.git("remote", "add", "origin", "../server.git")
    tidied.git("push", "-q", "origin", "main")
    pushed = head(tidied)
    tidied.write("STATUS.md", "- [x] done\n- [x] later\n")
    tidied.commit()
    tidied.write("STATUS.md", TOO_LONG)
    assert f"git show {pushed}:STATUS.md" in told(tidied, "STATUS.md")


@pytest.mark.parametrize("committed", [True, False])
def test_a_file_git_has_never_held_keeps_its_entries(repo: Repo, committed: bool) -> None:
    repo.configure(working_files=["STATUS.md"])
    if committed:
        repo.commit()
    repo.write("STATUS.md", TOO_LONG)
    assert "stay" in told(repo, "STATUS.md")


def test_a_newer_copy_on_the_git_server_comes_first(tidied: Repo) -> None:
    tidied.git("init", "-q", "--bare", "../server.git")
    tidied.git("remote", "add", "origin", "../server.git")
    tidied.write("STATUS.md", "- [x] done\n- [ ] from another session\n")
    tidied.commit()
    tidied.git("push", "-q", "-u", "origin", "main")
    tidied.git("reset", "-q", "--hard", "HEAD^")
    tidied.write("STATUS.md", TOO_LONG)
    said = told(tidied, "STATUS.md")
    assert "newer" in said
    assert "git show" not in said


def test_the_commit_check_explains_it_too(tidied: Repo) -> None:
    kept = head(tidied)
    tidied.write("STATUS.md", TOO_LONG)
    assert f"git show {kept}:STATUS.md" in tidied.check_staged().stdout


def test_other_files_get_the_usual_message(tidied: Repo) -> None:
    tidied.configure(working_files=["STATUS.md"], limits={"STATUS.md": 10, "README.md": 10})
    tidied.write("README.md", "word " * 11)
    assert "take finished entries out" not in told(tidied, "README.md")


@pytest.mark.parametrize("rules_file", ["AGENTS.md", "CLAUDE.md", "app/AGENTS.md"])
def test_a_file_with_rules_for_agents_is_never_a_working_file(repo: Repo, rules_file: str) -> None:
    repo.configure(working_files=[rules_file])
    done = repo.keeper("check")
    assert done.returncode == 2
    assert rules_file in done.stderr


def test_an_agent_cannot_quietly_give_itself_a_working_file(repo: Repo) -> None:
    repo.commit()
    repo.configure(working_files=["STATUS.md"])
    done = repo.check_staged()
    assert done.returncode == 0
    assert "finished entries may be taken out of STATUS.md" in done.stdout


def test_taking_a_working_file_off_the_list_is_quiet(tidied: Repo) -> None:
    tidied.configure()
    done = tidied.check_staged()
    assert (done.returncode, done.stdout) == (0, "")


def test_the_command_works_for_a_name_with_a_space(repo: Repo) -> None:
    repo.configure(working_files=["docs/to do.md"], limits={"docs/*.md": 10})
    repo.write("README.md", "[list](<docs/to do.md>)")
    repo.write("docs/to do.md", "- [x] done\n")
    repo.commit()
    repo.write("docs/to do.md", TOO_LONG)
    said = told(repo, "docs/to do.md")
    command = next(part for part in said.split("`") if part.startswith("git show"))
    assert repo.run("sh", "-c", command).stdout == "- [x] done\n"
