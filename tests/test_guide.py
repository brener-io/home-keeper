"""
The front page and the guide behind it, read the way a visitor would click through them.
"""

from __future__ import annotations

import re
from collections.abc import Iterator
from pathlib import Path
from urllib.parse import unquote

import pytest
from conftest import ROOT

FRONT_PAGE = ROOT / "README.md"
GUIDE = ROOT / "docs/guide"
PAGES = [FRONT_PAGE, *sorted(GUIDE.rglob("*.md"))]
CODE = re.compile(r"^ *(`{3,}|~{3,}).*?^ *\1|(?<!`)(`+)(?!`)[^\n]+?(?<!`)\2(?!`)", re.DOTALL | re.MULTILINE)
LINK = re.compile(r"\]\(<?([^)\s>]+)|(?:href|src|srcset)=\"([^\"\s]+)")


def find_links(page: Path) -> list[str]:
    """
    Where each link and picture leads, without those to other sites and those inside code.
    """
    text = CODE.sub("`code`", page.read_text(encoding="utf-8"))
    return [link for pair in LINK.findall(text) if (link := "".join(pair)) and not re.match(r"[a-z]+:", link)]


def find_place(page: Path, link: str) -> Path:
    path = unquote(link.split("#", maxsplit=1)[0])
    return (page.parent / path).resolve() if path else page


def find_headings(page: Path) -> set[str]:
    """
    Each heading as GitHub writes it at the end of a link. The second one with the same words gets -1.
    """
    without_blocks = re.sub(r"^ *(`{3,}|~{3,}).*?^ *\1", "", page.read_text(encoding="utf-8"), flags=re.DOTALL | re.M)
    names: list[str] = []
    for heading in re.findall(r"^#+ +(.+?) *$", without_blocks, re.MULTILINE):
        words = re.sub(r"\]\([^)]*\)", "", heading).lower()
        name = re.sub(r"[^\w\- ]", "", words).replace(" ", "-")
        names.append(f"{name}-{names.count(name)}" if name in names else name)
    return set(names)


def walk_from(page: Path) -> Iterator[Path]:
    seen: set[Path] = set()
    waiting = [page]
    while waiting:
        here = waiting.pop()
        if here not in seen and here in PAGES:
            seen.add(here)
            yield here
            waiting += [find_place(here, link) for link in find_links(here)]


@pytest.mark.parametrize("page", PAGES, ids=lambda page: page.relative_to(ROOT).as_posix())
def test_every_link_leads_to_a_page_and_a_heading_that_exist(page: Path) -> None:
    broken = []
    for link in find_links(page):
        place = find_place(page, link)
        _, _, heading = link.partition("#")
        if not place.exists() or (heading and heading not in find_headings(place)):
            broken.append(link)
    assert broken == []


def test_every_page_of_the_guide_can_be_reached_from_the_front_page() -> None:
    assert GUIDE.is_dir()
    assert sorted(set(PAGES) - set(walk_from(FRONT_PAGE))) == []
