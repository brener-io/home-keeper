"""
The tests give the same result on every computer, whatever the person has set there and whoever runs them.
"""

from __future__ import annotations

from pathlib import Path

import pytest
from conftest import Repo


@pytest.mark.parametrize("place", ["HOME", "XDG_CONFIG_HOME"])
def test_a_throwaway_project_knows_nothing_that_the_person_set(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, place: str
) -> None:
    settings = tmp_path / "person" / ("" if place == "XDG_CONFIG_HOME" else ".config")
    (settings / "git").mkdir(parents=True)
    (settings / "git/ignore").write_text("*.md\n", encoding="utf-8")
    monkeypatch.setenv(place, str(tmp_path / "person"))
    monkeypatch.setenv("CLAUDECODE", "1")
    monkeypatch.setenv("CODEX_THREAD_ID", "s1")
    monkeypatch.setenv("CLAUDE_CONFIG_DIR", str(tmp_path / "person"))
    monkeypatch.setenv("DISABLE_COMPACT", "1")
    path = tmp_path / "repo"
    path.mkdir()
    repo = Repo(path)
    repo.git("init", "-q")
    repo.write("note.md", "# Note\n")
    assert repo.run("git", "status", "--porcelain").stdout == "?? note.md\n"
    assert not [name for name in repo.env if name.startswith(("CLAUDE", "CODEX", "DISABLE_"))]
    assert list(Path(repo.env["HOME"]).iterdir()) == []
