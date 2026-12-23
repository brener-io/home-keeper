# home-keeper

Stops a repo's markdown and agent files from bloating.

Agents write notes faster than anyone deletes them. `AGENTS.md` grows until nobody follows it, the root fills with
one-off files, and old notes sit unread. A written limit that nothing checks doesn't hold, so this is the check.

It is one Python file with no AI and nothing to install. It needs git and Python 3.9 or later, which macOS already has.

- [Quick start](#quick-start)
- [The three rules](#the-three-rules)
- [How it works](#how-it-works)
- [Warn on save](#warn-on-save)
- [Commands](#commands)
- [Settings](#settings)
- [Everyday jobs](#everyday-jobs)
- [What it can't do](#what-it-cant-do)
- [Working on it](#working-on-it)

## Quick start

From a clone of this repo:

```sh
python3 home_keeper.py install ~/path/to/repo
```

Then, in that repo, see where you stand:

```sh
python3 .home-keeper/home_keeper.py check
```

It starts in warn mode, so nothing is refused until you say so. This is what a commit that breaks all three rules looks
like once you switch to block mode:

```text
home-keeper: refused
  - AGENTS.md is 904 words, limit 800. Cut what is finished or no longer true.
  - IDEAS.md is not on the list of notes allowed in the root folder.
  - docs/old-plan.md: no other note links to it, so nobody will read it. Link it or delete it.
```

## The three rules

| Rule | Why | How to put it right |
| --- | --- | --- |
| **Agent files have a size limit.** `AGENTS.md`, `CLAUDE.md` and `STATUS.md` each get a number of words. | Agents load them every time, and follow long ones badly. | Cut what is finished or no longer true. Move detail to a note, and link it. |
| **The root folder has a guest list.** Only the markdown files you name may sit there. | The root is where one-off files pile up. | Move the note into a folder, delete it, or add it to `root_allow`. |
| **Every other note is linked from another note.** | A note nobody links is a note nobody reads. | Link it from where a reader would look, or delete it. |

**An old problem is never refused.** Every rule compares with the last commit, so you can add home-keeper to a messy repo
today. It only stops things getting worse: a file over its limit may shrink or stay the same size, but not grow.

### What counts as a link

A markdown link, a path in backticks, a plain path, or an `@path` import, read from the linking file's folder or from
the root. Naming a folder, such as `docs/adr/`, covers the notes directly inside it but not its subfolders. `AGENTS.md`
and `CLAUDE.md` need no link in any folder, because agents load them by name.

## How it works

It looks at two moments: when an agent saves a note, and when you commit.

```mermaid
flowchart LR
    save["An agent saves a note"] --> warnAgent["Tells the agent"]
    commit["You commit"] --> worse{"Worse than the<br/>last commit?"}
    worse -- "no" --> ok["Commit goes through"]
    worse -- "yes, warn mode" --> warn["Prints a warning"] --> ok
    worse -- "yes, block mode" --> stop["Commit is refused"]
```

Each check finds the problems twice, once now and once in the last commit, and compares the two:

```mermaid
flowchart TD
    now["Notes now"] --> rules["The three rules"]
    before["Notes in the last commit"] --> rules
    rules --> compare{"Was this problem<br/>there before?"}
    compare -- "no" --> new["New: warn or refuse"]
    compare -- "yes, and it grew" --> new
    compare -- "yes, same or smaller" --> old["Old: listed by check,<br/>never refused"]
```

`install` adds these to a repo:

```text
your-repo/
├── .home-keeper/
│   ├── home_keeper.py     # a copy of the script
│   └── config.json        # your settings
└── .git/hooks/pre-commit  # runs the check on each commit
```

Commit `.home-keeper/`. Git hooks aren't part of a clone, so each person runs `install` once on their own machine. If the
repo already has a `pre-commit` hook, home-keeper leaves it alone and prints the line to add.

## Warn on save

This one is optional and works in Claude Code. The agent hears about a problem as soon as it saves the note, while it can
still fix it cheaply.

```mermaid
sequenceDiagram
    participant Agent
    participant Claude as Claude Code
    participant Keeper as home-keeper
    Agent->>Claude: save IDEAS.md
    Claude->>Keeper: hook, with the path
    Keeper->>Keeper: check that one note
    alt new problem
        Keeper-->>Agent: IDEAS.md is not on the list
        Agent->>Claude: move, link or delete it
    else all fine
        Keeper-->>Claude: says nothing
    end
```

Add this to the repo's `.claude/settings.json`:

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

## Commands

| Command | What it reads | Who runs it |
| --- | --- | --- |
| `check` | Every note on disk. Lists old problems as well as new ones. | You |
| `check --staged` | What is about to be committed. Shows only what gets worse. | The git hook |
| `hook` | The one note that was just saved | Claude Code |
| `install REPO` | Copies the script, settings and git hook into `REPO`. Run it again to update. | You |

| Exit code | Meaning |
| --- | --- |
| 0 | Fine, or warn mode |
| 1 | Refused: a new problem, in block mode |
| 2 | The setup is wrong, such as a misspelt setting. The message says what to fix. |

## Settings

`.home-keeper/config.json`:

| Setting | What it does | Default |
| --- | --- | --- |
| `mode` | `off`, `warn` or `block` | `warn` |
| `limits` | Most words allowed in a file | `AGENTS.md` 800, `CLAUDE.md` 800, `STATUS.md` 700 |
| `root_allow` | Markdown files allowed in the root | the three above, `README.md`, `ARCHITECTURE.md` |
| `ignore` | Paths that no rule looks at | `.claude/*`, `.agents/*`, `.github/*`, `node_modules/*` |

`limits` and `ignore` take patterns, and `*` also matches `/`. A setting you leave out keeps its default. A misspelt one
stops the check with a message.

## Everyday jobs

- **Start refusing commits:** set `mode` to `block`.
- **Update a repo to a newer home-keeper:** pull here, then run `install` on that repo again. Your settings are kept.
- **Allow one more root file:** add its name to `root_allow`.
- **Skip it once:** `git commit --no-verify`.
- **Pause it:** set `mode` to `off`.
- **Remove it:** delete `.home-keeper/`, the `.git/hooks/pre-commit` file if its second line says `# home-keeper`, and
  the block in `.claude/settings.json`.

## What it can't do

- It can't tell whether a note is true, only whether it is short, in place and linked.
- It doesn't tidy the mess you already have. It lists it.
- It can be skipped on purpose, with `git commit --no-verify`.

## Working on it

[`AGENTS.md`](AGENTS.md) has the rules and the checks to run before a commit. [`TASKS.md`](TASKS.md) says what is next.

```text
home_keeper.py    # the whole tool
tests/            # run the real script on real, throwaway git repos
.home-keeper/     # this repo's own settings
```

This repo uses home-keeper on itself. `.home-keeper/home_keeper.py` is a link to the script here, not a copy, so the
version being worked on is the one that checks every save and commit. After cloning, run `python3 home_keeper.py install .`
once to add the git hook.

The code follows [`opinionated-python-lite`](https://github.com/ashbrener/opinionated-python-lite).
