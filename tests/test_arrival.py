"""
How newer versions of the skills reach a computer, as the script says it.
"""

from __future__ import annotations

import json
import sys

import pytest
from before_the_split import COPY
from conftest import Repo
from programs import NEEDS_LINKS
from with_skills import IN_THE_PROJECT, install_in_claude, put_skills


def explain(repo: Repo) -> str:
    done = repo.run(sys.executable, COPY, "version")
    assert (done.returncode, done.stderr) == (0, "")
    return done.stdout


def set_update(repo: Repo, *, on: bool) -> None:
    text = json.dumps({"home-keeper": {"autoUpdate": True} if on else {}})
    (repo.path / "../home/.claude/plugins/known_marketplaces.json").write_text(text, encoding="utf-8")


def test_it_says_when_newer_versions_reach_claude_code_by_themselves(shop: Repo) -> None:
    install_in_claude(shop, 12, listed=12)
    set_update(shop, on=True)
    assert "Newer versions reach Claude Code by themselves" in explain(shop)
    set_update(shop, on=False)
    assert "Newer versions don't reach Claude Code by themselves yet" in (said := explain(shop))
    assert 'then home-keeper, then "Turn on auto-update", and start Claude Code again' in said


@pytest.mark.parametrize("text", [None, "{", "[]", '{"home-keeper": 1}', '{"home-keeper": {"autoUpdate": "x"}}'])
def test_what_it_cannot_read_there_counts_as_off(shop: Repo, text: str | None) -> None:
    install_in_claude(shop, 12, listed=12)
    if text is not None:
        (shop.path / "../home/.claude/plugins/known_marketplaces.json").write_text(text, encoding="utf-8")
    assert "Newer versions don't reach Claude Code by themselves yet" in explain(shop)


def test_it_says_how_they_reach_codex_and_a_folder_with_skills(shop: Repo) -> None:
    assert "ewer" not in explain(shop)
    put_skills(shop, 12, "../home/.codex/plugins/cache/home-keeper/home-keeper/local/skills")
    put_skills(shop, 12)
    said = explain(shop)
    assert "Newer versions reach Codex by themselves" in said
    assert f"The skills in {shop.path / IN_THE_PROJECT} get newer only by hand, with: npx skills update" in said
    assert "Claude Code" not in said


@NEEDS_LINKS
def test_skills_that_two_agents_share_are_named_once(shop: Repo) -> None:
    put_skills(shop, 12)
    (shop.path / ".claude").mkdir(exist_ok=True)
    (shop.path / ".claude/skills").symlink_to(shop.path / IN_THE_PROJECT)
    assert explain(shop).count("npx skills update") == 1
