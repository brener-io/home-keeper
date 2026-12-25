from __future__ import annotations

import json

import pytest
from conftest import Repo

SHORT = "- [x] done\n"
TOO_LONG = SHORT * 4  # 12 words, limit 10


@pytest.fixture
def agreed(repo: Repo) -> Repo:
    """
    A repo whose person agreed that finished entries may be taken out of STATUS.md.
    """
    repo.configure(working_files=["STATUS.md"])
    repo.write("STATUS.md", SHORT)
    repo.commit()
    return repo


@pytest.fixture
def online(agreed: Repo) -> Repo:
    """
    The same repo with a Git server that nothing was pushed to yet.
    """
    add_server(agreed)
    return agreed


def add_server(repo: Repo) -> None:
    repo.git("init", "-q", "--bare", "-b", "main", "../server.git")
    repo.git("remote", "add", "origin", "../server.git")


def told(repo: Repo, path: str) -> str:
    """
    What the agent hears after it saves the file.
    """
    return json.loads(repo.save_event(path).stdout)["hookSpecificOutput"]["additionalContext"]


def kept_copy(repo: Repo, said: str) -> str:
    """
    What the agent sees when it runs the command it was given.
    """
    command = next(part for part in said.split("`") if part.startswith("git show"))
    return repo.run("sh", "-c", command).stdout


def test_the_agent_is_told_which_copy_holds_the_entries_it_may_take_out(agreed: Repo) -> None:
    agreed.write("STATUS.md", TOO_LONG)
    said = told(agreed, "STATUS.md")
    assert "STATUS.md is 12 words, limit 10" in said
    assert kept_copy(agreed, said) == SHORT


def test_entries_the_git_server_has_no_copy_of_stay(online: Repo) -> None:
    online.write("STATUS.md", TOO_LONG)
    said = told(online, "STATUS.md")
    assert "stay" in said
    assert "git show" not in said


def test_after_a_push_only_the_pushed_copy_counts(online: Repo) -> None:
    online.git("push", "-q", "origin", "main")
    online.write("STATUS.md", SHORT * 2)
    online.commit()
    online.write("STATUS.md", TOO_LONG)
    assert kept_copy(online, told(online, "STATUS.md")) == SHORT


def test_a_pushed_branch_is_no_safe_copy_because_it_can_be_deleted(online: Repo) -> None:
    online.git("push", "-q", "origin", "main")
    online.git("checkout", "-q", "-b", "feature")
    online.write("STATUS.md", SHORT * 2)
    online.commit()
    online.git("push", "-q", "-u", "origin", "feature")
    online.write("STATUS.md", TOO_LONG)
    assert kept_copy(online, told(online, "STATUS.md")) == SHORT


def test_the_main_branch_may_have_any_name(online: Repo) -> None:
    online.git("push", "-q", "origin", "main:trunk")
    online.git("remote", "set-head", "origin", "trunk")
    online.write("STATUS.md", TOO_LONG)
    assert kept_copy(online, told(online, "STATUS.md")) == SHORT


def test_the_agent_gets_the_newest_version_first(online: Repo) -> None:
    online.git("push", "-q", "origin", "main")
    online.write("STATUS.md", TOO_LONG)
    said = told(online, "STATUS.md")
    assert said.index("git fetch origin") < said.index("git log") < said.index("git show")


@pytest.mark.parametrize("path", ["STATUS.md", "docs/to do.md"])
def test_the_commands_work_as_they_are_written(repo: Repo, path: str) -> None:
    repo.configure(working_files=[path], limits={path: 10})
    repo.write("README.md", f"[list](<{path}>)")
    repo.write(path, SHORT)
    repo.commit()
    add_server(repo)
    repo.git("push", "-q", "origin", "main")
    repo.write(path, TOO_LONG)
    commands = [part for part in told(repo, path).split("`") if part.startswith("git ")]
    assert len(commands) == 4
    for command in commands:
        done = repo.run("sh", "-c", command)
        assert done.returncode == 0, done.stderr


def test_a_file_in_no_commit_keeps_its_entries(repo: Repo) -> None:
    repo.configure(working_files=["STATUS.md"])
    repo.commit()
    repo.write("STATUS.md", TOO_LONG)
    assert "stay" in told(repo, "STATUS.md")


def test_without_any_commit_the_entries_stay(repo: Repo) -> None:
    repo.configure(working_files=["STATUS.md"])
    repo.write("STATUS.md", TOO_LONG)
    assert "stay" in told(repo, "STATUS.md")


def test_a_commit_that_is_on_no_branch_is_no_safe_copy(agreed: Repo) -> None:
    agreed.git("checkout", "-q", "--detach")
    agreed.write("STATUS.md", SHORT * 2)
    agreed.commit()
    agreed.write("STATUS.md", TOO_LONG)
    assert "stay" in told(agreed, "STATUS.md")


def test_a_full_working_file_never_blocks_a_commit(agreed: Repo) -> None:
    agreed.write("STATUS.md", TOO_LONG)
    done = agreed.check_staged()
    assert done.returncode == 0
    assert "git show" in done.stdout
    assert "refused" not in done.stdout


def test_other_problems_in_the_same_commit_still_block_it(agreed: Repo) -> None:
    agreed.write("STATUS.md", TOO_LONG)
    agreed.write("AGENTS.md", TOO_LONG)
    done = agreed.check_staged()
    assert done.returncode == 1
    refused, _, warned = done.stdout.partition("warning only")
    assert "AGENTS.md" in refused
    assert "STATUS.md" in warned


def test_other_files_get_the_usual_message(agreed: Repo) -> None:
    agreed.write("AGENTS.md", TOO_LONG)
    assert "AGENTS.md is 12 words, limit 10. Cut what is finished or no longer true." in told(agreed, "AGENTS.md")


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


def test_taking_a_working_file_off_the_list_is_quiet(agreed: Repo) -> None:
    agreed.configure()
    done = agreed.check_staged()
    assert (done.returncode, done.stdout) == (0, "")
