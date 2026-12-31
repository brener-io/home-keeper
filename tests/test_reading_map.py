"""
What an agent can be sent to read, as the command shows it.
"""

from __future__ import annotations

import os
import shlex
import sys

import pytest
from conftest import SCRIPT, Repo
from programs import NEEDS_CLOSED_FILES, NEEDS_LINKS


def show(repo: Repo) -> str:
    done = repo.keeper("reading-map")
    assert (done.returncode, done.stderr) == (0, "")
    return done.stdout


def read_rows(output: str) -> dict[str, list[str]]:
    """
    The cells of each line in both tables, by their first one.
    """
    lines = [line.strip("|").split("|") for line in output.splitlines() if line.startswith("|")]
    return {first.strip(): [cell.strip() for cell in rest] for first, *rest in lines}


def test_it_shows_what_loads_what_is_one_link_away_and_what_is_further(repo: Repo) -> None:
    repo.write("AGENTS.md", "See [the plan](docs/plan.md).")
    repo.write("docs/plan.md", "First `docs/deep.md` and then the rest")
    repo.write("docs/deep.md", "three short words")
    repo.write("docs/lost.md", "nobody links this")
    rows = read_rows(show(repo))
    assert rows["AGENTS.md"] == ["3", "loads by itself"]
    assert rows["docs/plan.md"] == ["6", "one link away"]
    assert rows["docs/deep.md"] == ["3", "further away"]
    assert "docs/lost.md" not in rows
    assert rows["Loads by itself"] == ["1", "3"]
    assert rows["One link away"] == ["1", "6"]
    assert rows["Further away"] == ["1", "3"]
    assert rows["Together"] == ["3", "12"]


@pytest.mark.parametrize(
    "text", ["[x](docs/plan.md#part)", "See `docs/plan.md`.", "Read docs/plan.md.", "`@docs/plan.md`"]
)
def test_ways_to_send_an_agent_to_a_note(repo: Repo, text: str) -> None:
    repo.write("AGENTS.md", text)
    repo.write("docs/plan.md", "x")
    assert read_rows(show(repo))["docs/plan.md"][1] == "one link away"


@pytest.mark.parametrize(
    "block",
    [
        "```\ndocs/plan.md\n```",
        "~~~ text\ndocs/plan.md\n~~~",
        "~~~ text\n@docs/plan.md\n~~~",  # an import is looked for apart, where ``` also counts as code in a line
        "1. Do this:\n\n   ```bash\n   cat docs/plan.md\n   ```",
        "- ```\n  docs/plan.md\n  ```",
        "> ```\n> docs/plan.md\n> ```",
        "````\n```\ndocs/plan.md\n```\n````",
        "```\n~~~\ndocs/plan.md\n```",
        "```\ndocs/plan.md",
    ],
)
def test_a_path_in_a_block_of_code_does_not_count(repo: Repo, block: str) -> None:
    repo.write("AGENTS.md", block)
    repo.write("docs/plan.md", "x")
    assert "docs/plan.md" not in read_rows(show(repo))


@pytest.mark.parametrize("text", ["Keep it in ~/docs/plan.md.", "`~/docs/plan.md`", "<project>/docs/plan.md"])
def test_a_path_that_starts_somewhere_else_is_not_one_of_this_project(repo: Repo, text: str) -> None:
    repo.write("AGENTS.md", text)
    repo.write("docs/plan.md", "x")
    assert "docs/plan.md" not in read_rows(show(repo))


def test_a_path_after_a_block_of_code_counts(repo: Repo) -> None:
    repo.write("AGENTS.md", "```\ncode\n```\n\nSee docs/plan.md, or ```code``` and\ndocs/other.md")
    repo.write("docs/plan.md", "x")
    repo.write("docs/other.md", "x")
    assert {"docs/plan.md", "docs/other.md"} <= read_rows(show(repo)).keys()


def test_an_import_loads_by_itself_and_so_does_what_it_imports(repo: Repo) -> None:
    repo.write("CLAUDE.md", "@AGENTS.md\n- the plan @docs/plan.md for you")
    repo.write("AGENTS.md", "x")
    repo.write("docs/plan.md", "@more/deep.md and docs/linked.md")
    repo.write("docs/more/deep.md", "x")
    repo.write("docs/linked.md", "x")
    rows = read_rows(show(repo))
    loaded = [path for path, cells in rows.items() if cells[-1] == "loads by itself"]
    assert sorted(loaded) == ["AGENTS.md", "CLAUDE.md", "docs/more/deep.md", "docs/plan.md"]
    assert rows["docs/linked.md"][1] == "one link away"


def test_an_import_can_be_any_file_with_text(repo: Repo) -> None:
    repo.write("CLAUDE.md", "@package.json @docs/my\\ plan.md @logo.png @docs @nobody")
    repo.write("package.json", '{"name": "x"}')
    repo.write("docs/my plan.md", "x")
    repo.write("logo.png", "\0")
    rows = read_rows(show(repo))
    assert rows["Loads by itself"][0] == "3"
    assert rows["package.json"] == ["2", "loads by itself"]
    assert rows["docs/my plan.md"][1] == "loads by itself"


def test_claude_code_follows_imports_for_four_steps(repo: Repo) -> None:
    repo.write("CLAUDE.md", "@1.md")
    for number in range(1, 7):
        repo.write(f"{number}.md", f"@{number + 1}.md")
    rows = read_rows(show(repo))
    assert [rows[f"{number}.md"][1] for number in range(3, 7)] == [
        "loads by itself",
        "loads by itself",
        "one link away",
        "further away",
    ]


def test_an_import_in_a_note_that_is_only_linked_does_not_load(repo: Repo) -> None:
    repo.write("AGENTS.md", "docs/plan.md")
    repo.write("docs/plan.md", "@deep.md")
    repo.write("docs/deep.md", "x")
    assert read_rows(show(repo))["docs/deep.md"][1] == "further away"


def test_the_biggest_note_comes_first(repo: Repo) -> None:
    repo.write("AGENTS.md", "docs/a.md docs/b.md")
    repo.write("docs/a.md", "docs/c.md")
    repo.write("docs/b.md", "word " * 2000)
    repo.write("docs/c.md", "word " * 30)
    output = show(repo)
    assert "| docs/b.md | 2,000 |" in output
    assert [path for path in read_rows(output) if path.endswith(".md")] == [
        "docs/b.md",
        "docs/c.md",
        "AGENTS.md",
        "docs/a.md",
    ]


def test_links_in_a_circle_count_each_note_once(repo: Repo) -> None:
    repo.write("CLAUDE.md", "@AGENTS.md")
    repo.write("AGENTS.md", "@CLAUDE.md docs/a.md docs/a.md `docs/a.md`")
    repo.write("docs/a.md", "[b](b.md) [self](a.md)")
    repo.write("docs/b.md", "[a](a.md) ../AGENTS.md")
    assert read_rows(show(repo))["Together"] == ["4", "9"]


def test_a_note_counts_where_it_is_nearest(repo: Repo) -> None:
    repo.write("AGENTS.md", "docs/a.md docs/b.md @docs/c.md")
    repo.write("docs/a.md", "b.md c.md")
    repo.write("docs/b.md", "x")
    repo.write("docs/c.md", "x")
    rows = read_rows(show(repo))
    assert rows["docs/b.md"][1] == "one link away"
    assert rows["docs/c.md"][1] == "loads by itself"


@pytest.mark.parametrize(
    "nothing",
    [
        "docs/gone.md",
        "@gone.md",
        "[x](https://example.com/docs/guide.md)",
        "`" + "long " * 100 + "x.md`",
        "@" + "x" * 5000,
        "[x](%00.md)",
        "`folder.md`",
        "docs/",
    ],
)
def test_a_link_to_nothing_does_not_stop_it(repo: Repo, nothing: str) -> None:
    repo.write("AGENTS.md", f"{nothing} docs/plan.md")
    repo.write("docs/plan.md", "x")
    repo.write("docs/other.md", "x")
    repo.write("folder.md/x.txt", "x")
    assert read_rows(show(repo))["Together"][0] == "2"


def test_the_readme_and_what_only_it_leads_to_stand_apart(repo: Repo) -> None:
    repo.write("AGENTS.md", "`README.md` is for people, docs/both.md is not")
    repo.write("README.md", "docs/both.md docs/people.md")
    repo.write("docs/people.md", "docs/more.md")
    repo.write("docs/more.md", "word " * 1000)
    repo.write("docs/both.md", "x")
    output = show(repo)
    rows = read_rows(output)
    assert rows["Together"] == ["2", "8"]
    assert rows.keys().isdisjoint({"README.md", "docs/people.md", "docs/more.md"})
    assert "Not in it: README.md, which is for people, and 2 notes that only it leads to. 1,003 words." in output


def test_a_readme_alone_stands_apart(repo: Repo) -> None:
    repo.write("AGENTS.md", "docs/a.md")
    repo.write("docs/a.md", "../readme.md")
    repo.write("readme.md", "two words")
    output = show(repo)
    assert read_rows(output)["Together"][0] == "2"
    assert "Not in it: readme.md, which is for people. 2 words." in output


def test_a_readme_that_no_rule_leads_to_is_not_named(repo: Repo) -> None:
    repo.write("AGENTS.md", "x")
    repo.write("README.md", "x")
    assert "README" not in show(repo)


def test_an_imported_readme_counts_because_it_loads(repo: Repo) -> None:
    repo.write("CLAUDE.md", "@README.md")
    repo.write("README.md", "docs/a.md")
    repo.write("docs/a.md", "x")
    output = show(repo)
    assert read_rows(output)["README.md"] == ["1", "loads by itself"]
    assert read_rows(output)["docs/a.md"][1] == "one link away"
    assert "Not in it" not in output


def test_a_readme_in_a_folder_is_a_note_like_any_other(repo: Repo) -> None:
    repo.write("AGENTS.md", "docs/README.md")
    repo.write("docs/README.md", "x")
    assert read_rows(show(repo))["docs/README.md"][1] == "one link away"


def test_it_says_where_it_starts_and_that_nobody_knows_what_was_read(repo: Repo) -> None:
    repo.write("AGENTS.md", "x")
    output = show(repo)
    assert "From AGENTS.md and CLAUDE.md in the root" in output
    assert "what an agent can reach, not what it really read" in output


def test_one_word_is_not_words(repo: Repo) -> None:
    repo.write("AGENTS.md", "README.md")
    repo.write("README.md", "x")
    assert show(repo).endswith("which is for people. 1 word.\n")


def test_it_says_that_there_are_no_rules_for_agents(repo: Repo) -> None:
    repo.write("README.md", "docs/a.md")
    repo.write("docs/a.md", "x")
    output = show(repo)
    assert "no AGENTS.md or CLAUDE.md" in output
    assert "|" not in output


def test_it_works_before_home_keeper_is_set_up_from_a_folder_and_changes_nothing(bare_repo: Repo) -> None:
    bare_repo.write("AGENTS.md", "docs/a.md")
    bare_repo.write("docs/a.md", "x")
    bare_repo.commit()
    done = bare_repo.run_line(f"cd docs && {shlex.join([sys.executable, SCRIPT.as_posix(), 'reading-map'])}")
    assert (done.returncode, done.stderr) == (0, "")
    assert read_rows(done.stdout)["docs/a.md"] == ["1", "one link away"]
    assert bare_repo.run("git", "status", "--porcelain", "--ignored").stdout == ""


def test_outside_a_project_it_says_what_is_wrong(repo: Repo) -> None:
    repo.path = repo.path.parent
    done = repo.keeper("reading-map")
    assert (done.returncode, done.stdout) == (2, "")
    assert done.stderr.startswith("home-keeper: ")


def test_a_broken_setting_and_ignored_notes_make_no_difference(repo: Repo) -> None:
    repo.configure(mood="warn")
    repo.write(".gitignore", "docs/\n")
    repo.write("AGENTS.md", "docs/own.md vendor/a.md")
    repo.write("docs/own.md", "x")
    repo.write("vendor/a.md", "x")
    assert read_rows(show(repo))["One link away"] == ["2", "2"]


@pytest.mark.parametrize("link", ["../other/a.md", "@../other/a.md", "[x](docs/../../other/a.md)"])
def test_it_does_not_look_outside_the_project(repo: Repo, link: str) -> None:
    repo.write("../other/a.md", "x")
    repo.write("AGENTS.md", link)
    assert read_rows(show(repo))["Together"][0] == "1"


@NEEDS_LINKS
def test_a_symbolic_link_counts_as_the_note_it_leads_to(repo: Repo) -> None:
    repo.write("docs/rules/agents.md", "three words [here](near.md)")
    repo.write("docs/rules/near.md", "x")
    (repo.path / "AGENTS.md").symlink_to("docs/rules/agents.md")
    (repo.path / "CLAUDE.md").symlink_to("AGENTS.md")
    rows = read_rows(show(repo))
    assert rows["Loads by itself"] == ["1", "3"]
    assert rows["docs/rules/agents.md"] == ["3", "loads by itself"]
    assert rows["docs/rules/near.md"][1] == "one link away"


@NEEDS_LINKS
def test_rules_that_are_kept_outside_the_project_still_load(repo: Repo) -> None:
    repo.write("../shared/rules.md", "three words docs/a.md")
    repo.write("docs/a.md", "x")
    (repo.path / "CLAUDE.md").symlink_to("../shared/rules.md")
    rows = read_rows(show(repo))
    assert rows["CLAUDE.md"] == ["3", "loads by itself"]
    assert rows["docs/a.md"][1] == "one link away"


def test_text_from_another_system_is_read_all_the_same(repo: Repo) -> None:
    (repo.path / "CLAUDE.md").write_bytes(b"\xef\xbb\xbf@AGENTS.md\r\n")
    (repo.path / "AGENTS.md").write_bytes("```\r\ndocs/a.md\r\n```\r\ncafé docs/b.md\r\n".encode("latin-1"))
    repo.write("docs/a.md", "x")
    repo.write("docs/b.md", "x")
    rows = read_rows(show(repo))
    assert rows["CLAUDE.md"] == ["1", "loads by itself"]
    assert "docs/a.md" not in rows
    assert rows["docs/b.md"][1] == "one link away"


@NEEDS_CLOSED_FILES
def test_a_note_that_nobody_can_open_is_left_out(repo: Repo) -> None:
    repo.write("AGENTS.md", "docs/a.md closed/b.md docs/c.md")
    for path in ("docs/a.md", "closed/b.md", "docs/c.md"):
        repo.write(path, "x")
    (repo.path / "docs/a.md").chmod(0)
    (repo.path / "closed").chmod(0)
    try:
        assert read_rows(show(repo))["Together"][0] == "2"
    finally:
        (repo.path / "closed").chmod(0o755)


@NEEDS_LINKS
def test_one_file_under_two_names_counts_once(repo: Repo) -> None:
    """
    As two spellings are on a Mac and on Windows, where capitals make no difference.
    """
    repo.write("AGENTS.md", "docs/a.md docs/b.md")
    repo.write("docs/a.md", "x")
    os.link(repo.path / "docs/a.md", repo.path / "docs/b.md")  # Python 3.9 has no other way
    assert read_rows(show(repo))["One link away"] == ["1", "1"]


def test_imported_data_without_spaces_is_not_one_word(repo: Repo) -> None:
    repo.write("CLAUDE.md", "@data.json")
    repo.write("data.json", "x" * 8000)
    assert read_rows(show(repo))["data.json"][0] == "1,000"
