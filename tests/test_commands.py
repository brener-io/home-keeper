from __future__ import annotations

import json

import pytest
from conftest import CONFIG, Repo

TOO_LONG = "word " * 11

# Modes


def test_warn_mode_reports_but_lets_the_commit_through(repo: Repo) -> None:
    repo.configure(mode="warn")
    repo.write("STATUS.md", TOO_LONG)
    done = repo.check_staged()
    assert done.returncode == 0
    assert "STATUS.md" in done.stdout


def test_off_says_nothing(repo: Repo) -> None:
    repo.configure(mode="off")
    repo.write("STATUS.md", TOO_LONG)
    done = repo.check_staged()
    assert (done.returncode, done.stdout) == (0, "")


def test_a_full_check_lists_old_problems_without_failing(repo: Repo) -> None:
    repo.write("STATUS.md", TOO_LONG)
    repo.write("IDEAS.md", "x")
    repo.commit()
    done = repo.keeper("check")
    assert done.returncode == 0
    assert "STATUS.md" in done.stdout
    assert "IDEAS.md" in done.stdout


def test_a_commit_that_makes_nothing_worse_is_quiet(repo: Repo) -> None:
    repo.write("STATUS.md", TOO_LONG)
    repo.commit()
    done = repo.check_staged()
    assert (done.returncode, done.stdout) == (0, "")


def test_a_full_check_sees_files_not_yet_added(repo: Repo) -> None:
    repo.write("STATUS.md", TOO_LONG)
    done = repo.keeper("check")
    assert done.returncode == 1
    assert "STATUS.md" in done.stdout


def test_a_clean_check_says_how_many_files_it_read(repo: Repo) -> None:
    repo.write("STATUS.md", "x")
    repo.write("README.md", "x")
    assert "2 files" in repo.keeper("check").stdout


# Settings


@pytest.mark.parametrize(
    "bad",
    [
        "{",
        "[]",
        json.dumps({**CONFIG, "mode": "blokc"}),
        json.dumps({"mode": "warn", "limit": {}}),
        json.dumps({**CONFIG, "limits": {"STATUS.md": "ten"}}),
        json.dumps({**CONFIG, "root_allow": "README.md"}),
    ],
)
def test_a_broken_settings_file_stops_with_a_clear_message(repo: Repo, bad: str) -> None:
    repo.write(".home-keeper/config.json", bad)
    repo.write("STATUS.md", TOO_LONG)
    done = repo.keeper("check")
    assert done.returncode == 2
    assert "config.json" in done.stderr
    assert "Traceback" not in done.stderr


def test_a_glossary_may_sit_in_the_root_unless_the_settings_say_otherwise(bare_repo: Repo) -> None:
    bare_repo.write(".home-keeper/config.json", json.dumps({"mode": "block"}))
    bare_repo.write("GLOSSARY.md", "x")
    bare_repo.write("IDEAS.md", "x")
    done = bare_repo.check_staged()
    assert done.returncode == 1
    assert "IDEAS.md" in done.stdout
    assert "GLOSSARY.md" not in done.stdout


def test_a_repo_without_settings_says_how_to_add_them(bare_repo: Repo) -> None:
    done = bare_repo.keeper("check")
    assert done.returncode == 2
    assert "install" in done.stderr


# The save hook


@pytest.mark.parametrize(("path", "text"), [("STATUS.md", TOO_LONG), ("IDEAS.md", "x")])
def test_the_agent_is_told_about_the_file_it_just_saved(repo: Repo, path: str, text: str) -> None:
    repo.write(path, text)
    done = repo.save_event(path)
    assert done.returncode == 0  # a save is never blocked, even in block mode
    assert path in json.loads(done.stdout)["hookSpecificOutput"]["additionalContext"]


@pytest.mark.parametrize("path", ["README.md", "code.py", "gone.md"])
def test_the_hook_is_quiet_about_everything_else(repo: Repo, path: str) -> None:
    repo.write("STATUS.md", TOO_LONG)
    repo.write("README.md", "x")
    repo.write("code.py", "x")
    done = repo.save_event(path)
    assert (done.returncode, done.stdout) == (0, "")


def test_the_hook_is_quiet_in_a_repo_that_does_not_use_it(bare_repo: Repo) -> None:
    bare_repo.write("STATUS.md", TOO_LONG)
    done = bare_repo.save_event("STATUS.md")
    assert (done.returncode, done.stdout) == (0, "")


def test_the_hook_is_quiet_outside_any_repo(repo: Repo) -> None:
    repo.write("../loose.md", "x")
    done = repo.save_event("../loose.md")
    assert (done.returncode, done.stdout) == (0, "")


# Install


def test_install_starts_in_warn_mode_and_commits_still_work(bare_repo: Repo) -> None:
    assert bare_repo.keeper("install", ".").returncode == 0
    bare_repo.write("STATUS.md", "word " * 5000)
    done = bare_repo.try_commit()
    assert done.returncode == 0
    assert "STATUS.md" in done.stdout + done.stderr


def test_block_mode_stops_the_commit(bare_repo: Repo) -> None:
    bare_repo.keeper("install", ".")
    bare_repo.configure()
    bare_repo.write("STATUS.md", TOO_LONG)
    done = bare_repo.try_commit()
    assert done.returncode == 1
    assert "STATUS.md" in done.stdout + done.stderr


def test_block_mode_works_from_a_linked_worktree(bare_repo: Repo) -> None:
    bare_repo.keeper("install", ".")
    bare_repo.configure()
    bare_repo.write("STATUS.md", "x")
    bare_repo.commit()
    bare_repo.git("worktree", "add", "-q", "../tree", "-b", "side")
    bare_repo.write("../tree/STATUS.md", TOO_LONG)
    assert bare_repo.run("git", "-C", "../tree", "commit", "-qam", "x").returncode == 1


def test_installing_again_keeps_your_settings(bare_repo: Repo) -> None:
    bare_repo.keeper("install", ".")
    bare_repo.configure(limits={"STATUS.md": 3})
    bare_repo.keeper("install", ".")
    config = json.loads((bare_repo.path / ".home-keeper/config.json").read_text())
    assert config["limits"] == {"STATUS.md": 3}


def test_install_leaves_someone_elses_commit_hook_alone(bare_repo: Repo) -> None:
    bare_repo.write(".git/hooks/pre-commit", "#!/bin/sh\necho mine\n")
    done = bare_repo.keeper("install", ".")
    assert (bare_repo.path / ".git/hooks/pre-commit").read_text() == "#!/bin/sh\necho mine\n"
    assert "already has a pre-commit hook" in done.stdout
