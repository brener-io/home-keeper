"""
The files of one commit as Git holds them, without a folder on disk.
"""

from __future__ import annotations

import posixpath
from pathlib import Path

from keeper.git import Notes, git, read_blobs, split_names
from keeper.paths import is_note
from keeper.reading_map import Note

LINK = "120000"  # how Git marks a symbolic link, of which it holds only the path in it
MOST_LINKS = 40  # after each other, so that a ring of them ends


class CommitFiles:
    """
    Names count to the letter here, as they do in Git and on most servers. So the answer is the same on every computer,
    also where the disk takes docs/Plan.md for docs/plan.md.
    """

    def __init__(self, root: Path, commit: str) -> None:
        self.root = root
        self.ids: dict[str, str] = {}  # of every file, by its path
        self.links: set[str] = set()
        for line in split_names(git(root, "ls-tree", "-r", "-z", "--full-tree", commit)):
            about, _, path = line.partition("\t")
            mode, kind, blob = about.split()
            if kind == "blob":  # and not a submodule, whose files are in another project
                self.ids[path] = blob
                if mode == LINK:
                    self.links.add(path)
        self.texts: Notes = {}
        self.read([path for path in self.ids if is_note(path) or path in self.links])

    @property
    def notes(self) -> Notes:
        return {path: text for path, text in self.texts.items() if is_note(path)}

    def read(self, paths: list[str]) -> None:
        blobs = read_blobs(self.root, sorted({self.ids[path] for path in paths}), "")
        self.texts.update({path: blobs[self.ids[path]] for path in paths})

    def find_file(self, path: str) -> str | None:
        """
        The file that a path leads to, also through a link to a file or to a folder.
        """
        path = posixpath.normpath(path)
        for _ in range(MOST_LINKS):
            steps = path.split("/")
            starts = ("/".join(steps[:end]) for end in range(1, len(steps) + 1))
            link = next((start for start in starts if start in self.links), None)
            if not link:
                return path if path in self.ids else None
            rest = path[len(link) :].lstrip("/")
            path = posixpath.normpath(posixpath.join(posixpath.dirname(link), self.texts[link], rest))
        return None

    def open_new(self, paths: list[str], seen: set[str]) -> Note | None:
        """
        What reading_map.open_new does on disk.
        """
        for path in filter(None, map(self.find_file, paths)):
            if path in seen:
                return None
            if path not in self.texts:
                self.read([path])
            text = self.texts[path]
            if "\0" in text[:8000] or text.startswith("%PDF-"):
                continue
            seen.add(path)
            return Note(path, text.removeprefix("\ufeff"))
        return None
