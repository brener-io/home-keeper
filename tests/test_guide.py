"""
The front page and the guide behind it, read the way a visitor would click through them.
"""

from __future__ import annotations

import re
from collections import Counter
from collections.abc import Iterator
from pathlib import Path

import pytest
from conftest import ROOT, Repo

FRONT_PAGE = ROOT / "README.md"
GUIDE = ROOT / "docs/guide"
FIRST_LOOK = GUIDE / "first-look.md"
BARS = "█▏▎▍▌▋▊▉"
PAGES = [FRONT_PAGE, *sorted(GUIDE.rglob("*.md"))]
BLOCK = re.compile(r"^ *```.*?^ *```", re.DOTALL | re.MULTILINE)
# No page has a link or a picture in HTML now. It is here because one that isn't seen is never reported.
LINK = re.compile(r"\]\(([^)\s]+)|(?:href|src)=\"([^\"\s]+)")


def find_links(page: Path) -> list[str]:
    """
    Where each link and picture leads, without those to other sites and those in a block of code.
    """
    text = BLOCK.sub("", page.read_text(encoding="utf-8"))
    return [link for pair in LINK.findall(text) if (link := "".join(pair)) and not re.match(r"[a-z]+:", link)]


def find_place(page: Path, link: str) -> Path:
    path, _, _ = link.partition("#")
    return (page.parent / path).resolve() if path else page


def find_headings(page: Path) -> set[str]:
    """
    Each heading as GitHub writes it at the end of a link. After the first with the same words come -1, -2 and so on.
    """
    text = BLOCK.sub("", page.read_text(encoding="utf-8"))
    seen: Counter[str] = Counter()
    names: set[str] = set()
    for heading in re.findall(r"^#+ +(.+?) *$", text, re.MULTILINE):
        name = re.sub(r"[^\w\- ]", "", heading.lower()).replace(" ", "-")
        names.add(f"{name}-{seen[name]}" if seen[name] else name)
        seen[name] += 1
    return names


def find_broken_links(page: Path) -> list[str]:
    broken = []
    for link in find_links(page):
        place = find_place(page, link)
        _, _, heading = link.partition("#")
        if not place.exists() or (heading and heading not in find_headings(place)):
            broken.append(link)
    return broken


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
    assert find_broken_links(page) == []


def test_each_of_three_headings_with_the_same_words_has_a_link_of_its_own(tmp_path: Path) -> None:
    page = tmp_path / "page.md"
    links = "[1](#what-it-costs) [2](#what-it-costs-1) [3](#what-it-costs-2) [4](#what-it-costs-3)"
    page.write_text("## What it costs\n\n" * 3 + links, encoding="utf-8")
    assert find_broken_links(page) == ["#what-it-costs-3"]


def test_every_page_of_the_guide_can_be_reached_from_the_front_page() -> None:
    assert GUIDE.is_dir()
    assert sorted(set(PAGES) - set(walk_from(FRONT_PAGE))) == []


def read_blocks(page: Path, kind: str) -> list[str]:
    """
    The blocks of code of one kind, such as sh, without the lines around them.
    """
    return re.findall(rf"^```{kind}\n(.*?)^```", page.read_text(encoding="utf-8"), re.DOTALL | re.MULTILINE)


def test_the_first_text_to_paste_on_the_front_page_is_the_one_of_the_first_look() -> None:
    assert read_blocks(FRONT_PAGE, "text")[0] == read_blocks(FIRST_LOOK, "text")[0]


def read_project(folder: Path) -> dict[str, tuple[bytes, int]]:
    """
    Each file with what is in it and when it was written, those of Git too.
    """
    files = [path for path in folder.rglob("*") if path.is_file()]
    return {str(path.relative_to(folder)): (path.read_bytes(), path.stat().st_mtime_ns) for path in files}


def read_screen() -> list[str]:
    (screen,) = [block for block in read_blocks(FIRST_LOOK, "text") if "FIRST LOOK" in block]
    return screen.splitlines()


def find_crooked(screen: list[str]) -> list[str]:
    """
    The lines where a branch of the tree, a number of words or a bar isn't right below those of the other lines.
    """
    middle = next(line.index("AFTER") for line in screen if line.startswith("NOW"))
    tree = [line for line in screen if "──" in line]
    places = {}
    for line in tree:
        left, right = re.search(f"[{BARS}]", line[:middle]), re.search(f"[{BARS}]", line[middle:])
        branches = {spot.start() % 4 for spot in re.finditer("[├└│]", line)}
        places[line] = (branches, left and left.start(), right and right.start())
    usual = [Counter(place[side] for place in places.values() if place[side]).most_common(1)[0][0] for side in (1, 2)]
    straight = ({middle % 4}, *usual)
    return [
        line
        for line, (branches, left, right) in places.items()
        if branches != straight[0] or left not in (None, straight[1]) or right not in (None, straight[2])
    ]


def test_the_screen_of_the_first_look_is_narrow_and_shows_each_note_on_both_sides() -> None:
    lines = read_screen()
    assert {line: len(line) for line in lines if len(line) > 58} == {}
    middle = next(line.index("AFTER") for line in lines if line.startswith("NOW"))
    now, after = (
        {name.lower() for line in lines for name in re.findall(r"[\w-]+\.md|\d other notes", line[part])}
        for part in (slice(middle), slice(middle, None))
    )
    assert len(now) > 5
    assert now - after == set()


def test_each_line_of_the_screen_is_straight_and_one_step_off_is_seen() -> None:
    lines = read_screen()
    assert find_crooked(lines) == []
    middle = next(line.index("AFTER") for line in lines if line.startswith("NOW"))
    for number, line in enumerate(lines):
        for side in (0, middle):
            if "──" in line[side:]:
                off = f"{line[:side]} {line[side:]}"
                assert find_crooked([*lines[:number], off, *lines[number + 1 :]]) == [off]


def test_each_bar_of_the_screen_fits_its_number_with_four_blocks_for_the_longest_note() -> None:
    eighths = " ▏▎▍▌▋▊▉█"
    found = [re.search(rf"([\d,]+) ([{BARS}]+)", line) for line in read_screen()]
    bars = [(int(one[1].replace(",", "")), sum(eighths.index(part) for part in one[2])) for one in found if one]
    longest = max(words for words, _ in bars)
    assert (longest, 4 * 8) in bars
    assert [(words, bar) for words, bar in bars if abs(bar - words / longest * 32) > 0.5] == []


@pytest.mark.parametrize("in_git", [True, False], ids=["in Git", "without Git"])
def test_the_commands_of_the_first_look_show_the_longest_note_first_and_change_nothing(
    bare_repo: Repo, tmp_path: Path, in_git: bool
) -> None:
    project = bare_repo if in_git else bare_repo.at(tmp_path / "loose")
    project.write("AGENTS.md", "rule " * 30)
    project.write("docs/opening hours.md", "open " * 200)
    if in_git:
        project.commit()
    project.write("not saved yet.mdx", "idea " * 400)
    project.write("bakery.py", "loaf " * 900)
    before = read_project(project.path)
    commands = [line for line in read_blocks(FIRST_LOOK, "sh") if in_git or not line.startswith("git ")]
    assert commands
    for command in commands:
        done = project.run_line(command)
        assert done.returncode == 0, done.stderr
        total, *notes = [line.split(maxsplit=1) for line in done.stdout.splitlines()]
        assert total == ["630", "total"]
        assert [(words, Path(name).name) for words, name in notes] == [
            ("400", "not saved yet.mdx"),
            ("200", "opening hours.md"),
            ("30", "AGENTS.md"),
        ]
    assert read_project(project.path) == before
