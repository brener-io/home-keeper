"""
The files of one commit as Git holds them, without a folder on disk.
"""

from __future__ import annotations

import posixpath
from functools import cached_property
from pathlib import Path
from typing import Any

from keeper.files import holds_no_text
from keeper.git import A_LINK, Notes, git, read_contents, split_names
from keeper.note_files.reading_map import Note
from keeper.note_files.rules import without_ignored
from keeper.paths import is_note
from keeper.wording import count_note

MOST_LINKS = 40  # after each other, so that a ring of them ends


class CommitFiles:
    """
    Names count to the letter here, as they do in Git and on most servers. So the answer is the same on every computer,
    also where the disk takes docs/Plan.md for docs/plan.md.
    """

    def __init__(self, root: Path, commit: str) -> None:
        self.root = root
        self.commit = commit
        self.ids: dict[str, str] = {}  # of every file, by its path
        self.modes: dict[str, str] = {}  # Git's word for what kind of file it is
        self.submodules: set[str] = set()  # their folders. The files in them are in another project
        links = []
        for line in split_names(git(root, "ls-tree", "-r", "-z", "--full-tree", commit)):
            about, _, path = line.partition("\t")
            mode, kind, blob = about.split()
            if kind != "blob":
                self.submodules.add(path)
                continue
            self.ids[path], self.modes[path] = blob, mode
            if mode == A_LINK:
                links.append(path)
        self.contents: dict[str, bytes] = {}
        self.read([*filter(is_note, self.ids), *links])
        self.links = {path: self.contents[path].decode(errors="surrogateescape") for path in links}

    @cached_property
    def notes(self) -> Notes:
        """
        As the rules look at them: of a link only the path in it.
        """
        return {path: self.read_text(path) for path in self.ids if is_note(path)}

    @cached_property
    def own_notes(self) -> Notes:
        """
        Without the links, which are only another name for a note.
        """
        return {path: text for path, text in self.notes.items() if path not in self.links}

    def count_notes(self, config: dict[str, Any]) -> dict[str, int | None]:
        """
        The words of each note that the settings don't leave alone. A link has none of its own.
        """
        return {
            path: None if path in self.links else count_note(text)
            for path, text in without_ignored(self.notes, config).items()
        }

    def read(self, paths: list[str]) -> None:
        contents = read_contents(self.root, sorted({self.ids[path] for path in paths}), "")
        self.contents.update({path: contents[self.ids[path]] for path in paths})

    def read_content(self, path: str) -> bytes:
        if path not in self.contents:
            self.read([path])
        return self.contents[path]

    def read_text(self, path: str) -> str:
        return self.read_content(path).decode(errors="replace")

    def find_file(self, path: str) -> str | None:
        """
        The file that a path leads to, also through a link to a file or to a folder.
        """
        place = self.follow_links(path)
        return place if place in self.ids and place not in self.links else None

    def follow_links(self, path: str) -> str:
        """
        Where a path ends, whether something is there or not. In a ring of links that is one of them.
        """
        path = posixpath.normpath(path)
        for _ in range(MOST_LINKS):
            link = next((start for start in find_starts(path) if start in self.links), None)
            if not link:
                break
            rest = path[len(link) :].lstrip("/")
            path = posixpath.normpath(posixpath.join(posixpath.dirname(link), self.links[link], rest))
        return path

    def leads_out(self, path: str) -> bool:
        """
        To where this commit has no files: through a link to outside the project, or into a submodule.
        """
        place = self.follow_links(path)
        is_out = not is_inside(place) or not self.submodules.isdisjoint(find_starts(place))
        return is_out and is_inside(posixpath.normpath(path))

    def is_outside(self, path: str) -> bool:
        """
        Whether a link leads to a file on this computer that is not in the project.
        """
        place = self.follow_links(path)
        return not is_inside(place) and (self.root / place).is_file()

    def open_new(self, paths: list[str], seen: set[str]) -> Note | None:
        """
        What reading_map.open_new does on disk. One that leads out comes back under its own name and without words.
        """
        for path in paths:
            leads_out = self.leads_out(path)
            name = posixpath.normpath(path) if leads_out else self.find_file(path)
            if not name:
                continue
            if name in seen:
                return None
            content = b"" if leads_out else self.read_content(name)
            if holds_no_text(content):
                continue
            seen.add(name)
            # On disk, Python makes one letter of the two at the end of a line from Windows.
            text = content.decode("utf-8-sig", errors="replace").replace("\r\n", "\n").replace("\r", "\n")
            return Note(name, text)
        return None


def find_starts(path: str) -> list[str]:
    """
    Each folder that it goes through, and the path itself.
    """
    steps = path.split("/")
    return ["/".join(steps[:end]) for end in range(1, len(steps) + 1)]


def is_inside(path: str) -> bool:
    return path.split("/", maxsplit=1)[0] not in ("", "..")
