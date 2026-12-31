"""
The pages of the skills, the way an agent gets them back after its conversation was shortened.
"""

from __future__ import annotations

from pathlib import Path

import pytest
from conftest import ROOT
from test_guide import find_broken_links

SKILLS = sorted((ROOT / "skills").glob("*/SKILL.md"))
PAGES = sorted((ROOT / "skills").glob("*/*.md"))
# Claude Code promises to give back the first 5,000 tokens of a skill, and counts four letters as one token. The rest
# falls off at the end. https://code.claude.com/docs/en/skills#skill-content-lifecycle
GIVEN_BACK = 20_000


def say_what_falls_off(page: Path) -> str:
    """
    Nothing for a page that comes back whole.
    """
    over = len(page.read_text(encoding="utf-8")) - GIVEN_BACK
    return f"{page.parent.name}/{page.name} is {over} letters over the {GIVEN_BACK} that come back" if over > 0 else ""


def test_all_five_skills_are_looked_at() -> None:
    assert len(SKILLS) == 5


@pytest.mark.parametrize("page", SKILLS, ids=lambda page: page.parent.name)
def test_a_skill_comes_back_whole_after_a_shortening(page: Path) -> None:
    assert say_what_falls_off(page) == ""


def test_a_skill_that_is_too_long_is_named_with_how_much(tmp_path: Path) -> None:
    page = tmp_path / "home-baking/SKILL.md"
    page.parent.mkdir()
    page.write_text("x" * 20_000, encoding="utf-8")
    assert say_what_falls_off(page) == ""
    page.write_text("x" * 20_042, encoding="utf-8")
    assert say_what_falls_off(page) == "home-baking/SKILL.md is 42 letters over the 20000 that come back"


@pytest.mark.parametrize("page", PAGES, ids=lambda page: page.relative_to(ROOT / "skills").as_posix())
def test_every_link_in_a_skill_leads_to_a_page_and_a_heading_that_exist(page: Path) -> None:
    assert find_broken_links(page) == []
