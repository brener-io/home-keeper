"""
Which file of the project somebody means.
"""

from __future__ import annotations

import posixpath
import unicodedata
from pathlib import Path

from keeper.files import read_stamp
from keeper.git import git, split_names
from keeper.wording import AROUND_A_YES, QUOTES


def find_file(root: Path, said: str) -> str:
    """
    Nothing when it isn't a file of this project.
    """
    for one in (said.strip(QUOTES), said.strip(QUOTES).rstrip(AROUND_A_YES)):
        path = posixpath.normpath(unicodedata.normalize("NFC", one))
        if path != "." and not path.startswith(("/", "../")) and read_stamp(root / path):
            listing = ("ls-files", "-z", "--cached", "--others", "--", path)
            if path in split_names(git(root, "--literal-pathspecs", *listing)):
                return path
    return ""
