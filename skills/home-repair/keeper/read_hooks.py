"""
Which hooks and plugins an agent's tool has here.
"""

from __future__ import annotations

import glob
import json
import posixpath
import re
import shlex
from collections.abc import Generator, Iterable, Mapping
from pathlib import Path
from typing import Any, NamedTuple

from keeper.agent import find_settings_folders, name_claude_settings
from keeper.records import pick

STARTS = ("startup", "clear", "compact")  # when a session begins or goes on without what was said
# How a hook runs this script, by its name or by a variable that holds it: "$keeper" hook. PowerShell can put its path
# together between brackets.
AS_A_HOOK = re.compile(r"""(?:home_keeper\.py|\$\{?\w+\}?)["'\\]*\)?\s+hook(?![\w-])""")
TOML_HEADER = re.compile(r"""^\s*\[\[?\s*([\w."'@/ -]+?)\s*\]\]?\s*(?:#.*)?$""", re.MULTILINE)
TOML_NAME = re.compile(r""""[^"]*"|'[^']*'|[\w-]+""")
TOML_EVENT = re.compile(r"^\s*([A-Z]\w+)\s*=", re.MULTILINE)
TOML_COMMAND = re.compile(
    r"""\bcommand\s*=\s*(?:'''\n?(.*?)'''|\"\"\"\n?(.*?)\"\"\"|'([^'\n]*)'|"((?:[^"\\\n]|\\.)*)")""", re.DOTALL
)
TOML_MATCHER = re.compile(r"""\bmatcher\s*=\s*["']([^"']*)["']""")


class Hook(NamedTuple):
    file: Path
    event: str
    matcher: str
    text: str  # all that was set for it. It can hold a key, so it is never shown
    command: str = ""  # the shell command that it runs, if it runs one
    plugin: Path | None = None  # the folder of the plugin that brought it

    def is_ours(self) -> bool:
        return "home_keeper.py" in self.text

    def is_right(self) -> bool:
        return bool(AS_A_HOOK.search(self.text))


class HookFile(NamedTuple):
    hooks: list[Hook]
    plugins: dict[str, bool]  # whether each is switched on


def find_hooks(root: Path, tool: str, environment: Mapping[str, str]) -> tuple[list[Hook], list[Path]]:
    """
    Every hook that this tool runs here, and the files that can't be read.
    """
    claude, codex = find_settings_folders(environment)
    if tool == "claude":
        own = Path(environment.get("CLAUDE_CODE_PLUGIN_CACHE_DIR") or claude / "plugins")
        files = list(name_claude_settings(root, environment))
    else:
        own = codex / "plugins"
        files = [place / name for place in (root / ".codex", codex) for name in ("hooks.json", "config.toml")]
    hooks: list[Hook] = []
    closed: list[Path] = []
    plugins: dict[str, bool] = {}

    def look_in(file: Path, plugin: Path | None = None) -> None:
        try:
            found = read_hook_file(file)
        except (FileNotFoundError, NotADirectoryError):
            return
        except (OSError, ValueError):
            closed.append(file)
            return
        hooks.extend(hook._replace(plugin=plugin) for hook in found.hooks)
        plugins.update({name: is_on for name, is_on in found.plugins.items() if name not in plugins})

    def look_in_plugin(folder: Path) -> None:
        """
        Its own file, and what its description names. In Codex that takes the place of the file.
        """
        about = folder / f".{tool}-plugin/plugin.json"
        try:
            named = pick(json.loads(about.read_text(encoding="utf-8")), dict).get("hooks")
            own_hooks = [
                hook for one in list_parts(named) if isinstance(one, dict) for hook in read_events(about, unwrap(one))
            ]
        except FileNotFoundError:
            named, own_hooks = None, []
        except (OSError, ValueError):
            closed.append(about)
            named, own_hooks = None, []
        paths = [one for one in list_parts(named) if isinstance(one, str)]
        default = [] if named and tool == "codex" else ["hooks/hooks.json"]
        for path in dict.fromkeys(posixpath.normpath(path) for path in (*default, *paths)):
            look_in(folder / path, folder)
        hooks.extend(hook._replace(plugin=folder) for hook in own_hooks)

    for file in files:  # the first one that has a plugin decides about it
        look_in(file)
    for name in [name for name, on in plugins.items() if on]:
        plugin, _, market = map(glob.escape, name.partition("@"))
        versions = list(own.glob(f"cache/{market}/{plugin}/*"))
        if versions:  # an older one can still be there
            look_in_plugin(max(versions, key=lambda folder: folder.stat().st_mtime))
    return hooks, closed


def read_hook_file(file: Path) -> HookFile:
    text = file.read_text(encoding="utf-8")
    if file.suffix == ".toml":
        return read_toml_hooks(file, text)
    settings = pick(json.loads(text), dict)
    hooks = read_events(file, pick(settings.get("hooks") or {}, dict))
    return HookFile(hooks, pick(settings.get("enabledPlugins") or {}, dict))


def read_events(file: Path, events: dict[str, Any]) -> list[Hook]:
    return [
        Hook(
            file,
            event,
            str(pick(group, dict).get("matcher") or ""),
            "\n".join(find_texts(hook)),
            find_command(hook),
        )
        for event, groups in events.items()
        for group in pick(groups, list)
        for hook in pick(group, list, "hooks")
    ]


def find_command(hook: object) -> str:
    """
    As a shell would get it. With "args" there is no shell, so each word stays as it is.
    """
    if not isinstance(hook, dict) or not isinstance(hook.get("command"), str):
        return ""
    args = hook.get("args")
    return shlex.join([hook["command"], *map(str, args)]) if isinstance(args, list) else hook["command"]


def list_parts(named: object) -> list[object]:
    return named if isinstance(named, list) else [named]


def unwrap(events: dict[str, Any]) -> dict[str, Any]:
    return pick(events["hooks"], dict) if "hooks" in events else events


def find_texts(data: object) -> Generator[str]:
    if isinstance(data, str):
        yield data
    elif isinstance(data, (dict, list)):
        for part in data.values() if isinstance(data, dict) else data:
            yield from find_texts(part)


def read_toml_hooks(file: Path, text: str) -> HookFile:
    """
    From Codex's config.toml. Python 3.9 can't read TOML by itself, so this knows only the ways in which hooks and
    plugins are written there.
    """
    top, *parts = TOML_HEADER.split(re.sub(r"^\s*#.*$", "", text, flags=re.MULTILINE))
    if re.search(r"^\s*hooks\s*[.=]", top, re.MULTILINE):
        raise ValueError("hooks in a form that isn't known here")
    hooks, plugins, matcher = [], {}, ""
    for header, body in zip(parts[::2], parts[1::2]):
        names = [name.strip("\"'") for name in TOML_NAME.findall(header)]
        if names[0] == "plugins" and len(names) == 2:
            plugins[names[1]] = not re.search(r"^\s*enabled\s*=\s*false", body, re.MULTILINE)
        elif names == ["hooks"]:
            _, *events = TOML_EVENT.split(body)
            hooks += [
                Hook(file, event, find_matcher(own), own, find_toml_command(own))
                for event, own in zip(events[::2], events[1::2])
            ]
        elif names[0] == "hooks" and len(names) == 2:
            matcher = find_matcher(body)
            hooks += [Hook(file, names[1], matcher, body, find_toml_command(body))] if "command" in body else []
        elif names[0] == "hooks" and names[2:] == ["hooks"]:
            hooks.append(Hook(file, names[1], matcher, body, find_toml_command(body)))
    return HookFile(hooks, plugins)


def find_toml_command(text: str) -> str:
    found = TOML_COMMAND.search(text)
    if not found:
        return ""
    plain, escaped = found[1] or found[3], found[2] or found[4]
    return plain or re.sub(r'\\(["\\])', r"\1", escaped or "").replace("\\n", "\n")


def find_matcher(text: str) -> str:
    found = TOML_MATCHER.search(text)
    return found[1] if found else ""


def fits_each(matcher: str, names: Iterable[str]) -> bool:
    if matcher in ("", "*"):
        return True
    try:
        return all(re.fullmatch(matcher, name) for name in names)
    except re.error:
        return False
