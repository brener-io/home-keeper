"""
A note that is split into several, in the comparison of a try-out: with its new notes, and never as one that is gone.
"""

from __future__ import annotations

import shlex

import pytest
from conftest import Repo
from with_splits import BIG, LABELS, PRICES, SMALL, SPLIT, split, start, write_notes, write_part
from with_try_outs import commit


@pytest.fixture
def project(bare_repo: Repo) -> Repo:
    write_notes(bare_repo)
    return bare_repo


def compare(repo: Repo, *more: str) -> str:
    done = repo.keeper("try-out", "compare", *more)
    assert (done.returncode, done.stderr) == (0, "")
    return done.stdout


def read_result(repo: Repo) -> str:
    """
    The drawn screen as one line, because it wraps a long sentence.
    """
    return " ".join(repo.keeper("try-out", "result").stdout.replace("║", " ").split())


def read_rows(output: str) -> list[str]:
    """
    Of the table with the notes, from its first row on.
    """
    return output.partition("| Note | What happened | Before | After |\n| --- | --- | --- | --- |\n")[2].splitlines()


def test_a_split_note_is_shown_with_its_new_notes_also_when_most_of_it_is_in_one(project: Repo) -> None:
    there = start(project, SPLIT)
    split(there, {PRICES: BIG, LABELS: SMALL})
    said = compare(project, "--all")
    assert read_rows(said)[:3] == [
        "| docs/shop.md | split into 2 notes | 844 | 844 |",
        f"| {PRICES} | split off from docs/shop.md |  | 702 |",
        f"| {LABELS} | split off from docs/shop.md |  | 142 |",
    ]
    assert "\n2 notes changed: 1 split, 1 longer.\n" in said
    assert "gone" not in said
    assert "moved" not in said


def test_the_old_text_and_that_of_each_new_note_can_be_seen_with_the_commands_it_gives(project: Repo) -> None:
    spaced = "docs/shop/how we label.md"
    there = start(project, {**SPLIT, "to": [PRICES, spaced]})
    split(there, {PRICES: BIG, spaced: SMALL})
    said = compare(project, "--all")
    assert "To see docs/shop.md as it was, and each of its new notes:" in said
    shown = [line.strip() for line in said.splitlines() if line.startswith("  git show ")]
    assert [project.run(*shlex.split(command)).stdout for command in shown] == [BIG + "\n" + SMALL, BIG, SMALL]


def test_a_new_note_that_is_not_there_is_named_and_the_split_is_not_done(project: Repo) -> None:
    there = start(project, SPLIT)
    split(there, {PRICES: BIG})
    said = compare(project, "--all")
    assert f"1 new note of a split isn't there, so that split isn't done: {LABELS}." in said
    assert read_rows(said)[:3] == [
        "| docs/shop.md | split into 1 of 2 notes | 844 | 702 |",
        f"| {PRICES} | split off from docs/shop.md |  | 702 |",
        f"| {LABELS} | isn't there |  |  |",
    ]
    assert f":{LABELS}" not in said
    assert f"{LABELS}." in compare(project)
    assert read_result(project).count("1 new note of a split isn't there") == 1


def test_text_that_is_in_none_of_the_new_notes_is_shown_as_gone(project: Repo) -> None:
    """
    Also when the new notes are as long as the old one. What only stands in another line, or under another kind of
    title, is still there.
    """
    gone = "Never print one on a Sunday."
    project.write("docs/shop.md", f"{BIG}\n{gone}\n\n{SMALL}")
    project.commit()
    there = start(project, SPLIT)
    labels = SMALL.replace("# labels", "## labels") + "\nSomething else that nobody said.\n"
    split(there, {PRICES: BIG.replace("here.\n", "here. "), LABELS: labels})
    said = compare(project, "--all")
    (worse,) = [line for line in said.splitlines() if line.startswith("Not better: ")]
    assert "6 words of what was split are in none of the new notes." in worse
    assert f"In none of the new notes of docs/shop.md:\n  - {gone.rstrip('.')}\n\n" in said
    assert "6 words of what was split are in none of the new notes." in compare(project)
    assert "in none of the new notes" in read_result(project)


def test_a_word_with_its_accent_written_in_another_way_is_not_gone(project: Repo) -> None:
    project.write("docs/shop.md", f"{BIG}\nThe cafe\u0301 opens.\n\n{SMALL}")
    project.commit()
    there = start(project, SPLIT)
    split(there, {PRICES: f"{BIG}\nThe caf\u00e9 opens.\n", LABELS: SMALL})
    assert "none of the new notes" not in compare(project, "--all")


def test_an_old_title_that_no_new_note_has_is_shown_but_is_nothing_worse(project: Repo) -> None:
    """
    Each new note has a title of its own, so that is how nearly every split goes.
    """
    project.write("docs/shop.md", f"# All about our shop\n\n{BIG}\n{SMALL}")
    project.commit()
    there = start(project, SPLIT)
    split(there, {PRICES: BIG, LABELS: SMALL})
    said = compare(project, "--all")
    assert "In none of the new notes of docs/shop.md:\n  - All about our shop\n\n" in said
    assert "of what was split" not in said
    assert "of what was split" not in read_result(project)


def test_with_all_text_in_the_new_notes_nothing_is_said_to_be_gone(project: Repo) -> None:
    there = start(project, SPLIT)
    split(there, {PRICES: BIG, LABELS: SMALL})
    assert "none of the new notes" not in compare(project, "--all")


def test_after_the_split_is_left_out_the_old_note_is_there_and_none_of_the_new_ones(project: Repo) -> None:
    there = start(project, SPLIT, {"note": "README.md", "do": "fix"})
    split(there, {PRICES: BIG})
    there.write("README.md", "# The bakery\n")
    commit(there, "2: Name it")
    assert "1 split" in compare(project)
    done = project.keeper("try-out", "keep", "--apply", "--except", "1")
    assert (done.returncode, done.stderr) == (0, "")
    said = compare(project, "--all")
    assert {row.split(" | ")[0] for row in read_rows(said)[:2]} == {"| AGENTS.md", "| README.md"}
    assert not [word for word in ("split", PRICES, LABELS) if word in said]
    assert (there.path / "docs/shop.md").read_text(encoding="utf-8") == BIG + "\n" + SMALL
    assert not (there.path / PRICES).exists()


def test_a_split_that_is_still_open_is_not_shown_as_done(project: Repo) -> None:
    there = start(project, {"note": "README.md", "do": "fix"}, SPLIT)
    there.write("README.md", "# The bakery\n")
    commit(there, "1: Name it")
    assert "split" not in compare(project, "--all")


def test_a_new_note_can_have_the_path_of_the_old_one(project: Repo) -> None:
    there = start(project, {**SPLIT, "to": ["docs/shop.md", "docs/labels.md"]})
    there.write("docs/shop.md", BIG)
    there.write("docs/labels.md", SMALL)
    commit(there, "1: Split the note about the shop")
    said = compare(project, "--all")
    assert read_rows(said)[:3] == [
        "| docs/shop.md | split into 2 notes | 844 | 844 |",
        "| docs/shop.md | keeps a part of its text |  | 702 |",
        "| docs/labels.md | split off from docs/shop.md |  | 142 |",
    ]


def test_a_path_that_the_split_did_not_write_yet_is_no_new_note(project: Repo) -> None:
    there = start(project, {**SPLIT, "to": ["docs/shop.md", "docs/labels.md"]})
    there.write("docs/labels.md", SMALL)
    commit(there, "1: The labels")
    said = compare(project, "--all")
    assert "1 note of a split is still as it was, so it isn't done: docs/shop.md." in said
    assert read_rows(said)[:3] == [
        "| docs/shop.md | split into 1 of 2 notes | 844 | 142 |",
        "| docs/shop.md | still as it was |  |  |",
        "| docs/labels.md | split off from docs/shop.md |  | 142 |",
    ]
    assert "in none of the new notes" not in said


def test_another_note_that_waits_to_be_moved_is_not_shown_as_gone_or_split_off(project: Repo) -> None:
    move: dict[str, object] = {"note": "docs/how.md", "do": "move", "to": "docs/ovens.md"}
    there = start(project, {**SPLIT, "to": ["docs/how.md", "docs/labels.md"]}, move)
    split(there, {"docs/labels.md": SMALL})
    said = compare(project, "--all")
    assert "1 note of a split is still as it was, so it isn't done: docs/how.md." in said
    assert (
        "\n  - Rule 99 about prices is useful here\n" in said.partition("In none of the new notes of docs/shop.md:")[2]
    )
    assert "| docs/how.md | still as it was |  |  |" in said
    assert "gone" not in said
    (row,) = [line for line in project.keeper("try-out", "result").stdout.splitlines() if " how.md " in line]
    assert "split off" not in row


def test_an_old_note_that_is_still_there_beside_its_new_ones_is_named(project: Repo) -> None:
    there = start(project, SPLIT)
    there.write(PRICES, BIG)
    there.write(LABELS, SMALL)
    commit(there, "1: Split the note about the shop")
    said = compare(project, "--all")
    assert "1 note of a split is still as it was, so it isn't done: docs/shop.md." in said
    assert read_rows(said)[0] == "| docs/shop.md | split into 2 notes, and still there itself | 844 | 844 |"


def test_notes_that_moved_were_joined_or_removed_are_shown_as_without_a_split(project: Repo) -> None:
    """
    Also when a new note takes the place of one of them.
    """
    for name in ("labour", "ways", "old"):
        project.write(f"docs/{name}.md", write_part(name, 30))
    project.write("README.md", "# Bakery\n\nSee docs/labour.md, docs/ways.md and docs/old.md.\n")
    project.commit()
    there = start(
        project,
        {"note": "docs/how.md", "do": "move", "to": "docs/ovens.md"},
        {"note": "docs/labour.md", "do": "join", "to": "docs/ways.md"},
        {"note": "docs/old.md", "do": "remove", "why": "finished"},
        {**SPLIT, "to": ["docs/how.md", "docs/labels.md"]},
    )
    there.git("mv", "docs/how.md", "docs/ovens.md")
    commit(there, "1: Name the note after what is in it")
    there.git("rm", "-q", "docs/labour.md")
    there.write("docs/ways.md", write_part("ways", 30) + write_part("labour", 30))
    commit(there, "2: Join two notes")
    there.git("rm", "-q", "docs/old.md")
    commit(there, "3: Remove what is finished")
    split(there, {"docs/how.md": BIG, "docs/labels.md": SMALL}, "4: Split the note about the shop")
    rows = read_rows(compare(project, "--all"))
    assert rows[:7] == [
        "| docs/shop.md | split into 2 notes | 844 | 844 |",
        "| docs/how.md | split off from docs/shop.md |  | 702 |",
        "| docs/labels.md | split off from docs/shop.md |  | 142 |",
        "| docs/labour.md | gone | 212 |  |",
        "| docs/old.md | gone | 212 |  |",
        "| docs/ways.md | longer | 212 | 424 |",
        "| AGENTS.md | longer | 7 | 25 |",
    ]
    assert rows[7] == "| docs/ovens.md | moved from docs/how.md | 212 | 212 |"


def test_without_its_plan_a_try_out_can_still_be_compared(project: Repo) -> None:
    there = start(project, SPLIT)
    split(there, {PRICES: BIG, LABELS: SMALL})
    (plan,) = there.path.rglob("plan.json")
    for text in ("{", '{"notes": [{"note": "docs/shop.md", "do": "split", "to": 3}]}'):
        plan.write_text(text, encoding="utf-8")
        assert f"| {PRICES} | moved from docs/shop.md, shortened | 844 | 702 |" in compare(project, "--all")


def test_an_accent_that_the_plan_writes_in_another_way_is_the_same_note(project: Repo) -> None:
    there = start(project, {**SPLIT, "to": ["docs/shop/cafe\u0301.md", LABELS]})
    split(there, {"docs/shop/caf\u00e9.md": BIG, LABELS: SMALL})
    assert "split into 2 notes" in compare(project)


def test_the_short_form_of_a_large_split_fits_on_one_screen(project: Repo) -> None:
    long = "docs/shop/" + "a-very-long-name-for-a-folder/" * 3
    names = [f"{long}{name}.md" for name in ("README", *"abcdefgh")]
    there = start(project, {**SPLIT, "to": names})
    split(there, {name: write_part(name[-4:], 20) for name in names[:5]})
    said = compare(project)
    assert sum(len(line) // 80 + 1 for line in said.splitlines()) <= 24
    assert "| docs/shop.md | split into 5 of 9 notes | 844 | 710 |" in said
    assert said.splitlines()[-1].endswith("compare --all")


def test_the_result_shows_the_old_note_before_and_its_new_notes_after(project: Repo) -> None:
    there = start(project, {**SPLIT, "to": ["docs/shop.md", "docs/labels.md"]}, {"note": "docs/how.md", "do": "fix"})
    there.write("docs/shop.md", BIG)
    there.write("docs/labels.md", SMALL)
    commit(there, "1: Split the note about the shop")
    rows = [line.strip("║").split(" │ ") for line in project.keeper("try-out", "result").stdout.splitlines()]
    left, right = ([" ".join(row[half].split()) for row in rows if len(row) == 2] for half in (0, 1))
    assert "└── shop.md 844" in left
    assert "├── labels.md 142 split off" in right
    assert "└── shop.md 702 split" in right
    assert "labels.md" not in " ".join(left)
