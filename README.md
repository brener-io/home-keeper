# home-keeper

Stops a repo's markdown and agent files from bloating.

Agents write notes faster than anyone deletes them. `AGENTS.md` grows until nobody follows it, the root fills with
one-off files, and old notes sit unread. A written limit that nothing checks doesn't hold, so this is the check.

It is one Python file with no AI and nothing to install. It needs git and Python 3.9 or later, which macOS already has.

## The three rules

1. **Agent files have a size limit.** `AGENTS.md`, `CLAUDE.md` and `STATUS.md` each get a number of words.
2. **The root folder has a guest list.** Only the markdown files you name may sit there.
3. **Every other note is linked from another note.** A note nobody links is a note nobody reads.

Every rule compares with the last commit. A problem that was already there is listed but never refused, so you can
add home-keeper to a messy repo today. It only stops things getting worse: a file over its limit may shrink or stay
the same size, but not grow.

```mermaid
flowchart LR
    save[An agent saves a note] --> hook[Warns the agent]
    commit[You commit] --> staged{Worse than the last commit?}
    staged -- no --> ok[Commit goes through]
    staged -- "yes, warn mode" --> warn[Prints a warning] --> ok
    staged -- "yes, block mode" --> stop[Commit is refused]
```

## Add it to a repo

```sh
python3 home_keeper.py install ~/path/to/repo
```

This copies the script to `.home-keeper/` in that repo, writes the default settings, and adds a git `pre-commit` hook.
It starts in warn mode. If the repo already has a `pre-commit` hook, home-keeper leaves it alone and prints the line to
add. Run the same command again to update; your settings are kept.

Git hooks aren't part of a clone, so each person runs the command once on their own machine.

## Warn on save

To have Claude Code tell the agent as soon as it saves a note that breaks a rule, add this to the repo's
`.claude/settings.json`:

```json
{
  "hooks": {
    "PostToolUse": [
      {
        "matcher": "Write|Edit",
        "hooks": [
          {
            "type": "command",
            "command": "python3 \"$CLAUDE_PROJECT_DIR/.home-keeper/home_keeper.py\" hook"
          }
        ]
      }
    ]
  }
}
```

It never blocks a save, even in block mode.

## See everything

```sh
python3 .home-keeper/home_keeper.py check
```

This reads every note on disk and lists old problems as well as new ones.

## Settings

`.home-keeper/config.json`:

| Setting | What it does | Default |
| --- | --- | --- |
| `mode` | `off`, `warn` or `block` | `warn` |
| `limits` | Most words allowed in a file | `AGENTS.md` 800, `CLAUDE.md` 800, `STATUS.md` 700 |
| `root_allow` | Markdown files allowed in the root | the three above, `README.md`, `ARCHITECTURE.md` |
| `ignore` | Paths that no rule looks at | `.claude/*`, `.agents/*`, `.github/*`, `node_modules/*` |

`limits` and `ignore` take patterns, and `*` also matches `/`. A misspelt setting stops the check with a message.

## What counts as a link

A markdown link, a path in backticks, a plain path, or an `@path` import, read from the linking file's folder or from
the root. Naming a folder, such as `docs/adr/`, covers the notes directly inside it but not its subfolders.
`AGENTS.md` and `CLAUDE.md` need no link in any folder, because agents load them by name.

## What it can't do

- It can't tell whether a note is true, only whether it is short, in place and linked.
- It doesn't tidy the mess you already have. It lists it.
- `git commit --no-verify` skips it.

## Working on it

```sh
uv run pytest
uv run ruff check .
uv run ruff format .
```
