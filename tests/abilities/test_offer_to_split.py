"""
After an update, a project with long notes hears once that they can be split. This is the real list of what is new.
"""

from __future__ import annotations

import json
import shutil
import sys

import pytest
from before_the_split import COPY
from conftest import SCRIPT, Repo, read_answer, start_apart
from newer import install_the_one_before_folders, read_now, renew
from with_skills import IN_THE_PROJECT, SILENT, read_version, start
from with_splits import write_part

LONG, SHORT = write_part("prices", 150), write_part("prices", 140)  # 1,052 and 982 words
OFFER = (
    "a long note about several things can become a few short ones in a folder of their own. Notes here that are long"
    " enough to look at"
)


def expect(number: int) -> str:
    return f"- 1: {OFFER}: {number}."


def hear_messages(repo: Repo) -> None:
    hook = {"type": "command", "command": f"python3 {COPY} hook"}
    repo.write(".claude/settings.json", json.dumps({"hooks": {"UserPromptSubmit": [{"hooks": [hook]}]}}))


def say(repo: Repo, message: str) -> None:
    event = repo.describe("UserPromptSubmit", {"prompt": message})
    read_answer(start_apart([sys.executable, COPY, "hook"], repo.path, repo.env, event))


def put_skills_of_now(repo: Repo) -> None:
    for folder in (IN_THE_PROJECT, ".claude/skills"):
        place = repo.path / folder / "home-repair"
        shutil.copytree(SCRIPT.parent, place, ignore=shutil.ignore_patterns("__pycache__"))


@pytest.fixture
def updated(repo: Repo) -> Repo:
    """
    A project that was set up with version 14, and has the copy and the skills of this version since.
    """
    home = repo.path.parent / "home"
    home.mkdir()
    repo.set_home(home)
    install_the_one_before_folders(repo)
    config = repo.path / ".home-keeper/config.json"
    settings = json.loads(config.read_text(encoding="utf-8"))
    config.write_text(json.dumps({**settings, "setup": {"done": True}}), encoding="utf-8")
    put_skills_of_now(repo)
    hear_messages(repo)
    repo.commit()
    done = renew(repo, SCRIPT)
    assert (done.returncode, done.stderr) == (0, "")
    assert read_version(repo) == read_now()
    return repo


def test_after_an_update_it_is_said_once_with_the_number_of_long_notes(updated: Repo) -> None:
    updated.write("docs/shop.md", LONG)
    updated.write("docs/how/ovens.md", LONG)
    updated.write("docs/short.md", SHORT)
    told = start(updated)
    assert told["person"].splitlines() == [
        "home-keeper: new since this project was set up:",
        expect(2),
        'Type /home-repair to see a plan, which changes nothing before your yes, or "skip new 1" to leave it.'
        " This comes only once.",
    ]
    assert expect(2) in told["agent"]
    assert start(updated) == SILENT


def test_after_a_no_nobody_on_the_project_hears_it_again(updated: Repo) -> None:
    updated.write("docs/shop.md", LONG)
    start(updated)
    say(updated, "skip new 1")
    updated.commit()
    updated.git("clone", "-q", ".", "../clone")
    assert start(updated.at(updated.path.parent / "clone")) == SILENT


def test_it_waits_until_a_note_is_long_enough(updated: Repo) -> None:
    updated.write("docs/shop.md", SHORT)
    assert start(updated) == SILENT
    updated.write("docs/shop.md", LONG)
    assert expect(1) in start(updated)["person"]


def test_a_new_project_hears_nothing_because_its_setup_offers_it(updated: Repo) -> None:
    updated.write("docs/shop.md", LONG)
    updated.configure(setup={"done": True, "asked_up_to": read_now()})
    assert start(updated) == SILENT


@pytest.mark.parametrize(
    "path",
    [
        "README.md",
        "docs/README.md",
        "docs/AGENTS.md",
        "CHANGELOG.md",
        "docs/changelog.md",
        "LICENSE.md",
        "docs/licence-fonts.md",
        "docs/adr/0001-ovens.md",
        "docs/Decisions/ovens.md",
        "tools/baking/SKILL.md",
        "tools/baking/more/ovens.md",
        "vendor/oven/how.md",
        "docs/README.de.md",
        "CONTRIBUTING.md",
        "COPYING.md",
        "docs/changes.md",
        "GEMINI.md",
        "docs/decision-records/ovens.md",
        "docs/code_of_conduct.md",
        ".team/memory/ovens.md",
        ".cursor/rules/ovens.md",
        "STATUS.md",
        "docs/log.md",
    ],
)
def test_a_note_that_is_never_split_does_not_count(updated: Repo, path: str) -> None:
    updated.configure(setup={"done": True}, working_files=["docs/log.md"])
    updated.write("tools/baking/SKILL.md", "# Baking\n")
    updated.write(path, LONG)
    assert start(updated) == SILENT


@pytest.mark.parametrize("name", ["history-of-our-prices", "skill-levels", "notice-periods", "support-hours"])
def test_a_note_whose_name_only_begins_like_such_a_one_counts(updated: Repo, name: str) -> None:
    updated.write(f"docs/{name}.md", LONG)
    assert expect(1) in start(updated)["person"]


def test_a_loose_note_in_the_root_counts(updated: Repo) -> None:
    updated.write("PRICES.md", LONG)
    assert expect(1) in start(updated)["person"]


def test_a_link_to_a_note_does_not_count_as_one_more(updated: Repo) -> None:
    updated.write("docs/shop.md", LONG)
    (updated.path / "docs/prices.md").symlink_to("shop.md")
    assert expect(1) in start(updated)["person"]
