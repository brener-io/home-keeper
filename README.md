# home-keeper

Stops a repo's markdown and agent files from bloating.

Agents write notes faster than anyone deletes them. `AGENTS.md` grows until nobody follows it, the root fills with
one-off files, and old notes sit unread. The pages that explain the system stop matching the system. home-keeper has one
part for each of these:

| Part | What it does | What it is |
| --- | --- | --- |
| [The check](#the-three-rules) | Stops notes piling up, on every save and commit | One Python file, no AI |
| [`home-repair`](#repair-a-messy-repo) | Cleans up a repo that is already a mess, after you agree the plan | A skill for your coding agent |
| [`home-architecture`](#write-the-architecture-down) | Works out how the system is really built, and writes it as a map with a page for each area | A skill for your coding agent |

```mermaid
flowchart LR
    messy["A messy repo"] --> repair["home-repair<br/>once"]
    repair --> tidy["A tidy repo"]
    tidy --> check["The check<br/>every save and commit"]
    check --> tidy
    system["Code and live platform"] --> arch["home-architecture<br/>when it has changed"]
    arch --> page["A map, and a page<br/>for each area"]
    page --> tidy
```

The check needs git and Python 3.9 or later, which macOS already has.

- [Quick start](#quick-start)
- [The three rules](#the-three-rules)
- [How it works](#how-it-works)
- [Warn on save](#warn-on-save)
- [Repair a messy repo](#repair-a-messy-repo)
- [Write the architecture down](#write-the-architecture-down)
- [Commands](#commands)
- [Settings](#settings)
- [Where ideas and tasks go](#where-ideas-and-tasks-go)
- [Use it with your own way of working](#use-it-with-your-own-way-of-working)
- [Projects with several repos](#projects-with-several-repos)
- [How updates reach you](#how-updates-reach-you)
- [Everyday jobs](#everyday-jobs)
- [What it can't do](#what-it-cant-do)
- [What leaves your machine](#what-leaves-your-machine)
- [Planned, not built](#planned-not-built)
- [Working on it](#working-on-it)

## Quick start

**The check.** From a clone of this repo:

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

**The skills.** Pick one way for each agent, because two ways give you every skill twice:

| Your agent | Install | Then type | Updates |
| --- | --- | --- | --- |
| Claude Code | `/plugin install home-keeper --marketplace ashbrener/home-keeper` | `/home-keeper:home-repair` | By themselves, once you turn on auto-update for it in `/plugin`, under Marketplaces |
| Codex | `codex plugin marketplace add ashbrener/home-keeper`, then `codex plugin add home-keeper@home-keeper` | `$home-repair` | `codex plugin marketplace upgrade home-keeper` |
| Any other, or to keep the files in your project | `npx skills add ashbrener/home-keeper` | `/home-repair`, or however your agent starts a skill | `npx skills update` |

`home-architecture` starts the same way. In Claude Code and Codex, both run only when you ask for them by name.
`home-repair` brings the check with it, and offers to set it up at the end.

Tried so far: `home-repair` in Claude Code and Codex, and `home-architecture` in Claude Code. This repo is still private,
so installing needs access to it.

The check itself is copied into each project, so updating a skill doesn't update it there. Run `install` again for that.

## The three rules

| Rule | Why | How to put it right |
| --- | --- | --- |
| **Agent files have a size limit.** `AGENTS.md`, `CLAUDE.md` and `STATUS.md` each get a number of words. | Agents load them every time, and follow long ones badly. | Cut what is finished or no longer true. Move detail to a note, and link it. |
| **The root folder has a guest list.** Only the markdown files you name may sit there. | The root is where one-off files pile up. | Move the note into a folder, delete it, or add it to `root_allow`. |
| **Every other note is linked from another note.** | A note nobody links is a note nobody reads. | Link it from where a reader would look, or delete it. |

**An old problem is never refused.** Every rule compares with the last commit, so you can add home-keeper to a messy repo
today. It only stops things getting worse: a file over its limit may shrink or stay the same size, but not grow. A renamed note
counts as a new one.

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
├── AGENTS.md              # one line added: leave out personal details and other projects
└── .git/hooks/pre-commit  # runs the check on each commit
```

The line goes in once, the first time, so updating won't bring it back if you take it out. A repo with only a `CLAUDE.md`
gets it there. Where it can't be added, such as when it would break the size limit, `install` prints it for you to add.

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

## Repair a messy repo

The check stops things getting worse. [`/home-repair`](skills/home-repair/SKILL.md) deals with what is already there.

```mermaid
flowchart TD
    list["List every note:<br/>size, last change, links, rules broken"] --> read["Read each one and<br/>check it against the code"]
    read --> plan["Show what looks private,<br/>and one numbered plan"]
    plan --> yes{"You choose<br/>which numbers"}
    yes -- "none" --> stop["Nothing changes"]
    yes -- "all, or some" --> branch["Do those on a branch:<br/>move, fix, merge, cut, delete"]
    branch --> links["Fix every mention<br/>of the old names"]
    links --> second["A fresh agent looks<br/>for lost facts"]
    second --> pr["You read it and merge"]
```

Every note gets one verdict: keep, fix, move, merge, cut, turn into an issue, or delete. The plan puts whatever loses text
first, and lists each fact that would go. Afterwards it checks that every other fact reached its new home. Decision
records are never reworded, and a note git can't bring back is never deleted.

It also asks about anything that doesn't look like it belongs: personal details, other projects, passwords, private
conversation. You say whether each one stays, moves or goes. It is a judgement, so it can miss some. Taking text out of a
note doesn't take it out of git history.

## Write the architecture down

[`/home-architecture`](skills/home-architecture/SKILL.md) works backwards from the code and the live platform to a few
short pages with diagrams. Run it again when the system has changed, and it redoes only the pages whose code has moved.

```text
ARCHITECTURE.md        one line that points to the map
docs/architecture/
  README.md            the map: the areas, how they connect, the rules that hold everywhere
  billing.md           one page for each area. A small system needs only the map.
```

```mermaid
flowchart LR
    code["Code and deploy files"] --> facts["Facts, each<br/>with its source"]
    live["Live platform,<br/>read only, after your yes"] --> facts
    facts --> compare["Where code, platform<br/>and old notes disagree"]
    notes["Old notes"] --> compare
    compare --> you{"You settle what<br/>can't be looked up"}
    you --> map["The map"]
    map --> page["A page for each area,<br/>busiest first"]
```

Old notes are only clues. Anything it couldn't see is listed on the page as not checked. If the repo has the check, the
skill offers to add word limits for these files, so the root file stays at one line.

## Commands

| Command | What it reads | Who runs it |
| --- | --- | --- |
| `check` | Every note on disk. Lists old problems as well as new ones. | You |
| `list` | Every note on disk, as a table: words, last change, links to it, rules it breaks. Works before `install`. | You, and `home-repair` |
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
| `root_allow` | Markdown files allowed in the root | the three above, `README.md`, `ARCHITECTURE.md`, `GLOSSARY.md` |
| `ignore` | Paths that no rule looks at | `.claude/*`, `.agents/*`, `.github/*`, `node_modules/*` |

`limits` and `ignore` take patterns, and `*` also matches `/`. A setting you leave out keeps its default. A misspelt one
stops the check with a message.

## Where ideas and tasks go

Ideas need writing down, but a `TASKS.md` in the root only ever grows, because nothing takes finished work out of it. So
home-keeper leaves it off the guest list, and each kind of note has one home:

```mermaid
flowchart TD
    thought["Something worth<br/>writing down"] --> kind{"What is it?"}
    kind -- "work to do, or an idea" --> tracker{"Does the repo have<br/>an issue tracker?"}
    tracker -- "yes" --> issue["An issue.<br/>It leaves the list when closed."]
    tracker -- "no" --> ideas["One short list,<br/>docs/ideas.md"]
    kind -- "a decision and its reason" --> adr["A decision record,<br/>docs/adr/"]
    kind -- "a rule for agents" --> agents["AGENTS.md"]
    kind -- "how the system works" --> arch["docs/architecture/"]
    kind -- "none of these" --> ask["Ask the person first"]
```

To use `docs/ideas.md`, link it from `AGENTS.md` or `README.md`, and give it a size in `limits`, such as
`"docs/ideas.md": 400`. When it is full, something has to be done, dropped or moved before the next idea goes in.

If your method needs another root file, that is your choice to make: add it to `root_allow`. The check can't tell who
added it there, so look at any change an agent makes to `.home-keeper/config.json`.

## Use it with your own way of working

home-keeper doesn't depend on any method, skill set or issue tracker. If a tool writes markdown of its own, tell the check
to leave those files alone, or it reports each new one as a note that nobody links to.

| You work with | Add to `ignore` | Why |
| --- | --- | --- |
| [Spec-Kit](https://github.com/github/spec-kit) | `specs/*`, `.specify/*` | It writes a spec, a plan and a task list for each feature, and reads them by name |
| [Matt Pocock's skills](https://github.com/mattpocock/skills), with GitHub issues | nothing | Specs and tickets are issues, not files |
| Matt Pocock's skills, with tickets as files | `.scratch/*` | One small file for each ticket |
| Anything else that writes notes | the folder it writes to | The tool reads them, so they need no link |

`ignore` replaces the default list, so keep the defaults in it. For Spec-Kit, that is:

```json
{
  "ignore": [".claude/*", ".agents/*", ".github/*", "node_modules/*", "specs/*", ".specify/*"]
}
```

Set this before you switch to block mode. No rule looks at an ignored file, so a messy `specs/` folder stays messy.

## Projects with several repos

Each repo has its own copy, settings and git hook. Installing it in one repo does nothing in the others, even when they sit
in the same folder on your machine. Run `install` once for each repo you want covered.

```mermaid
flowchart TD
    clone["Your clone of home-keeper"] -- "install" --> home["Main repo<br/>its own settings"]
    clone -- "install" --> back["Backend repo<br/>its own settings"]
    clone -- "install" --> front["Frontend repo<br/>its own settings"]
```

That lets one repo refuse commits while another only warns, and lets only the repos that use Spec-Kit ignore its files.
Start with the messiest repo in warn mode, and add the next one when the first has settled.

In a repo that holds several projects, install it once, in the root. The default limits cover only the `AGENTS.md` and
`CLAUDE.md` in the root. For the ones in subfolders, add a pattern such as `*/AGENTS.md` to `limits`.

## How updates reach you

The skills and the check are updated separately:

```mermaid
flowchart LR
    repo["A new version<br/>of home-keeper"] -- "your agent's plugin update,<br/>or npx skills update" --> skills["The skills"]
    repo -- "git pull, then install<br/>on each repo again" --> check["The check<br/>in that repo"]
    check -- "commit .home-keeper/" --> team["Everyone who<br/>uses that repo"]
```

Your settings are kept.

## Everyday jobs

- **Start refusing commits:** set `mode` to `block`.
- **Update a repo to a newer home-keeper:** pull here, then run `install` on that repo again. Your settings are kept.
- **Allow one more root file:** add its name to `root_allow`.
- **Skip it once:** `git commit --no-verify`.
- **Pause it:** set `mode` to `off`.
- **Remove it:** delete `.home-keeper/`, the `.git/hooks/pre-commit` file if its second line says `# home-keeper`, and
  the block in `.claude/settings.json`. Take the added line out of `AGENTS.md` if you don't want it.

## What it can't do

The check has no AI in it, so:

- It can't tell whether a note is true, only whether it is short, in place and linked.
- It doesn't tidy the mess you already have. It lists it, and [`home-repair`](#repair-a-messy-repo) tidies it.
- It can't tell that a note holds something private. The line in `AGENTS.md` asks agents not to write it down, and nothing
  enforces that.
- It can be skipped on purpose, with `git commit --no-verify`.

## What leaves your machine

| Part | What it sends |
| --- | --- |
| The check | Nothing. It never uses the network. |
| `home-repair` | Your agent reads your notes and code, so the company behind its model sees what it reads |
| `home-architecture` | The same. It also reads your live platform, but only with commands you have agreed. |

## Planned, not built

None of this works yet, and each part needs its design agreed first. [`TASKS.md`](TASKS.md) has the detail.

- **A check of everything an agent just wrote:** notes, code, helper scripts, settings and scratch files. Is it a one-off,
  should it be saved, is it private, is it in the right place?
- **A nudge towards tickets:** notice a task list kept in a note, and suggest the repo's issue tracker.
- **A check that the right skill was used:** notice when an agent does a step by hand that a skill exists for.
- **Linux and Windows:** everything so far has been tried on macOS only.

This is the idea for the first one:

```mermaid
flowchart LR
    reply["The agent finishes<br/>its reply"] -.-> look["Look at what is new,<br/>in the background"]
    look -.-> fine{"Anything<br/>wrong?"}
    fine -. "no" .-> quiet["Say nothing"]
    fine -. "yes" .-> agent["Tell the agent"]
    fine -. "looks private" .-> person["Ask the person"]
```

## Working on it

[`AGENTS.md`](AGENTS.md) has the rules and the checks to run before a commit. [`TASKS.md`](TASKS.md) says what is next.

```text
skills/home-repair/        # the skill, and home_keeper.py, the whole check
skills/home-architecture/  # the other skill
.claude-plugin/            # lets Claude Code and Codex install both skills
home_keeper.py             # a link to the script, for short commands
tests/                     # run the real script on real, throwaway git repos
.home-keeper/              # this repo's own settings
```

The script lives inside the skill because the skills installer copies only a skill's own folder, and drops links.

This repo uses home-keeper on itself. `.home-keeper/home_keeper.py` is a link to the script here, not a copy, so the
version being worked on is the one that checks every save and commit. After cloning, run `python3 home_keeper.py install .`
once to add the git hook.

### How a change is made

New ideas go through these steps. This is how home-keeper itself is built. You don't need any of it to use home-keeper.

```mermaid
flowchart TD
    idea["An idea"] --> grill["grill-with-docs:<br/>questions until the<br/>design is agreed"]
    grill --> spec["to-spec:<br/>one spec"]
    spec --> tickets["to-tickets:<br/>small pieces, shown<br/>to the owner first"]
    tickets --> build["implement:<br/>one ticket at a time"]
    build --> review["code-review:<br/>by a fresh agent"]
    review --> self["Used on this<br/>repo first"]
    self --> others["Then on others"]
```

Specs and tickets are GitHub issues. `docs/agents/` tells the skills that, and where the glossary is. The skills
themselves are in `.agents/skills/`:

| Skills | From | For |
| --- | --- | --- |
| `setup-matt-pocock-skills`, `grill-with-docs`, `grilling`, `domain-modeling`, `to-spec`, `to-tickets`, `implement`, `prototype`, `handoff` | [`mattpocock/skills`](https://github.com/mattpocock/skills) | From an idea to a finished ticket |
| `tdd`, `codebase-design`, `code-review`, `writing-for-agents`, `retro` | [`mattpocock/skills`](https://github.com/mattpocock/skills) | Tests first, reviews, clear skills, lessons learned |
| `py-setup`, `py-style`, `py-cli`, `py-test` | [`opinionated-python-lite`](https://github.com/ashbrener/opinionated-python-lite) | How the Python is written and tested |

[`docs/tools-checked.md`](docs/tools-checked.md) lists the other tools that were looked at, and why each was used or not.
