---
name: py-setup
description: Set up a small Python project with uv, ruff, pyrefly and pytest, or bring an existing one in line. Use when starting a Python script, tool or library, or when adding or changing its dependencies or its lint, type or test settings.
---

# Set up a Python project

`uv` does everything: environments, dependencies, running. Every command starts with `uv`.

## 1. Pick the shape

Take the first one that fits.

| Shape | When | Layout |
|---|---|---|
| **Script** | One job, one file, and other places copy or run that file | `name.py` in the root |
| **Package** | More than one concern, or people install it | `src/<package>/`, one module per concern, in folders by subject once there are many |

A script grows into a package when it gains a second concern, not when it gets long.

## 2. Create it

Package:

```bash
uv init --package --author-from none --python 3.12 <name>
```

Script:

```bash
uv init --bare --author-from none --python 3.12 <name>
```

then add `package = false` under `[tool.uv]` in its `pyproject.toml`.

- `--author-from none` keeps your git name and email out of `pyproject.toml`.
- `--python 3.12` is the floor. Without it `uv` pins the newest Python on this machine and shuts out everyone else. Go
  lower only when the code must run on a Python you don't control, and then test on that one too.
- A script that runs alone but needs a library declares it inside the file: `uv add --script name.py <library>`.

Then, for both shapes:

```bash
uv add --dev ruff pyrefly pytest
```

**Existing project:** read its `pyproject.toml` first. Its Python version and line length win over the ones here. Ask
before moving files.

## 3. Add the settings

```toml
[tool.ruff]
line-length = 120

[tool.ruff.lint]
select = ["E", "W", "F", "I", "B", "C4", "TID", "PLC", "PLE", "UP", "ANN", "D209", "D213"]

[tool.ruff.lint.flake8-tidy-imports]
ban-relative-imports = "all"

[tool.ruff.lint.per-file-ignores]
"**/__init__.py" = ["TID252"]

[tool.pyrefly]
python-version = "3.12"
project-includes = ["src", "tests"]
search-path = ["src", "tests"]

[tool.pytest.ini_options]
testpaths = ["tests"]
addopts = ["-ra", "--strict-markers", "--strict-config"]
```

- Keep `python-version` equal to the lowest version in `requires-python`. `ruff` reads that by itself; `pyrefly` assumes
  the Python it runs on, and misses code that breaks on an older one.
- For a script, name the file in place of `"src"` in `project-includes`, and put `"."` in place of `"src"` in
  `search-path`.

## 4. Add a dependency only when it earns its place

Reach for the standard library first. A library earns its place when it replaces code that is hard to get right (HTTP,
dates, parsing), not code that is dull to type. Use `uv add`, never a hand edit, and commit `uv.lock`.

## 5. Write down the gate

Put this line in the repo's `AGENTS.md` (or `CLAUDE.md`), so every session runs the same check:

```bash
uv run ruff format . && uv run ruff check . && uv run pyrefly check && uv run pytest
```

If the repo has CI, it runs the same four with `ruff format --check .`.

**Done when** the gate passes, `uv.lock` is committed, `.venv/` and `.env` are in `.gitignore`, and `pyproject.toml`
holds no personal details and no placeholder description.
