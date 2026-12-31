"""
Skills on a throwaway computer, as another version of home-keeper would bring them, and a session that starts there.
"""

from __future__ import annotations

import json
import shutil
import sys
from pathlib import Path

from before_the_split import COPY
from conftest import SCRIPT, Repo, start_apart
from newer import make_version, read_now

SILENT = {"agent": "", "person": ""}
IN_THE_PROJECT = ".agents/skills"


def switch(repo: Repo, *, on: bool) -> None:
    repo.configure(setup={"done": True, "renew_copy": on})


def put_skills(repo: Repo, version: int = 1012, folder: str | Path = IN_THE_PROJECT) -> Path:
    """
    The skill that has the script, as another version of the skills would bring it.
    """
    place = repo.path / folder / "home-repair"
    shutil.rmtree(place, ignore_errors=True)
    shutil.copytree(make_version(repo, version).parent, place)
    return place / SCRIPT.name


def start(repo: Repo, source: str = "startup", **more: object) -> dict[str, str]:
    """
    What the copy in the project answers when a session starts.
    """
    event = repo.describe("SessionStart", {"session_id": "a1", "source": source, **more})
    done = start_apart([sys.executable, COPY, "hook"], repo.path, repo.env, event)
    assert (done.returncode, done.stderr) == (0, "")
    answer = json.loads(done.stdout) if done.stdout else {}
    output = answer.get("hookSpecificOutput", {})
    return {"agent": output.get("additionalContext", ""), "person": answer.get("systemMessage", "")}


def read_version(repo: Repo) -> int:
    """
    Of every part of the copy.
    """
    (start_file,) = [
        line for line in (repo.path / COPY).read_text(encoding="utf-8").splitlines() if "VERSION =" in line
    ]
    version = int(start_file.split()[-1])
    modules = (repo.path / ".home-keeper/keeper").rglob("*.py")
    mark = f"# from version {version}\n".encode()
    assert version == read_now() or all(module.read_bytes().endswith(mark) for module in modules)
    return version


def check_nothing_happens(repo: Repo, source: str = "startup", **more: object) -> None:
    before = read_version(repo)
    assert start(repo, source, **more) == SILENT
    assert read_version(repo) == before


def install_in_claude(
    repo: Repo, *versions: int, listed: int | None = None, folder: str = "../home/.claude", **more: str
) -> None:
    """
    The plugin in Claude Code's folder, with each version that is still there, and the one that its list names.
    """
    cache = repo.path / folder / "plugins/cache/home-keeper/home-keeper"
    for version in versions:
        put_skills(repo, version, cache / f"commit{version}/skills")
    if listed:
        entry = {"scope": "user", "installPath": str(cache / f"commit{listed}"), "version": f"commit{listed}", **more}
        plugins = {"other@home-keeper": [{}], "home-keeper@home-keeper": [entry]}
        text = json.dumps({"version": 2, "plugins": plugins})
        (repo.path / folder / "plugins/installed_plugins.json").write_text(text, encoding="utf-8")
