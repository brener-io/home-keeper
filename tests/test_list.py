from __future__ import annotations

import time

import pytest
from conftest import Repo
from dates import dates_since


def row(output: str, path: str) -> list[str]:
    """
    The cells of one note's line in the table.
    """
    line = next(line for line in output.splitlines() if line.startswith(f"| {path} |"))
    return [cell.strip() for cell in line.strip("|").split("|")]


def test_each_note_shows_its_size_last_change_and_links(repo: Repo) -> None:
    repo.write("README.md", "See docs/guide.md.")
    repo.write("docs/guide.md", "three short words")
    repo.git("add", "-A")
    repo.env["GIT_COMMITTER_DATE"] = "2024-05-06T12:00:00+00:00"
    repo.git("commit", "-q", "-m", "x")
    done = repo.keeper("list")
    assert done.returncode == 0
    assert row(done.stdout, "docs/guide.md") == ["docs/guide.md", "3", "2024-05-06", "1", ""]
    assert "2 notes, 5 words" in done.stdout


def test_the_last_change_is_the_newest_one(repo: Repo) -> None:
    repo.write("README.md", "one")
    repo.env["GIT_COMMITTER_DATE"] = "2024-05-06T12:00:00+00:00"
    repo.commit()
    del repo.env["GIT_COMMITTER_DATE"]
    repo.write("README.md", "two")
    start = time.time()
    repo.commit()
    assert row(repo.keeper("list").stdout, "README.md")[2] in dates_since(start)


def test_the_year_may_end_between_a_commit_and_the_look_at_its_date(
    repo: Repo, monkeypatch: pytest.MonkeyPatch
) -> None:
    new_year = time.mktime((2027, 1, 1, 0, 0, 0, 0, 0, -1))
    repo.write("README.md", "one")
    repo.env["GIT_COMMITTER_DATE"] = "2026-12-31T23:59:59"
    repo.commit()
    said = row(repo.keeper("list").stdout, "README.md")[2]
    monkeypatch.setattr(time, "time", lambda: new_year + 1)
    assert dates_since(new_year - 2) == {said, "2027-01-01"}


def test_a_note_git_cannot_bring_back_says_so(repo: Repo) -> None:
    repo.write("README.md", "one")
    repo.commit()
    repo.write("README.md", "two")
    repo.write("docs/new.md", "x")
    output = repo.keeper("list").stdout
    assert row(output, "README.md")[2] == "not committed"
    assert row(output, "docs/new.md")[2] == "not committed"


def test_each_note_shows_the_rules_it_breaks(repo: Repo) -> None:
    repo.write("IDEAS.md", "x")
    repo.write("STATUS.md", "word " * 11)
    repo.write("docs/lost.md", "x")
    repo.commit()
    output = repo.keeper("list").stdout
    assert row(output, "IDEAS.md")[4] == "root"
    assert row(output, "STATUS.md")[4] == "size"
    assert row(output, "docs/lost.md")[4] == "unlinked"


def test_ignored_notes_are_left_out(repo: Repo) -> None:
    repo.write("vendor/readme.md", "x")
    repo.write("README.md", "x")
    output = repo.keeper("list").stdout
    assert "vendor" not in output
    assert "1 note," in output


def test_it_works_before_home_keeper_is_set_up_and_changes_nothing(bare_repo: Repo) -> None:
    bare_repo.write("IDEAS.md", "x")
    bare_repo.commit()
    done = bare_repo.keeper("list")
    assert done.returncode == 0
    assert row(done.stdout, "IDEAS.md")[4] == "root"
    assert bare_repo.run("git", "status", "--porcelain").stdout == ""


def test_a_broken_setting_still_stops_it(repo: Repo) -> None:
    repo.configure(mood="warn")
    done = repo.keeper("list")
    assert done.returncode == 2
    assert "mood" in done.stderr
