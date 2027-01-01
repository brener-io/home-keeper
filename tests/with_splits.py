"""
A project with one note about two things, and a try-out that splits it.
"""

from __future__ import annotations

import json
from typing import TYPE_CHECKING

from with_try_outs import commit, find_folder

if TYPE_CHECKING:  # so that conftest can import this file
    from conftest import Repo

PRICES, LABELS = "docs/shop/prices.md", "docs/shop/labels.md"


def write_part(about: str, lines: int) -> str:
    """
    Seven words in each line, and two in the title.
    """
    return f"# {about}\n\n" + "".join(f"Rule {number} about {about} is useful here.\n" for number in range(lines))


BIG, SMALL = write_part("prices", 100), write_part("labels", 20)
SPLIT: dict[str, object] = {"note": "docs/shop.md", "do": "split", "to": [PRICES, LABELS]}


def write_notes(repo: Repo) -> None:
    """
    Most of the one about two things is about the first.
    """
    repo.write("AGENTS.md", "# Rules\n\nSee README.md, docs/shop.md and docs/how.md.\n")
    repo.write("README.md", "# Bakery\n")
    repo.write("docs/shop.md", BIG + "\n" + SMALL)
    repo.write("docs/how.md", write_part("ovens", 30))
    repo.commit()


def start(project: Repo, *steps: dict[str, object]) -> Repo:
    """
    The separate folder of a try-out with this plan.
    """
    plan = project.path.parent / "plan.json"
    plan.write_text(json.dumps({"notes": [*steps]}), encoding="utf-8")
    done = project.keeper("try-out", "start", "--plan", str(plan))
    assert (done.returncode, done.stderr) == (0, "")
    return project.at(find_folder(project))


def split(there: Repo, notes: dict[str, str], message: str = "1: Split the note about the shop") -> None:
    there.git("rm", "-q", "docs/shop.md")
    for path, text in notes.items():
        there.write(path, text)
    commit(there, message)
