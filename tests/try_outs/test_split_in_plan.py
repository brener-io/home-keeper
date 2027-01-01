"""
A note that is split into several, in the plan of a try-out: how it is drawn, when it is refused, and that it counts as
one number.
"""

from __future__ import annotations

import json
from pathlib import Path

import pytest
from conftest import Repo
from programs import NEEDS_LINKS
from with_try_outs import commit, find_folder, read

NEW = ["docs/shop/prices.md", "docs/shop/labels.md"]
SPLIT: dict[str, object] = {"note": "docs/shop.md", "do": "split", "to": NEW}
FIX: dict[str, object] = {"note": "README.md", "do": "fix"}
FIVE = [f"docs/shop/{name}.md" for name in ("prices", "labels", "orders", "ovens", "holidays")]


@pytest.fixture
def project(bare_repo: Repo) -> Repo:
    """
    With one note about many things, and nothing that breaks a rule.
    """
    bare_repo.write("AGENTS.md", "# Rules\n\nSee README.md, docs/shop.md and docs/how.md.\n")
    bare_repo.write("README.md", "# Bakery\n")
    bare_repo.write("docs/shop.md", "word " * 1200)
    bare_repo.write("docs/how.md", "how " * 100)
    bare_repo.commit()
    return bare_repo


LONG = "docs/shop/what-we-decided-about-the-ovens-in-march.md"


def split(*to: str) -> dict[str, object]:
    return {**SPLIT, "to": [*to]}


def write_plan(repo: Repo, steps: list[dict[str, object]]) -> Path:
    file = repo.path.parent / "plan.json"
    file.write_text(json.dumps({"notes": steps}), encoding="utf-8")
    return file


def draw(repo: Repo, *steps: dict[str, object], columns: int = 80) -> list[str]:
    """
    Each line of the two halves, without the border around it.
    """
    done = repo.keeper("try-out", "plan", str(write_plan(repo, [*steps])), env={"COLUMNS": str(columns)})
    assert (done.returncode, done.stderr) == (0, "")
    return [line.strip("║") for line in done.stdout.splitlines()]


def read_right(drawn: list[str]) -> str:
    """
    The right half as one line, because a row can go on below itself.
    """
    return " ".join(" ".join(line.rpartition(" │ ")[2] for line in drawn if " │ " in line).split())


def refuse(repo: Repo, *steps: dict[str, object]) -> list[str]:
    """
    The reasons, each without the dash before it.
    """
    done = repo.keeper("try-out", "plan", str(write_plan(repo, [*steps])))
    assert (done.returncode, done.stdout) == (2, "")
    first, *reasons = done.stderr.splitlines()
    assert first == "home-keeper: this plan doesn't fit the notes, so nothing was drawn:"
    return [reason.removeprefix("  - ") for reason in reasons]


def test_a_split_is_one_numbered_row_that_names_every_new_note(project: Repo) -> None:
    drawn = draw(project, FIX, split("docs/shop/README.md", *FIVE), {"note": "docs/how.md", "do": "fix"})
    (row,) = [line for line in drawn if "shop.md" in line]
    assert "1,200 words │ 2  split into 6 notes in" in row
    assert (
        "2 split into 6 notes in docs/shop/: README.md, prices.md, labels.md, orders.md, ovens.md and holidays.md "
    ) in read_right(drawn)
    assert "3  small corrections" in "\n".join(drawn)


@pytest.mark.parametrize("columns", [40, 80])
def test_a_long_name_of_a_new_note_is_there_as_a_whole(project: Repo, columns: int) -> None:
    """
    Two can have the same start and end, and the person says yes to these names.
    """
    drawn = draw(project, split(NEW[0], LONG), columns=columns)
    assert len({len(line) for line in drawn if line.endswith(" ")}) == 1
    assert Path(LONG).name in "".join(" ".join(drawn).replace("│", " ").split())


@pytest.mark.parametrize(
    ("steps", "reasons"),
    [
        ([split(NEW[0])], ["step 1, docs/shop.md, is split into 1 note, and that takes two or more"]),
        ([{**SPLIT, "to": NEW[0]}], ["step 1, docs/shop.md, is split into 1 note, and that takes two or more"]),
        ([split("docs/prices.md", "docs/how.md")], ["docs/how.md would be there twice"]),
        ([split(NEW[0], NEW[0])], [f"{NEW[0]} would be there twice"]),
        ([SPLIT, {"note": NEW[1], "do": "add"}], [f"{NEW[1]} would be there twice"]),
        ([SPLIT, {"note": "docs/how.md", "do": "move", "to": NEW[1]}], [f"{NEW[1]} would be there twice"]),
        (
            [SPLIT, {"note": "docs/how.md", "do": "split", "to": NEW}],
            [f"{NEW[1]} would be there twice", f"{NEW[0]} would be there twice"],
        ),
        (
            [split("docs/shop/Prices.md", NEW[0])],
            [f"docs/shop/Prices.md and {NEW[0]} differ only in capitals, and on many computers that is one file"],
        ),
        (
            [split("docs/prices.md", "docs/How.md")],
            ["docs/How.md and docs/how.md differ only in capitals, and on many computers that is one file"],
        ),
        ([split(NEW[0], "docs/labels.md")], ["docs/shop.md is split into notes that aren't all in one folder"]),
        ([split(NEW[0], "docs/shop/a/b.md")], ["docs/shop.md is split into notes that aren't all in one folder"]),
        ([split(*FIVE)], ["docs/shop.md is split into five notes or more, without a README.md among them"]),
        (
            [SPLIT, {"note": "docs/how.md", "do": "join", "to": "docs/shop.md"}],
            ["docs/how.md goes into docs/shop.md, which isn't there after this plan"],
        ),
        (
            [{"note": "docs/shop.md", "do": "split"}],
            ['step 1, docs/shop.md, is to "split": beside that it needs to, and can have to'],
        ),
    ],
)
def test_a_split_that_does_not_fit_is_refused_with_the_reason(
    project: Repo, steps: list[dict[str, object]], reasons: list[str]
) -> None:
    assert refuse(project, *steps) == reasons


MOVE: dict[str, object] = {"note": "docs/how.md", "do": "move"}
ACCENT, SAME_ACCENT = "caf\u00e9", "cafe\u0301"  # one letter, and a letter with its accent after it
ONE_FOLDER = "and on many computers that is one folder"


@pytest.mark.parametrize(
    ("steps", "reasons"),
    [
        (
            [split("docs/how.md/a.md", "docs/how.md/b.md")],
            [f"docs/how.md/{name}.md can't be made, because docs/how.md is a file and no folder" for name in "ab"],
        ),
        (
            [split("docs/shop.md/a.md", "docs/shop.md/b.md")],
            [f"docs/shop.md/{name}.md can't be made, because docs/shop.md is a file and no folder" for name in "ab"],
        ),
        (
            [split("docs/a.md", "docs/b.md"), {**MOVE, "to": "docs/a.md/how.md"}],
            ["docs/a.md/how.md can't be made, because docs/a.md is a file and no folder"],
        ),
        (
            [split("docs/a.md", "docs/Labels.md"), {**MOVE, "to": "docs/labels.md/how.md"}],
            ["docs/labels.md/how.md can't be made, because docs/Labels.md is a file and no folder"],
        ),
        (
            [{**MOVE, "to": "README.md/how.md"}],
            ["README.md/how.md can't be made, because README.md is a file and no folder"],
        ),
        ([{**MOVE, "to": "old.md"}], ["old.md can't be made, because that is a folder"]),
        (
            [split(f"docs/{ACCENT}.md", f"docs/{SAME_ACCENT}.md")],
            [
                f"docs/{SAME_ACCENT}.md and docs/{ACCENT}.md differ only in how an accent is written, and on many "
                "computers that is one file"
            ],
        ),
        (
            [split("Docs/prices.md", "Docs/labels.md")],
            [f"Docs/ and docs/ differ only in capitals, {ONE_FOLDER}"],
        ),
        ([{**MOVE, "to": "OLD.md/how.md"}], [f"OLD.md/ and old.md/ differ only in capitals, {ONE_FOLDER}"]),
        (
            [split(f"{SAME_ACCENT}/prices.md", f"{SAME_ACCENT}/labels.md")],
            [f"{SAME_ACCENT}/ and {ACCENT}/ differ only in how an accent is written, {ONE_FOLDER}"],
        ),
        (
            [split("private/prices.md", "private/labels.md")],
            [
                f"Git ignores private/{name}.md in this project, so it would never be committed"
                for name in ("labels", "prices")
            ],
        ),
        (
            [{**MOVE, "to": "private/how.md"}],
            ["Git ignores private/how.md in this project, so it would never be committed"],
        ),
        (
            [split(".home-keeper/prices.md", ".home-keeper/labels.md")],
            [
                f".home-keeper/{name}.md is in a folder that isn't for notes of this project"
                for name in ("labels", "prices")
            ],
        ),
        (
            [{**MOVE, "to": ".Home-Keeper/how.md"}],
            [".Home-Keeper/how.md is in a folder that isn't for notes of this project"],
        ),
        ([{**MOVE, "to": ".git/how.md"}], [".git/how.md is in a folder that isn't for notes of this project"]),
    ],
)
def test_a_place_where_no_note_can_be_made_is_refused_also_for_one_that_moves(
    project: Repo, steps: list[dict[str, object]], reasons: list[str]
) -> None:
    project.write(f"{ACCENT}/menu.txt", "Coffee\n")
    project.write("old.md/menu.txt", "Tea\n")
    project.write(".gitignore", "private/\n.home-keeper/work/\n")
    project.commit()
    assert refuse(project, *steps) == reasons


def test_a_folder_can_get_other_capitals_when_all_that_is_in_it_goes_there(project: Repo) -> None:
    project.write("Shop/prices.md", "# Prices\n")
    project.write("README.md", "See Shop/prices.md\n")
    project.commit()
    assert "1 move to shop/ " in read_right(
        draw(project, {"note": "Shop/prices.md", "do": "move", "to": "shop/prices.md"})
    )


def test_no_note_can_be_made_in_another_project(project: Repo) -> None:
    commit_there = read(project, "rev-parse", "HEAD")
    project.git("update-index", "--add", "--cacheinfo", f"160000,{commit_there},other")
    project.git("commit", "-q", "-m", "Add a submodule")
    assert refuse(project, {**MOVE, "to": "other/how.md"}) == [
        "other/how.md can't be made, because other is another project"
    ]


def test_a_note_in_a_folder_that_git_ignores_can_keep_its_path(project: Repo) -> None:
    project.write(".gitignore", "docs/\n")
    project.git("add", ".gitignore")
    project.git("commit", "-q", "-m", "Ignore the folder from now on")
    assert refuse(project, split("docs/shop.md", "docs/prices.md")) == [
        "Git ignores docs/prices.md in this project, so it would never be committed"
    ]


@pytest.mark.parametrize("do", [{"do": "remove"}, {"do": "move", "to": "docs/ways.md"}])
def test_a_new_note_can_take_the_place_of_one_that_goes_in_the_same_plan(project: Repo, do: dict[str, object]) -> None:
    drawn = draw(project, split(NEW[0].replace("shop/", ""), "docs/how.md"), {"note": "docs/how.md", **do})
    assert "1 split into 2 notes in docs/: prices.md and how.md " in read_right(drawn)


def test_five_notes_fit_beside_a_front_page_that_is_there_already(project: Repo) -> None:
    project.write("docs/shop/README.md", "# Shop\n")
    project.write("README.md", "See docs/shop/README.md\n")
    project.commit()
    assert "1 split into 5 notes in docs/shop/: " in read_right(draw(project, split(*FIVE)))
    remove: dict[str, object] = {"note": "docs/shop/README.md", "do": "remove"}
    assert "without a README.md" in "\n".join(refuse(project, split(*FIVE), remove))


@NEEDS_LINKS
def test_a_note_that_is_only_a_link_is_not_split(project: Repo) -> None:
    (project.path / "docs/shop.md").unlink()
    (project.path / "docs/shop.md").symlink_to("how.md")
    project.commit()
    assert refuse(project, SPLIT) == [
        "step 1, docs/shop.md, is only a link to another note, so it can't be split",
    ]


def test_all_reasons_come_at_once_with_those_of_other_steps(project: Repo) -> None:
    """
    Also what shows only beside the other steps, for a step that is wrong in another way too.
    """
    steps: list[dict[str, object]] = [
        {"note": "gone.md", "do": "split", "to": ["../away.md", "docs/how.md", *FIVE]},
        {"note": "docs/shop.md", "do": "split", "to": ["docs/shop.md"]},
        {"note": "README.md", "do": "shorten", "words": 900, "to": "docs/none.md"},
    ]
    assert refuse(project, *steps) == [
        "step 1, gone.md, isn't there",
        'step 1, gone.md, must have in "to" the whole path of a note, from the root of this project',
        "step 2, docs/shop.md, is split into 1 note, and that takes two or more",
        "step 3, README.md, has 2 words, so 900 isn't shorter",
        "docs/how.md would be there twice",
        "gone.md is split into notes that aren't all in one folder",
        "gone.md is split into five notes or more, without a README.md among them",
        "README.md goes into docs/none.md, which isn't there after this plan",
    ]


def test_a_note_to_add_that_is_there_already_has_one_reason(project: Repo) -> None:
    assert refuse(project, SPLIT, {"note": "docs/how.md", "do": "add"}) == [
        "step 2, docs/how.md, is there already, so it can't be added"
    ]


def test_another_step_can_put_a_part_of_its_note_into_a_new_one(project: Repo) -> None:
    drawn = draw(
        project,
        SPLIT,
        {"note": "docs/how.md", "do": "shorten", "words": 50, "to": NEW[0]},
        {"note": "README.md", "do": "join", "to": NEW[1]},
    )
    right = read_right(drawn)
    assert f"2 shorten to about 50 words, the rest to {NEW[0]} " in right
    assert f"3 join with {NEW[1]} " in right


# In a try-out


def test_a_split_counts_as_one_number_of_the_plan(project: Repo) -> None:
    done = project.keeper("try-out", "start", "--plan", str(write_plan(project, [FIX, SPLIT])))
    assert (done.returncode, done.stderr) == (0, "")
    there = project.at(find_folder(project))
    there.write("README.md", "# The bakery\n")
    commit(there, "1: Name it")
    said = project.keeper("try-out").stdout
    assert "1 of 2. Still open: 2. home-setup goes on with number 2." in said
    there.git("rm", "-q", "docs/shop.md")
    for path in NEW:
        there.write(path, "word " * 600)
    commit(there, "2: Split the note about the shop")
    assert project.keeper("try-out").stdout.startswith("How far it is: made, and you can choose.")


def test_a_try_out_does_not_start_with_a_split_that_does_not_fit(project: Repo) -> None:
    done = project.keeper("try-out", "start", "--plan", str(write_plan(project, [split(NEW[0])])))
    assert (done.returncode, done.stdout) == (2, "")
    assert "takes two or more" in done.stderr
