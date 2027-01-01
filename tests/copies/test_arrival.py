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

# As Claude Code itself writes it.
OFF = '{"autoUpdates": false, "autoUpdatesProtectedForNative": true}'


def explain(repo: Repo) -> str:
    done = repo.run(sys.executable, COPY, "version")
    assert (done.returncode, done.stderr) == (0, "")
    return done.stdout


def install(repo: Repo) -> None:
    """
    The plugin, in a Claude Code that keeps itself up to date.
    """
    install_in_claude(repo, 1012, listed=1012)
    store(repo, "{}")


def store(repo: Repo, text: str) -> None:
    """
    What Claude Code wrote down for itself, such as whether it may get newer.
    """
    (repo.path / "../home/.claude.json").write_text(text, encoding="utf-8")


def set_in_settings(repo: Repo, **variables: str) -> None:
    (repo.path / "../home/.claude/settings.json").write_text(json.dumps({"env": variables}), encoding="utf-8")


def set_update(repo: Repo, *, on: bool) -> None:
    text = json.dumps({"home-keeper": {"autoUpdate": True} if on else {}})
    (repo.path / "../home/.claude/plugins/known_marketplaces.json").write_text(text, encoding="utf-8")


def test_it_says_when_newer_versions_reach_claude_code_by_themselves(shop: Repo) -> None:
    install(shop)
    set_update(shop, on=True)
    assert "Newer versions reach Claude Code by themselves" in explain(shop)
    set_update(shop, on=False)
    assert "Newer versions don't reach Claude Code by themselves yet" in (said := explain(shop))
    assert 'then home-keeper, then "Turn on auto-update", and start Claude Code again' in said


@pytest.mark.parametrize("text", [None, "{", "[]", '{"home-keeper": 1}', '{"home-keeper": {"autoUpdate": "x"}}'])
def test_what_it_cannot_read_there_counts_as_off(shop: Repo, text: str | None) -> None:
    install(shop)
    if text is not None:
        (shop.path / "../home/.claude/plugins/known_marketplaces.json").write_text(text, encoding="utf-8")
    assert "Newer versions don't reach Claude Code by themselves yet" in explain(shop)


@pytest.mark.parametrize("name", ["DISABLE_UPDATES", "DISABLE_AUTOUPDATER", "CLAUDE_CODE_DISABLE_NONESSENTIAL_TRAFFIC"])
def test_what_stops_every_update_of_claude_code_is_named_with_the_way_by_hand(shop: Repo, name: str) -> None:
    install(shop)
    set_update(shop, on=True)
    shop.env[name] = "1"
    said = explain(shop)
    assert f"can't reach Claude Code by themselves, because {name} is set" in said
    assert "claude plugin marketplace update home-keeper && claude plugin update home-keeper@home-keeper" in said
    shop.env["FORCE_AUTOUPDATE_PLUGINS"] = "1"
    assert "Newer versions reach Claude Code by themselves" in explain(shop)


def test_updates_that_claude_code_has_turned_off_are_noticed_with_both_ways_out(shop: Repo) -> None:
    install(shop)
    set_update(shop, on=True)
    store(shop, OFF)
    said = explain(shop)
    assert "can't reach Claude Code by themselves, because its own updates are turned off" in said
    assert 'type /config, choose Auto-update channel, then "Enable with latest channel", and start Claude Code' in said
    assert '"FORCE_AUTOUPDATE_PLUGINS": "1" under "env" in' in said
    assert "Turn on auto-update" not in said


@pytest.mark.parametrize("on", [True, False])
def test_what_the_settings_say_about_updates_goes_first(shop: Repo, on: bool) -> None:
    install(shop)
    set_update(shop, on=not on)
    text = json.dumps({"extraKnownMarketplaces": {"home-keeper": {"autoUpdate": on}}})
    (shop.path / "../home/.claude/settings.json").write_text(text, encoding="utf-8")
    assert ("Newer versions reach Claude Code by themselves" in explain(shop)) is on


def test_it_says_how_they_reach_codex_and_a_folder_with_skills(shop: Repo) -> None:
    assert "ewer" not in explain(shop)
    put_skills(shop, 1012, "../home/.codex/plugins/cache/home-keeper/home-keeper/local/skills")
    put_skills(shop, 1012)
    said = explain(shop)
    assert "Newer versions reach Codex by themselves" in said
    assert f"The skills in {shop.path / IN_THE_PROJECT} get newer only by hand, with: npx skills update" in said
    assert "Claude Code" not in said


@NEEDS_LINKS
def test_skills_that_two_agents_share_are_named_once(shop: Repo) -> None:
    put_skills(shop, 1012)
    (shop.path / ".claude").mkdir(exist_ok=True)
    (shop.path / ".claude/skills").symlink_to(shop.path / IN_THE_PROJECT)
    assert explain(shop).count("npx skills update") == 1


@pytest.mark.parametrize("text", [None, "", "{", "[]"])
def test_it_promises_nothing_when_it_cannot_find_out_whether_updates_are_on(shop: Repo, text: str | None) -> None:
    install(shop)
    set_update(shop, on=True)
    if text is None:
        (shop.path / "../home/.claude.json").unlink()
    else:
        store(shop, text)
    said = explain(shop)
    assert "home-keeper can't find out whether Claude Code's own updates are on" in said
    assert 'type `claude doctor` in a terminal, and look for "Auto-updates"' in said
    assert "reach Claude Code by themselves" not in said


@pytest.mark.parametrize("text", [OFF, "{"])
def test_the_step_for_the_plugin_comes_after_those_for_claude_code_itself(shop: Repo, text: str) -> None:
    install(shop)
    set_update(shop, on=False)
    store(shop, text)
    said = explain(shop)
    assert said.index("own updates are") < said.index('then home-keeper, then "Turn on auto-update"')


@pytest.mark.parametrize("text", ["{}", '{"autoUpdates": true}', '{"autoUpdates": null}', '{"autoUpdates": "false"}'])
def test_only_a_plain_no_turns_them_off_as_in_claude_code(shop: Repo, text: str) -> None:
    install(shop)
    set_update(shop, on=True)
    store(shop, text)
    assert "Newer versions reach Claude Code by themselves" in explain(shop)


def test_claude_code_from_its_own_installer_can_ignore_that_no(shop: Repo) -> None:
    install(shop)
    set_update(shop, on=True)
    store(shop, OFF.replace("{", '{"installMethod": "native", '))
    assert "Newer versions reach Claude Code by themselves" in explain(shop)


def test_plugins_that_may_get_newer_all_the_same_do(shop: Repo) -> None:
    install(shop)
    set_update(shop, on=True)
    store(shop, OFF)
    set_in_settings(shop, FORCE_AUTOUPDATE_PLUGINS="1")
    assert "Newer versions reach Claude Code by themselves" in explain(shop)


def test_a_variable_in_claude_codes_settings_counts_and_goes_before_the_terminals(shop: Repo) -> None:
    install(shop)
    set_update(shop, on=True)
    set_in_settings(shop, DISABLE_AUTOUPDATER="1")
    assert "because DISABLE_AUTOUPDATER is set" in explain(shop)
    shop.env["DISABLE_AUTOUPDATER"] = "1"
    set_in_settings(shop, DISABLE_AUTOUPDATER="")
    assert "Newer versions reach Claude Code by themselves" in explain(shop)


def test_the_older_file_of_claude_code_goes_before_the_other_unless_it_is_empty(shop: Repo) -> None:
    install(shop)
    set_update(shop, on=True)
    older = shop.path / "../home/.claude/.config.json"
    older.write_text(OFF, encoding="utf-8")
    assert "because its own updates are turned off" in explain(shop)
    older.write_text("{", encoding="utf-8")
    assert f"it can't read {older.resolve()}" in explain(shop)
    older.write_text("", encoding="utf-8")
    assert "Newer versions reach Claude Code by themselves" in explain(shop)


def test_it_looks_where_claude_code_was_told_to_keep_its_files(shop: Repo) -> None:
    install(shop)
    store(shop, OFF)
    moved = shop.path / "../moved"
    (shop.path / "../home/.claude").rename(moved)
    installed = moved / "plugins/installed_plugins.json"
    installed.write_text(installed.read_text(encoding="utf-8").replace("/home/.claude/", "/moved/"), encoding="utf-8")
    (moved / "plugins/known_marketplaces.json").write_text('{"home-keeper": {"autoUpdate": true}}', encoding="utf-8")
    (moved / ".claude.json").write_text("{}", encoding="utf-8")
    shop.env["CLAUDE_CONFIG_DIR"] = str(moved)
    assert "Newer versions reach Claude Code by themselves" in explain(shop)
    (moved / ".claude.json").write_text(OFF, encoding="utf-8")
    assert f'under "env" in {moved / "settings.json"}' in explain(shop)
