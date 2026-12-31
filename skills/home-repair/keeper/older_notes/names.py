"""
Finds the lines in files that aren't notes, such as a script, where a note is named that goes.
"""

from __future__ import annotations

import posixpath
import re
from collections.abc import Collection
from pathlib import Path

from keeper.errors import SetupError
from keeper.git import git, split_names
from keeper.settings import HOME


def find_lines_that_name(root: Path, going: Collection[str], notes: Collection[str]) -> list[str]:
    """
    A note counts as named by its whole path, or by the way to it from the folder of the file.
    """
    if not going:
        return []
    names = [part for path in sorted(going) for part in ("-e", posixpath.basename(path))]
    try:
        found = git(root, "grep", "-lzIF", "--untracked", *names, "--", f":(exclude){HOME}")
    except SetupError:  # which is also what Git says when no file has it
        return []
    lines = []
    for file in sorted(set(split_names(found)) - set(notes)):
        text = (root / file).read_bytes().decode(errors="replace")
        patterns = [(path, name_from(file, path)) for path in sorted(going)]
        for number, line in enumerate(text.split("\n"), start=1):
            lines += [f"{file}, line {number}: {path}" for path, pattern in patterns if pattern.search(line)]
    return lines


def name_from(file: str, path: str) -> re.Pattern[str]:
    near = posixpath.relpath(path, posixpath.dirname(file) or ".")
    return re.compile(rf"(?:(?<![\w.-]){re.escape(path)}|(?<![\w./-])(?:\./)?{re.escape(near)})(?![\w-]|\.\w)")
