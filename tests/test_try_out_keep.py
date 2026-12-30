"""
A try-out that the person keeps, all of it or without some numbers of its clean-up.
"""

from __future__ import annotations

import json
import re
import subprocess
from pathlib import Path
from typing import Any, NamedTuple

import pytest
from conftest import Repo

PLAN = "# The plan\n\n" + "".join(f"Step {number} of the plan has words of its own.\n" for number in range(40))
HOW = "# How\n\n" + "".join(f"Way {number} goes like this.\n" for number in range(20))


class Tried(NamedTuple):
    mine: Repo  # the person's own folder
    there: Repo  # the separate one
    day: str  # what the names of the try-out end with

    @property
    def branch(self) -> str:
        return f"home-keeper-try-out-{self.day}"

    @property
    def starting_point(self) -> str:
        return f"before-home-keeper-{self.day}"


def commit(repo: Repo, message: str) -> None:
    repo.git("add", "-A")
    repo.git("commit", "-q", "--no-verify", "-m", message)


def read(repo: Repo, *args: str) -> str:
    done = repo.run("git", *args)
    assert done.returncode == 0, done.stderr
    return done.stdout.strip()


def list_branches(repo: Repo) -> list[str]:
    return read(repo, "for-each-ref", "--format=%(refname:short)", "refs/heads").splitlines()


@pytest.fixture
def tried(bare_repo: Repo) -> Tried:
    """
    A try-out of which the clean-up is done. Number 2 has two commits, 3 links to where it put the plan, and 4 stands
    alone.
    """
    mine = bare_repo
    mine.write("AGENTS.md", "# Rules\n\nThe plan is in PLAN.md, and the rest in docs/how.md.\n")
    mine.write("PLAN.md", PLAN)
    mine.write("docs/how.md", HOW)
    mine.write("docs/old.md", "# Old\n\nThis is finished.\n")
    mine.write("docs/index.md", "# Index\n\nSee how.md and old.md.\n")
    mine.commit()
    done = mine.keeper("try-out", "start")
    assert (done.returncode, done.stderr) == (0, "")
    listed = mine.run("git", "worktree", "list", "--porcelain").stdout
    folder = Path(re.findall(r"^worktree (.+)$", listed, re.MULTILINE)[-1])
    there = mine.at(folder)
    there.write("docs/how.md", HOW.replace("Way 19 goes like this.\n", ""))
    commit(there, "1: Shorten how it works")
    there.git("mv", "PLAN.md", "docs/plan.md")
    there.write("docs/plan.md", PLAN.replace("Step 3 of the plan has words of its own.\n", ""))
    rules = (folder / "AGENTS.md").read_text(encoding="utf-8")
    there.write("AGENTS.md", rules.replace("PLAN.md", "docs/plan.md"))
    commit(there, "2: Move the plan to docs")
    there.write("docs/index.md", "# Index\n\nSee how.md, old.md and plan.md.\n")
    commit(there, "3: Name the plan in the index")
    there.git("rm", "-q", "docs/old.md")
    commit(there, "4: Remove what is finished")
    there.write("docs/plan.md", PLAN)
    commit(there, "2: Put back the third step")
    return Tried(mine, there, folder.name.rpartition("-try-out-")[2])


def keep(tried: Tried, *more: str) -> subprocess.CompletedProcess[str]:
    return tried.mine.keeper("try-out", "keep", *more)


def keep_well(tried: Tried, *more: str) -> str:
    done = keep(tried, *more)
    assert (done.returncode, done.stderr) == (0, "")
    return done.stdout


def read_record(tried: Tried) -> dict[str, Any]:
    """
    What the settings in the try-out remember.
    """
    return json.loads((tried.there.path / ".home-keeper/config.json").read_text(encoding="utf-8"))["try_out"]


# Before the person chooses


def test_it_names_each_number_and_what_builds_on_it(tried: Tried) -> None:
    before = read(tried.mine, "for-each-ref")
    said = keep_well(tried)
    assert "  2: Move the plan to docs. Put back the third step\n" in said
    assert "     3 builds on it: docs/index.md links to docs/plan.md\n" in said
    assert said.count("builds on it") == 1
    assert "It goes into main." in said
    assert read(tried.mine, "for-each-ref") == before


def test_a_later_number_that_changes_the_same_note_builds_on_it(tried: Tried) -> None:
    tried.there.write("docs/how.md", HOW.replace("Way 18 goes like this.\n", ""))
    commit(tried.there, "5: Shorten it more")
    said = keep_well(tried)
    assert "     5 builds on it: it changes docs/how.md too\n" in said


# All of it except some numbers


def test_a_number_that_is_left_out_goes_with_all_of_its_commits(tried: Tried) -> None:
    head = read(tried.mine, "rev-parse", "HEAD")
    said = keep_well(tried, "--apply", "--except", "2")
    assert "Taken out: 2.\n" in said
    assert (tried.there.path / "PLAN.md").read_text(encoding="utf-8") == PLAN
    assert not (tried.there.path / "docs/plan.md").exists()
    assert "PLAN.md" in (tried.there.path / "AGENTS.md").read_text(encoding="utf-8")
    assert not (tried.there.path / "docs/old.md").exists()
    assert "Way 19" not in (tried.there.path / "docs/how.md").read_text(encoding="utf-8")
    assert "  - docs/index.md names docs/plan.md\n" in said
    assert read(tried.mine, "rev-parse", "HEAD") == head
    assert read(tried.there, "status", "--short") == ""


def test_what_names_a_note_that_went_is_put_right_before_it_goes_on(tried: Tried) -> None:
    keep_well(tried, "--apply", "--except", "2", "4")
    said = keep_well(tried)
    assert "Taken out: 2 and 4.\n" in said
    assert "docs/index.md names docs/plan.md" in said
    assert read_record(tried)["starting_commit"] == ""
    tried.there.write("docs/index.md", "# Index\n\nSee how.md, old.md and PLAN.md.\n")
    commit(tried.there, "Name the plan where it is")
    said = keep_well(tried, "--apply")
    assert "names docs/plan.md" not in said
    assert "It is ready to go into main" in said
    index = read(tried.there, "rev-parse", "HEAD:docs/index.md")
    assert read_record(tried)["notes"]["docs/index.md"] == index


def test_a_note_that_still_names_it_does_not_hold_it_up_twice(tried: Tried) -> None:
    keep_well(tried, "--apply", "--except", "2")
    assert "It is ready to go into main" in keep_well(tried, "--apply")


def test_a_number_that_cannot_go_alone_is_left_with_all_the_rest(tried: Tried) -> None:
    tried.there.write("docs/how.md", "# How\n\nAll in one line.\n")
    commit(tried.there, "5: Shorten it more")
    before = read(tried.there, "rev-parse", "HEAD")
    done = keep(tried, "--apply", "--except", "1")
    assert (done.returncode, done.stdout) == (2, "")
    assert "docs/how.md" in done.stderr
    assert "Nothing was changed" in done.stderr
    assert read(tried.there, "rev-parse", "HEAD") == before
    assert read(tried.there, "status") == f"On branch {tried.branch}\nnothing to commit, working tree clean"
    assert "Taken out: 1 and 5." in keep_well(tried, "--apply", "--except", "1", "5")


def test_a_number_that_is_not_there_is_named(tried: Tried) -> None:
    done = keep(tried, "--apply", "--except", "2", "7")
    assert done.returncode == 2
    assert "7" in done.stderr
    assert "docs/plan.md" in read(tried.there, "ls-files")


@pytest.mark.parametrize("more", [[], ["--except", "2"]])
def test_work_in_the_folder_that_is_not_committed_comes_first(tried: Tried, more: list[str]) -> None:
    tried.there.write("docs/how.md", "half a tho")
    before = read(tried.there, "rev-parse", "HEAD")
    done = keep(tried, "--apply", *more)
    assert done.returncode == 2
    assert "docs/how.md" in done.stderr
    assert read(tried.there, "rev-parse", "HEAD") == before
    assert (tried.there.path / "docs/how.md").read_text(encoding="utf-8") == "half a tho"


# What the settings remember


def test_the_settings_remember_the_starting_point_and_how_the_clean_up_left_each_note(tried: Tried) -> None:
    start = read(tried.mine, "rev-parse", "HEAD")
    left = {path: read(tried.there, "rev-parse", f"HEAD:{path}") for path in ("AGENTS.md", "docs/plan.md")}
    tried.mine.write("docs/plan-b.md", "# Another plan\n")
    commit(tried.mine, "My own work")
    keep_well(tried, "--apply")
    record = read_record(tried)
    assert record["starting_commit"] == start
    assert record["moved"] == {"docs/plan.md": "PLAN.md"}
    assert {path: record["notes"][path] for path in left} == left
    assert (record["notes"]["PLAN.md"], record["notes"]["docs/old.md"]) == ("", "")
    assert set(record["notes"]) == {
        "AGENTS.md",
        "PLAN.md",
        "docs/plan.md",
        "docs/how.md",
        "docs/index.md",
        "docs/old.md",
    }


# The person's newest work


def edit_mine(tried: Tried, path: str, old: str, new: str) -> None:
    text = (tried.mine.path / path).read_text(encoding="utf-8")
    assert old in text
    tried.mine.write(path, text.replace(old, new))
    commit(tried.mine, "My own work")


def test_their_newest_work_comes_in_and_is_named_where_both_changed_a_note(tried: Tried) -> None:
    edit_mine(tried, "PLAN.md", "Step 30 of the plan", "Step 30, which is new,")
    edit_mine(tried, "docs/how.md", "Way 2 goes", "Way 2 now goes")
    tried.there.write("docs/plan.md", PLAN.replace("Step 5 of", "Step five of"))
    commit(tried.there, "2: Write a number in full")
    tried.mine.git("config", "merge.renames", "false")
    tried.mine.write("loose.md", "x")
    said = keep_well(tried, "--apply")
    text = (tried.there.path / "docs/plan.md").read_text(encoding="utf-8")
    assert "Step 30, which is new," in text
    assert "Step five of" in text
    assert "both changes are in now" in said
    assert "  - docs/plan.md (it was PLAN.md)\n" in said
    assert "  - docs/how.md\n" in said
    assert "docs/old.md" not in said
    assert "  - loose.md\n" in said
    assert keep_well(tried) == said


def test_what_git_cannot_join_waits_for_the_person(tried: Tried) -> None:
    tried.there.write("docs/how.md", HOW.replace("Way 2 goes like this.", "Way 2 is short."))
    commit(tried.there, "1: Shorten it more")
    edit_mine(tried, "docs/how.md", "Way 2 goes like this.", "Way 2 goes like that.")
    edit_mine(tried, "docs/old.md", "This is finished.", "This is not finished.")
    edit_mine(tried, "PLAN.md", "Step 30 of the plan", "Step 30, which is new,")
    done = keep(tried, "--apply")
    assert (done.returncode, done.stderr) == (1, "")
    assert "  - docs/how.md\n" in done.stdout
    texts = [
        text if text.startswith("it isn't") else read(tried.mine, *text.split()[1:])
        for text in re.findall(r"^      the (?:try-out|person): +(.+)$", done.stdout, re.MULTILINE)
    ]
    assert "Way 2 is short." in texts[0]
    assert "Way 2 goes like that." in texts[1]
    assert texts[2] == "it isn't there"
    assert "This is not finished." in texts[3]
    assert "docs/plan.md (it was PLAN.md)" in done.stdout.split("Git joined them")[1]
    assert keep(tried).stdout == done.stdout
    assert "is half done" in tried.mine.keeper("try-out").stdout
    tried.there.write("docs/how.md", HOW)
    tried.there.git("add", "--all")
    tried.there.git("commit", "-q", "--no-edit")
    assert "It is ready to go into main" in keep_well(tried)


def test_work_that_came_later_can_still_come_in(tried: Tried) -> None:
    edit_mine(tried, "docs/how.md", "Way 2 goes", "Way 2 now goes")
    keep_well(tried, "--apply")
    record = read_record(tried)
    edit_mine(tried, "docs/how.md", "Way 4 goes", "Way 4 now goes")
    assert "main has newer commits" in keep_well(tried)
    assert "It is ready to go into main" in keep_well(tried, "--apply")
    assert "Way 4 now goes" in (tried.there.path / "docs/how.md").read_text(encoding="utf-8")
    assert read_record(tried) == record
    done = keep(tried, "--apply", "--except", "1")
    assert done.returncode == 2
    assert "no number can be taken out any more" in done.stderr
