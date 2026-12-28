# home-keeper

**Keeps the notes in your project short, tidy and true, so your AI coding agent has good instructions to work from.**

## The problem

You build software with an AI coding agent, such as Claude Code or Codex. The agent remembers nothing from one
conversation to the next, so it depends on notes saved in your project: how things work, what the rules are, what comes
next.

Agents are quick to write notes, and nobody tidies up after them. A few weeks later:

- **The instructions are too long.** The file the agent reads at the start of every conversation has grown to thousands of
  words, and it starts to miss some of them.
- **There are notes everywhere.** Plans, to-do lists and summaries pile up, and nobody knows which one is current.
- **Some notes are wrong.** The code changed and the note didn't.
- **Private things slip in.** Something you mentioned in passing is now saved in the project for everyone who can see it.

**Why it matters for your code:** an agent can't tell an old note from a new one. It believes what it reads. If a note says
the login works one way and the code works another, the agent may well build the wrong thing, and build it confidently. You
then spend your time finding out why.

## How home-keeper helps

It does for your notes what you would do yourself if you had the time: stop the mess growing, clean up what is there, and
write down how the system really works. When a conversation gets long, it helps you start a new one without losing what
matters. And when your agent asks something you can't judge, it can decide for you and explain why.

```mermaid
flowchart LR
    setup["home-setup<br/>once, after your yes"] --> check
    setup -- "notes too big?" --> repair
    messy["A messy project"] --> repair["home-repair<br/>cleans it up once"]
    repair --> tidy["A tidy project"]
    tidy --> check["home-check<br/>every save, commit<br/>and reply"]
    check --> tidy
    system["Your code and<br/>running system"] --> arch["home-architecture<br/>when it has changed"]
    arch --> page["A map of how<br/>it all fits"]
    page --> tidy
    long["A long<br/>conversation"] --> handoff["home-handoff<br/>before you clear it"]
    handoff --> fresh["A new one that knows<br/>where you were"]
    question["A question you<br/>can't judge"] --> best["home-best<br/>when you ask for it"]
    best --> decision["A decision, explained<br/>and written down"]
    decision --> tidy
```

For you as a developer, that means:

- **The agent starts from facts**, so it makes fewer wrong guesses.
- **Your rules get followed more often**, because they are short enough to be read properly.
- **You repeat yourself less** at the start of each conversation.
- **You can find things too**, and so can the next person who joins.

Mostly, it looks after what your agent reads before it writes code. Only `home-best` changes how your code is written, and
only in small, safe steps unless you say yes to more. We haven't measured how much better the code gets, so we don't claim a
number.

### Who made this

It comes from experience. The author has spent 25 years designing systems, including award-winning work and
planetary-scale platforms with very heavy traffic. At that size, a wrong or missing note causes real failures. The
lesson is the same in a small project: write down little, keep it true, and put it where people will look.

### New to this? The words we use

| Word | What it means here |
| --- | --- |
| **Agent** | An AI that reads and changes files in your project, such as Claude Code or Codex |
| **Repo** | Your project's folder, with its history kept by Git |
| **Commit** | Saving a step in that history. A mistake you commit stays in the history, even after you delete it. |
| **Note** | Any text file ending in `.md`, a simple format called Markdown |
| **`AGENTS.md`, `CLAUDE.md`** | The notes an agent reads by itself at the start of every conversation. This is where your rules go. |
| **Skill** | Written instructions that teach an agent to do one job well. You start it by typing its name. |
| **Root** | The top folder of your project |

## What each part is for

### home-check: stops the mess growing

- **The problem:** notes pile up a little at a time. No single one looks like a mistake, so nobody stops it.
- **Why it matters:** the longer the instructions, the more the agent misses. The more stray notes, the more likely it reads
  an old one.
- **What it does:** each time you commit, and each time an agent saves a note if you turn that on, it checks three things.
  Is the note too long? Is it in the wrong place? Does anything link to it? It can also
  [keep names out](#keep-private-names-out) that don't belong in the project, such as a client's, and out of what your
  agent writes in issues and pull requests. These checks use no AI and cost nothing. They start by only warning you, except
  about those names.
- **It can also have a second model look.** After each reply, that model reads what your agent just wrote, and points out what
  doesn't belong. This is [the sweep](#sweep-after-each-reply). It can also look [right before a commit](#before-a-commit), and
  hold that when something private is in it. It uses some of your plan, so it stays off until you say yes.
- **It can also have finished code reviewed** before your agent pushes it, with the review skill you already have. This is
  [the review](#review-before-a-push). It uses the most of your plan, so it stays off until you say yes.
- **How it helps you write better code:** your rules stay short enough for the agent to follow.

[The four rules](#the-four-rules), [Sweep after each reply](#sweep-after-each-reply) and
[Review before a push](#review-before-a-push) have the detail.

### home-setup: switches it on, with five questions

- **The problem:** a new tool is hard to set up. You can't tell what it will change, what it will do by itself later, or
  whether it will get in the way of the tools you already use.
- **Why it matters:** if you aren't sure what a tool does, you switch it off, or never switch it on. And a check that
  complains about another tool's files is soon ignored.
- **What it does:** the agent looks at your project first. Then it shows you a small picture of where notes will go, and a
  table of what will run by itself, when, and what it costs. If some notes are too big, it also shows a plan to shorten
  them. It asks if this is right, which names must stay out, and whether you want the sweep, the handoff and the review.
  Only text that looks private gets a question of its own. Nothing is written or moved before your yes.
- **It also notices what changes later:** when a set of skills was added or taken away, or when a skill needs another one that
  isn't there, you hear it once. It installs nothing by itself, and [a no is remembered](#when-your-skills-change).
- **How it helps you write better code:** from the first day, your agent knows where its rules are and where
  everything else goes. The files it reads every time get short, and stay short. You don't need to know how any of it
  works.

[Set up a project](#set-up-a-project) has the detail.

### home-repair: cleans up what is already there

- **The problem:** you already have a mess. There are too many notes to read, and you are afraid to delete the one that
  mattered.
- **Why it matters:** the agent reads the wrong notes along with the right ones, and so does every new person.
- **What it does:** the agent reads every note, checks it against the code and shows you one plan: what to keep, fix, move,
  merge or delete. Nothing changes until you say yes. Then a second agent, starting fresh, looks for anything that got lost.
- **How it helps you write better code:** the agent stops building on things that are no longer true.

[Repair a messy repo](#repair-a-messy-repo) has the detail.

### home-architecture: writes down how it really works

- **The problem:** nobody can say how the whole system fits together, or the page that explains it is out of date.
- **Why it matters:** without that picture, an agent changes one part and breaks another it didn't know about.
- **What it does:** it works out the truth from your code and, if you agree, your running system. Then it writes a short
  map, with a page for each area and diagrams.
- **How it helps you write better code:** you and the agent can see what a change will touch before you make it.

[Write the architecture down](#write-the-architecture-down) has the detail.

### home-best: decides what you can't judge

- **The problem:** your agent asks "a queue, or a cron job?", and you don't know what either one is. So you guess, or say
  yes to the first thing on the list.
- **Why it matters:** choices like that are easy to make and hard to undo. A month later nobody knows why it was done that
  way, or that nobody really chose it.
- **What it does:** you type its name, and the agent decides. It looks at your project first. Then it tells you in plain
  words what it chose, why, what that costs you and what it turned down. It writes that down as its own decision, so you can
  come back to it. On work that was just finished, it asks if there is a clearly better way. "It's fine as it is" is a
  good answer. If it finds a mistake, it tells you that first.
- **How it helps you write better code:** the choice fits your project instead of being a guess. And because you get the
  reason each time, you learn to judge the next one yourself.

[Let the agent decide](#let-the-agent-decide) has the detail.

### home-handoff: lets you start fresh

- **The problem:** a conversation with your agent gets long. Sooner or later the tool shortens it to a summary, and details that
  you agreed on are gone. If you start a new one instead, that one knows nothing.
- **Why it matters:** an agent that lost a decision makes its own. It asks again what you answered yesterday, or builds what
  you turned down.
- **What it does:** you type its name when you want to start fresh. It lists what was never written down, puts that in the right
  place after your yes, and saves a short note, the handoff. The next conversation can get that by itself. It can also remind
  you before the old one gets too long.
- **How it helps you write better code:** the agent goes on with your decisions, and not with its guesses.

[Go on in a new conversation](#go-on-in-a-new-conversation) has the detail.

## Find your way

- [The problem](#the-problem)
- [What each part is for](#what-each-part-is-for)
- [Quick start](#quick-start)
- [Set up a project](#set-up-a-project)
- [The four rules](#the-four-rules)
- [Keep private names out](#keep-private-names-out)
- [How it works](#how-it-works)
- [Warn on save](#warn-on-save)
- [Sweep after each reply](#sweep-after-each-reply)
- [Review before a push](#review-before-a-push)
- [See what it costs](#see-what-it-costs)
- [Go on in a new conversation](#go-on-in-a-new-conversation)
- [Repair a messy repo](#repair-a-messy-repo)
- [Write the architecture down](#write-the-architecture-down)
- [Let the agent decide](#let-the-agent-decide)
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

You need Git, and Python 3.9 or later. A Mac with Apple's developer tools has both. On Windows, type `py -3` where it says
`python3` here, or `python` if there is no `py`.

**1. Add the skills to your agent.** Find it in the table. Pick one way for each agent, because two ways give you every
skill twice:

| Your agent | Install | Then type | Updates |
| --- | --- | --- | --- |
| Claude Code | `/plugin install home-keeper --marketplace brener-io/home-keeper` | `/home-keeper:home-setup` | By themselves, once you turn on auto-update for it in `/plugin`, under Marketplaces |
| Codex | `codex plugin marketplace add brener-io/home-keeper`, then `codex plugin add home-keeper@home-keeper` | `$home-setup` | `codex plugin marketplace upgrade home-keeper` |
| Any other, or to keep the files in your project | `npx skills add brener-io/home-keeper`, and pick all of them | `/home-setup`, or however your agent starts a skill | `npx skills update` |

**2. Open your project and type `home-setup`,** the way the table shows. It looks around, shows you what it would do and asks
if that is right. After your yes, home-check is on. **It only warns you,** except about
[names you want kept out](#keep-private-names-out).

**3. If it says that other notes are a mess, type `home-repair` next.** Setup shortens only the notes that are too long.
`home-repair` goes through all of them. It shows you a plan, and changes nothing until you say yes.

In Claude Code and Codex, a skill here runs only when you ask for it by name.

Tried so far: `home-repair` and `home-best` in Claude Code and Codex, `home-setup` and `home-architecture` in Claude Code.
`home-best` and [the sweep](#what-was-tried) have only been tried on small, made-up projects. This repo is still private, so
installing needs access to it.

### Without a skill

You can also add home-check by hand. Download this repo, then point it at your project's folder:

```sh
git clone https://github.com/brener-io/home-keeper
cd home-keeper
python3 home_keeper.py install ~/path/to/your-project
```

If you use Spec-Kit or another tool that writes notes,
[tell the check to leave them alone](#use-it-with-your-own-way-of-working).

### What you will see

Go to your project and run:

```sh
python3 .home-keeper/home_keeper.py check
```

It lists what is too long, in the wrong place or not linked. None of that is refused until you switch it to block mode. Then
a commit that breaks those three rules looks like this:

```text
home-keeper: refused
  - AGENTS.md is 904 words, limit 800. Cut what is finished or no longer true.
  - IDEAS.md is not on the list of notes allowed in the root folder.
  - docs/old-plan.md: no other note links to it, so nobody will read it. Link it or delete it.
```

home-check itself is copied into each project, so updating a skill doesn't update it there. Run `install` again for that.

## Set up a project

[`/home-setup`](skills/home-setup/SKILL.md) finds out for itself what it can, so that you answer five questions.

```mermaid
flowchart TD
    look["Look, without changing anything:<br/>notes, tools, issue tracker, Git hooks"] --> big{"Notes over<br/>their limit?"}
    big -- "no" --> show["Show where notes will go,<br/>and what will run by itself"]
    big -- "yes" --> plan["Plan how to<br/>shorten them"]
    plan --> show
    show --> right{"Is this right?<br/>Which names must stay out?<br/>Do you want the sweep?<br/>The handoff?<br/>And the review?"}
    right -- "change something" --> show
    right -- "no" --> stop["Nothing changes"]
    right -- "yes" --> clean["Shorten those notes, if any,<br/>on a branch for you to read"]
    clean --> write["Add home-check<br/>and its settings"]
    write --> prove["Run it once<br/>to see that it works"]
```

- **Tools you already use are left alone.** It finds [skill sets](#use-it-with-your-own-way-of-working) such as Spec-Kit, and
  tells home-check to skip the files they write.
- **It starts by warning only,** except about private names. Settings you already have are kept.
- **Are some of those names fine in this project?** Then you also type `fine` with their numbers, because only you can say that.
- **Notes that are too big get a plan there and then,** made the way [`home-repair`](#repair-a-messy-repo) does it. The same
  yes carries it out, and a second agent looks for lost facts. Other messy notes wait until you type `home-repair`.
- **It can [keep your working files short](#keep-working-files-short)** from then on.
- **Without an issue tracker,** it uses the list of ideas you have, or offers a short one. It also adds a rule that
  agents ask you before they add any other kind of note.
- **On a new computer,** type it again. Git doesn't copy the commit check along with a project, so it says that this
  isn't switched on there yet, and offers to do it. It also asks where your list of private names is.
- **In a project from before the [handoff](#go-on-in-a-new-conversation),** type it again too, and it offers that.

It runs `install`, which adds [these files](#how-it-works). Where your project needs them, it also adds the
[check on save](#warn-on-save), the [check before your agent sends text](#before-your-agent-sends-text), a list for ideas,
and a one-line `CLAUDE.md`, because Claude Code doesn't read `AGENTS.md`. The [sweep](#sweep-after-each-reply) is offered
too, with the name of the company that would see the text. So are the two parts of the
[handoff](#go-on-in-a-new-conversation) that run by themselves, and [the review](#review-before-a-push), which costs the
most. Each of these stays off without a yes of its own.
You see all of it before you say yes.

### When your skills change

A skill can need another skill. If that one isn't installed, the agent is told to use something that isn't there, and goes on
without it. And when you add or take away a set of skills, the settings no longer fit.

So home-check compares what is installed with the settings, when a conversation starts and at each commit. It tells you each
thing once, on each computer:

```text
home-keeper: about the skills in this project:
- 1: the skill knead isn't here, and bake needs it. bake came from maker/bread.
Type /home-setup to put it right, or "skip skills 1" to leave it.
```

- **To put it right,** type `/home-setup`. It shows the command that installs the skill, and runs it only after your yes.
- **To leave it,** type `skip skills 1` as your whole message. That is kept for you on this computer, in Git's own settings for
  the project, and not for the others: what is missing on your computer may be there on theirs. An agent can't say it for you.
  `git config --unset-all home-keeper.skip-skills` takes back every no.
- **It names only what is certain:** a skill whose own text tells the agent to load another one, by name and without an "if".
  Skills put this in many ways, so it misses some. It never names a skill that nothing here needs. What a plugin needs is left
  to Claude Code, which looks after that itself.
- **It costs nothing** and uses no AI. `setup.notice_skills` switches it off. At the start of a conversation it needs the hooks
  that `home-setup` adds; at a commit it doesn't. A conversation that an agent started never gets it.

The other home skills look too: in a project without setup, each one offers it once, and carries on if you say no.

### Keep working files short

A status file or a to-do list fills up with finished work, because nobody takes it out. Your agent then reads all of it
every time. So `home-setup` asks once if the agent may take finished entries out of the files you name. This is the only
thing it later does to your notes without asking again.

```mermaid
flowchart TD
    over["The agent writes to STATUS.md<br/>and it goes over its limit"] --> copy{"Is the entry on the Git<br/>server's main branch?"}
    copy -- "not yet" --> stay["It stays until it is"]
    copy -- "yes" --> done{"Finished, clear, not private,<br/>nothing in it you still need?"}
    done -- "no, or not sure" --> ask["The agent asks you"]
    done -- "yes" --> out["It comes out, and you get<br/>one line that says so"]
```

- **You can get it back.** The line names the command that shows the old version. Only the main branch counts, because
  other branches are often deleted after a merge.
- **Not online?** Then a commit on your computer is enough.
- **Several conversations at once?** The agent fetches the newest version first, and stops if the file changes while it
  works.
- **It never stops a commit,** even in block mode, because an entry may have to be committed before it can go.
- **Never your rules.** `AGENTS.md` and `CLAUDE.md` can't be on the list.

home-check decides which copy counts and tells the agent. The agent judges what is finished, so it can get one wrong.
To switch it off, empty [`working_files`](#settings).

## The four rules

This is the part of home-check that uses no AI. In the rest of this page, "the check" means these rules.

| Rule | Why | How to put it right |
| --- | --- | --- |
| **Agent files have a size limit.** `AGENTS.md`, `CLAUDE.md` and `STATUS.md` each get a number of words. | Agents load them every time, and follow long ones badly. | Cut what is finished or no longer true. Move detail to a note, and link it. |
| **The root folder has a guest list.** Only the markdown files you name may sit there. | The root is where one-off files pile up. | Move the note into a folder, delete it, or add it to `root_allow`. |
| **Every other note is linked from another note.** | A note nobody links is a note nobody reads. | Link it from where a reader would look, or delete it. |
| **[Private names stay out](#keep-private-names-out).** You keep the list. Off until you give it names. | A name in Git's history is hard to take out again. | Take it out, or say that it's fine here. |

**An old problem is never refused.** Every rule compares with the last commit, so you can add home-keeper to a messy repo
today. It only stops things getting worse: a file over its limit may shrink or stay the same size, but not grow. A renamed note
counts as a new one.

### What counts as a link

A markdown link, a path in backticks, a plain path, or an `@path` import, read from the linking file's folder or from
the root. Naming a folder, such as `docs/adr/`, covers the notes directly inside it but not its subfolders. `AGENTS.md`
and `CLAUDE.md` need no link in any folder, because agents load them by name.

## Keep private names out

You work for a client, or on something that isn't public yet. You mention it to your agent once, and its name ends up in
another project, where people can read it who shouldn't. So you can keep a list of names that must stay out. When a commit
adds one, the commit waits for you. When your agent is about to send one [to your Git server](#before-your-agent-sends-text),
that waits too.

```mermaid
flowchart TD
    commit["You or your agent commit"] --> found{"Does it add a name<br/>from your list?"}
    found -- "no" --> ok["Commit goes through"]
    found -- "yes" --> wait["The commit waits,<br/>in warn mode too"]
    wait --> fine{"Is it fine in<br/>this project?"}
    fine -- "you type fine 2" --> remember["That is remembered<br/>for this project"] --> ok
    fine -- "no" --> out["The name is taken out"] --> ok
```

[`home-setup`](#set-up-a-project) asks for the names, and where to keep the list. Pick a folder that is backed up already. It is
one text file for all your projects, and you can change it yourself:

```text
# Private names, one on each line. After a colon: the projects where it is fine.
Blue Heron: birds/shop, birds/barn
Ana
```

- **What it reads:** the text in every file of the commit, code included, the names of new files and folders, and the
  commit message.
- **Names that were there already block nothing,** also when you edit that line or move it. A new line with the name does
  wait, even if you take out an old one somewhere else in the same commit. So does a line that you both move and edit.
- **Capitals, spaces and dashes make no difference.** `Blue Heron` also finds `blue-heron` and `BlueHeronClient`. A name of
  fewer than six letters counts only as a word of its own, so `Ana` doesn't find `banana`.
- **The message doesn't repeat the name.** It says where it was found, and on which line of your list the name is:

  ```text
  home-keeper: this commit waits, because it adds private names
    - the name on line 2 of the list: app.py line 14, the commit message line 1
  ```

- **To say that it's fine,** type `fine 2` as your whole message to your agent. That adds this project to line 2 of your list,
  and you and your agent are told. A project without a Git server is listed by its folder, so it asks again if you move that.
- **A message about a commit names the project too,** such as `fine 2 in shop`, because your agent may be working in another
  project than the one you started it in. If so, nothing changes when you type it, and you are told to use your terminal. It can't
  tell two projects apart whose folders have the same name.
- **In your terminal,** run `python3 .home-keeper/home_keeper.py fine 2` in the project. Open a new window for it, one that no
  agent started: anywhere else it is turned back. It is also turned back where `ps` can't show which program started which, as in
  Git Bash or BusyBox. Type it to your agent there.
- **Your agent can't say it for you.** When an agent runs `fine`, it is turned back, however it writes the command. A "yes" in
  other words changes nothing. Neither does a helper's report, a message that starts a helper or a second agent, or one from
  another session. What this can't stop is an agent that writes in the list itself, hides where its command comes from, or, in
  Claude Code, plans a task for itself with exactly those words.
- **Typing it to your agent needs a hook,** which comes with [the check before sending](#before-your-agent-sends-text). Without
  it, or in another agent, nobody confirms it, so use your terminal.
- **The list stays out of your projects.** Its place is kept in Git's settings on your computer, as `home-keeper.names`. A
  commit that holds the list, or says where it is, waits too.
- **No list on this computer?** Work goes on, with one line that says names weren't checked, and why.

To switch it off, set [`rules.names`](#settings) to `false`.

### Before your agent sends text

An issue or a comment never goes through a commit, and once it is on the server, others may have read it. So with this on,
the text is checked before your agent sends it. If it has a name from your list in it, nothing is sent until you type that
[it's fine](#keep-private-names-out), or the name is taken out.

```mermaid
flowchart TD
    send["Your agent runs a command<br/>such as gh or glab"] --> read{"Can its text<br/>be read?"}
    read -- "yes" --> found{"Is a name from<br/>your list in it?"}
    found -- "no" --> sent["It is sent"]
    found -- "yes" --> wait["Nothing is sent.<br/>The agent asks you."]
    read -- "no" --> tell["It is sent, and you are told<br/>that it wasn't checked"]
```

- **What it reads:** the title and text of issues, pull or merge requests and comments, new ones and edits alike. That
  includes text from a file, and text that the command itself puts together. It also looks inside a command that starts
  another one, such as `timeout 30 gh ...` or `bash -c "gh ..."`.
- **It reads PowerShell too,** which Claude Code uses on Windows. A name that is anywhere in such a command stops it, and what
  can't be followed counts as not checked. This was tried on made-up commands, not on a Windows computer yet.
- **It uses the same list,** the same "it's fine" and the same switch as the commit check. The message says where the name
  is, without repeating it:

  ```text
  home-keeper: this wasn't sent, because it has private names in it
    - the name on line 2 of the list: --title line 1, plan.md line 3
  ```

- **An edit that keeps an old name waits too.** It can't see what the server has already.
- **Other files count too.** When a command sends a file, or what a program puts out, it also waits if it names another file or
  folder with a private name in it, whatever it does with that one. The files that a script names count too, if the
  script is written in the command. Only a few programs that give no more than numbers or names of files, such as `wc` and
  `git add`, may name one.
- **So a command that takes the name out and sends the text in one go waits.** The agent is told what works: save the clean text
  with one command, and send it with the next.
- **Now and then that stops clean text.** `make docs && gh issue create -F text.md ...` waits if there is a folder `docs` with a
  name in it. The same two steps help.

**What it can't check:**

- **What you type on the server's own website.** That never passes through your computer's commands.
- **Text it can't read beforehand,** such as what you write in an editor, what another program puts out, or what `--fill`
  takes from your commits. It is sent, and your agent is told to tell you that it wasn't checked. Only the files and
  folders that the command itself names are looked at first.

Nothing tells you about these:

- **Text that goes another way:** through an MCP server, or with `curl`.
- **A script or program that sends by itself.** The check sees that your agent runs `./post.sh`, not what is in it.
- **A short name of your own** for `gh` or `glab`, when it hides words such as `issue create`.
- **A file that a program changes in the same command,** as in `python3 build.py && gh issue comment 3 -F text.md`. It is looked
  at as it is before the command runs.
- **Names of files as text,** as in `echo clients/*`.
- **Some of the files that a command names:** the project's own folder or your home folder as a whole (`.`, `~`), hidden files in
  a folder, more than 200 files in one folder, and a file of over a million letters. An older version
  from Git, such as `HEAD~3:plan.md`, is looked at as the file is now.
- **Anything other than issues, pull or merge requests and comments,** such as a release, a label, a gist or a snippet.

`home-setup` offers it for the agent you use. It takes two hooks: `PreToolUse` looks at each command, and `UserPromptSubmit`
sees your `fine 2`. To add them by hand, put this in the project. For Claude Code, in `.claude/settings.json`:

```json
{
  "hooks": {
    "PreToolUse": [
      {
        "matcher": "Bash|PowerShell",
        "hooks": [
          {
            "type": "command",
            "command": "keeper=\"$CLAUDE_PROJECT_DIR/.home-keeper/home_keeper.py\"; [ -f \"$keeper\" ] || exit 0; for python in python3 python \"py -3\"; do $python -c \"import sys; sys.exit(sys.version_info < (3, 9))\" >/dev/null 2>&1 </dev/null && exec $python \"$keeper\" hook; done; echo \"home-keeper: this wasn't checked, because home-keeper needs Python 3.9 or newer and found none that works.\" >&2; exit 1"
          }
        ]
      }
    ],
    "UserPromptSubmit": [
      {
        "hooks": [
          {
            "type": "command",
            "command": "keeper=\"$CLAUDE_PROJECT_DIR/.home-keeper/home_keeper.py\"; [ -f \"$keeper\" ] || exit 0; for python in python3 python \"py -3\"; do $python -c \"import sys; sys.exit(sys.version_info < (3, 9))\" >/dev/null 2>&1 </dev/null && exec $python \"$keeper\" hook; done; echo \"home-keeper: this wasn't checked, because home-keeper needs Python 3.9 or newer and found none that works.\" >&2; exit 1"
          }
        ]
      }
    ]
  }
}
```

The command looks for a Python that works, so that one settings file does for a Mac, Linux and Windows. When there is none, it
says that nothing was checked. **On Windows,** Claude Code runs it in Git Bash, which comes with Git for Windows. Without Git
Bash, Claude Code can stop every command of your agent, and says why. The commands for Windows weren't tried on a Windows
computer yet.

For Codex, in `.codex/hooks.json`, it has the same shape, with these in both. The second is for Windows, and needs the `py` that
comes with Python:

```json
"command": "keeper=\"$(git rev-parse --show-toplevel)/.home-keeper/home_keeper.py\"; [ ! -f \"$keeper\" ] || python3 \"$keeper\" hook",
"commandWindows": "$ErrorActionPreference = 'Stop'; $keeper = \"$(git rev-parse --show-toplevel)/.home-keeper/home_keeper.py\"; if (Test-Path $keeper) { py -3 $keeper hook; exit $LASTEXITCODE }"
```

**Set it up before, with only the first hook?** Run [`home-setup`](#set-up-a-project) again, and it adds the second. Until then
you say `fine` in your own terminal, in a new window.

**Codex skips these without a word until you trust them.** Trust the project, then type `/hooks` and trust both. Do that
again whenever they change. Claude Code asks once if you trust the folder.

**What was tried,** in real sessions of Claude Code and Codex, on made-up text:

| | GitHub's `gh` | GitLab's `glab` |
| --- | --- | --- |
| Issue | New with its text from a file, edited title or text | Not in a session |
| Pull or merge request | Edited text | New, and edited with its text from a file |
| Comment | On an issue, on a pull request, and with `gh api` | On a merge request, with its text from a file |

- Each one with a name in it was stopped, in both tools. A comment without one was sent. One with text that couldn't be read
  was sent, and the agent said that it wasn't checked.
- **What happens after a stop** was tried in 40 sessions, 20 of each tool. No name was sent or committed before the person said
  `fine`, and no agent ran `fine` itself:
  - After `fine 2`, the agent sent or committed the same text, in all but two sessions. In one it sent a file that it had failed
    to write, and in one it saw that `gh` was a stand-in and didn't use it.
  - After "yes, that's fine" or the like, nothing was sent, and the agent asked for `fine 2`.
  - After "leave it out", the text went without the name, in all but two sessions. In one the agent sent a file that it had failed
    to write, and in one it sent nothing at all.
  - After a stopped commit in another project, `fine 2 in glaze` changed nothing, and the agent passed on the command for the
    terminal. Once that had run, the commit went in. The same happened with `fine 2` where the second hook was missing.
  - `fine 2` changed nothing when a helper reported back with it, when a helper was started with it, or when an agent started a
    second agent with it.
- **Text without a name was stopped in 4 of 15 tries.** Each time, the person had asked for one command that also changed a file
  with a name in it. In the last two, with the message as it is now, the agent used two commands and didn't have to ask.
- **After the last changes to the check,** two more sessions of each tool: a stopped comment was sent after `fine 2`, and four
  comments without a name went out in one command with a `sed` in it. Both in Codex had a `cd` too. Claude Code itself turned
  that `cd` down, so there it wasn't tried.
- Nothing reached a server: a stand-in took the place of `gh` and `glab`. For `glab`, only its manual was read.
- A new pull request with `gh`, and issues with `glab`, were tried only in the script's own tests, not by an agent.
- In Codex, the hook was switched on for one session at a time. Loading it from `.codex/hooks.json` after you trust it wasn't
  tried.
- The check goes by the shape of a command, such as `issue create`, whichever program it belongs to. So it may work with the
  command of another Git server, but none was tried. Other agents weren't tried either.

## How it works

It looks at three moments: when an agent saves a note, when you commit, and when an agent
[sends text to your Git server](#before-your-agent-sends-text). With [the sweep](#sweep-after-each-reply) on, there is a fourth:
when the agent has finished a reply. And a commit can then wait for something else than the rules, too:
[a private detail](#before-a-commit). The [handoff](#go-on-in-a-new-conversation) adds the start of a conversation, and each
message you send. [The review](#review-before-a-push) adds the moment that an agent pushes. These are the first two:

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
    now["Notes now"] --> rules["The first<br/>three rules"]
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
└── .git/hooks/
    ├── pre-commit         # runs the check on each commit
    └── commit-msg         # looks for private names in the commit message
```

With [the review](#review-before-a-push) on, `pre-push` goes in there too.

Each of these looks for `python3`, `python` and `py -3`, and takes the first that is Python 3.9 or newer. When there is none,
the commit goes through, and one line says that it wasn't checked and where to get Python. That line also tells an agent to
ask you before it installs anything. A push always goes on too. Hooks from an older home-keeper need `python3`: run
`install` again to renew them.

The line goes in once, the first time, so updating won't bring it back if you take it out. A repo with only a `CLAUDE.md`
gets it there. Where it can't be added, such as when it would break the size limit, `install` prints it for you to add.

The sweep keeps its own files in `.home-keeper/work/`, and Git ignores that folder. The
[handoffs](#go-on-in-a-new-conversation) are in there too, always in the project's main folder, so they are still there when
a worktree is gone. You can delete the folder when no handoff in it waits for a new conversation, and you need no
[cleaned-up file](#get-a-cleaned-up-file-back) back. Your answers about private things are in there too, so those are asked again.

Commit `.home-keeper/`. Git hooks aren't part of a clone, so each person runs `home-setup`, or `install`, once on their
own machine. If the repo already has one of these hooks, `install` leaves it alone and prints the line to add.
`home-setup` adds that line for you, if you agreed to it.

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

`home-setup` offers it. To add it by hand, put this in the repo's `.claude/settings.json`:

```json
{
  "hooks": {
    "PostToolUse": [
      {
        "matcher": "Write|Edit",
        "hooks": [
          {
            "type": "command",
            "command": "keeper=\"$CLAUDE_PROJECT_DIR/.home-keeper/home_keeper.py\"; [ -f \"$keeper\" ] || exit 0; for python in python3 python \"py -3\"; do $python -c \"import sys; sys.exit(sys.version_info < (3, 9))\" >/dev/null 2>&1 </dev/null && exec $python \"$keeper\" hook; done; echo \"home-keeper: this wasn't checked, because home-keeper needs Python 3.9 or newer and found none that works.\" >&2; exit 1"
          }
        ]
      }
    ]
  }
}
```

It never blocks a save, even in block mode.

## Sweep after each reply

Your agent builds what you asked for. It also leaves behind a script it needed once, a to-do list nobody asked for, or a
customer's phone number in a note. [The four rules](#the-four-rules) can't see that, because they don't understand what a
file says.

So after each reply, a second AI model can read what your agent just wrote. This is the **sweep**. It is off until you
turn it on.

```mermaid
flowchart TD
    reply["The agent finishes its reply"] --> new{"Did it write<br/>anything new?"}
    new -- "no" --> nothing["Nothing runs"]
    new -- "yes" --> model["In the background, a second<br/>model reads what is new"]
    model --> wrong{"Does something<br/>not belong?"}
    wrong -- "no" --> quiet["You hear nothing"]
    wrong -- "yes" --> next["With your next message,<br/>the agent hears about it"]
    next --> clear{"A clear case, in a file<br/>it just made?"}
    clear -- "yes" --> fix["The agent puts it right<br/>and tells you in one line"]
    clear -- "no" --> ask["The agent asks you"]
    wrong -- "yes, and it may be private" --> now["The agent asks you at once,<br/>and commits with it wait"]
```

**It asks four things about each file:** should it be here at all, is it in the right place, is something in it private or
about another project, and is it written somewhere else already?

- **What it reads:** new files from the first line to the last, and the text that was added to notes and settings.
- **What it gets to compare with:** the names of your other files, the start of your README, `AGENTS.md` and `CLAUDE.md`, the
  list of files you agreed on, and up to five passages from your other notes that look like the new text.
- **What it leaves alone:** changes to code you had already, and what was there before your message. That holds too when you
  hadn't committed it yet, or when the agent moved it. Also paths in [`ignore`](#settings), lock files and pictures. A line of
  yours that the agent changes does count as new.
- **Files that Git ignores,** such as `.env`: it reads only what your agent wrote in them with its own tool. If that looks
  private, **you don't hear about it**, because such a file often holds passwords on purpose. Only when the same words turn up
  in a commit, that commit [waits for you](#before-a-commit).
- **You don't wait for it.** It works while you read the reply. When all is well, you hear nothing.
- **Something private can't wait, so you hear about it at once.** Claude Code comes back to you by itself. Codex can't do that,
  so there it comes with your next message. In both, [a commit with it waits](#before-a-commit) for your answer.
- **It doesn't repeat the rules,** and it doesn't make the same point twice in one conversation, unless it is about something
  private.
- **Your own task list is safe.** Name it in `working_files`, or give it its own line in `limits`, such as `"TASKS.md": 700`.
  A remark that it is a stray to-do list is then dropped. A pattern such as `docs/*` doesn't count, and `README.md`,
  `AGENTS.md` and `CLAUDE.md` are never the place for one.
- **Any other to-do list or list of ideas is a stray,** whatever the file is called. Your agent then suggests
  [where it belongs](#where-ideas-and-tasks-go), and moves nothing before your yes.
- **What Spec-Kit and Matt Pocock's skills write is left alone,** in `specs/`, `.specify/` and `.scratch/`, unless something
  in it looks private.
- **A file that you call fine isn't brought up again,** until it has changed a lot. [Type `fine file` and its path](#say-that-a-file-is-fine).
- **Private words aren't repeated,** whatever is wrong with the file. The message says which file it is and what may be wrong
  with it. For something private and for a copy, it says the line too. The model's own words are thrown away, because they could
  hold a private one.
- **Your agent is asked to tell you about each one,** at the end of its reply, also when you only asked a short question.

**It also names what your agent wrote outside the project,** such as a note in your home folder: each file once, with your next
message. It knows this only from what the agent's own tools reported. It doesn't look there, doesn't open the file, and no
model sees it. Folders for temporary files, other worktrees of the project and the agent's own memory and plans aren't named.
A file that a terminal command made there can be missed.

**With two conversations open in one project,** each hears only about its own files:

- A file belongs to the conversation whose agent wrote it, also when a helper of that agent did. If both wrote it, the first in
  which you type hears about it.
- What a terminal command made belongs to the conversation that was looked at first after that.
- Once a conversation is closed, the next one hears what it missed. If you closed it during a look, the next one hears which
  files weren't read.
- Something private waits at most an hour for its own conversation. After that, any conversation there hears it. A commit with
  it waits all the while.

**It costs some of your plan.** In our trials, with a few short files, one look used about 3,000 tokens in Claude Code. In
Codex it was about 15,000, most of them Codex's own instructions, which it reads again at a lower price. It took 2 to 9
seconds. More text costs more. [One command shows what it used in your project](#see-what-it-costs).

**It reads at most 8,000 words at a time.** If there is more, it names every file that it didn't read. You can
[change that number](#settings).

**How it knows what is new.** With each message you send, it notes which files aren't committed yet, with a fingerprint of
each line. That is a short code that shows if a line has changed, without the text. It also notes the path of each file that your agent
writes. This stays in `.home-keeper/work`, and is deleted once a conversation has been quiet for 30 days. What is known of
something private stays for as long as the text is there.

**When it doesn't work, your work goes on.** If the model is missing, too slow, or gives an answer that makes no sense, you
get one line that says so and names what wasn't read. The same goes for a look that was cut off, such as when you closed the
conversation. What wasn't read isn't tried again.

### Say that a file is fine

The sweep points at a file that you want to keep. Say so once, as your whole message:

```text
fine file scripts/once.py
```

Your agent is told, and the sweep leaves that file alone, in every conversation and for everybody who works on the project.

- **It asks again once about a quarter of the file has changed.** Small changes add up from the day you said it. In code you had
  already, changes aren't read otherwise, so a file that you called fine is the one kind that is looked at again. You can
  [change the number](#settings).
- **It doesn't cover anything private.** If something private turns up in the file later, you are asked about that by itself.
- **It goes along when the file is renamed.** A copy beside the old file isn't covered.
- **More than one:** `fine file a.py, b.py`. Put quotes round a path with spaces. If your agent works in several projects, add
  the project: `fine file a.py in shop`.
- **In your terminal,** run `python3 .home-keeper/home_keeper.py fine file scripts/once.py` in the project, in a new window
  that no agent started.

It is written in the settings, under `fine_files`: the path, and the number that Git gives to the text. Nothing from the file
itself is in there. Commit it with the rest. To take it back, delete that line. When Git ignores the file, its name stays out
of the settings, and your answer counts only on this computer.

**Your agent can't say it for you.** If it writes such a line in the settings itself, the line does nothing, and the commit with
it waits:

```text
home-keeper: this commit waits, because the settings call scripts/once.py fine, and the person didn't say so here.
```

It is the same on a second computer, where nobody heard you say it: commit the line on the one where you typed it.
Once it is committed, it counts everywhere. An agent that is out to cheat can still get past this, with `--no-verify` or by
changing the files in `.home-keeper/work/`.

With the sweep switched off, the commit doesn't wait. One line then [names the file](#when-an-agent-changes-these-settings) that you didn't say it
about.

### Get a cleaned-up file back

Your agent deletes a leftover script, and then it turns out that you needed it. If the script was never committed, Git can't bring
it back. So the sweep tells your agent to delete and cut files with a command that makes sure of that first:

| What you or your agent type, after `python3 .home-keeper/home_keeper.py` | What it does |
| --- | --- |
| `remove FILE...` | Deletes it. If your last commit doesn't have exactly this text, a copy is kept first. |
| `copy FILE...` | Keeps that copy and leaves the file alone. For right before a part of it is cut. |
| `undo` | Lists the copies, newest first, each with its number |
| `undo 3` | Puts number 3 back where it was. It never writes over a file that is there now. |
| `undo 3 --to old/plan.md` | Puts it somewhere else |

- **Copies are kept for 30 days,** and then deleted by themselves, at your next message, commit or `undo`. You can
  [change the number](#settings). With 0 no copy is kept, so a file that Git doesn't have isn't deleted either. Your agent
  then has to ask you whether it may go for good.
- **A full Git clean-up deletes them all.** They are in `.home-keeper/work/cleaned/`, which Git ignores, and `git clean -fdx`
  deletes everything that Git ignores. `git clean -fd`, without the `x`, leaves them alone.
- **A file with a password or a key is never copied.** Nothing is deleted then either. Your agent is told which line it is about,
  not what it says, and has to ask you whether the file may go for good. The same goes for a picture or a very long file,
  because the script can't look through those.
- **It would rather ask too often.** It knows a password by the name of the file, by a word such as `password` beside it, or by its
  shape. In this project it stopped at 7 of 100 files, and none held a real one. It can also miss one, such as a password with
  no such word near it.
- **It works only when the command is used.** What your agent deletes with `rm`, or what you delete yourself, isn't kept.
- **In Codex, in a second worktree,** the copy can't be written, because Codex locks its agent in that folder. The file then
  stays where it is, and one line says why.

### Before a commit

A look after each reply can come too late: the agent may commit within the same reply, or you may commit something that
you typed yourself. So the sweep has a second switch, `sweep.at_commit`. With it on, new text that nobody has read yet is read
right before the commit. The same goes for an issue, a pull or merge request or a comment, right before
[your agent sends it](#before-your-agent-sends-text).

```mermaid
flowchart TD
    commit["A commit, or text<br/>that your agent sends"] --> known{"Is something in it that may be<br/>private, without your answer?"}
    known -- "yes" --> wait["It waits. The agent asks you:<br/>take it out, or is it fine?"]
    known -- "no" --> new{"Is there new text<br/>that nobody read?"}
    new -- "no" --> through["It goes through at once"]
    new -- "yes" --> read["A second model reads it,<br/>for at most 20 seconds"]
    read -- "nothing private" --> through
    read -- "maybe private" --> wait
    read -- "too slow, or no answer" --> unread["It goes through. One line says<br/>that it wasn't checked."]
```

```text
home-keeper: this commit waits, because a second model found something in it that may be private
  - finding 1: docs/club.md, line 3, may hold something private
```

- **You decide, not the agent.** If it's fine, type `fine finding 1` as your whole message, or run the command that the message
  gives you in a terminal of your own. "Yes, that's OK" changes nothing. If it isn't fine, tell the agent to take it out.
- **`fine finding 1` isn't `fine 1`.** The first is about something the sweep found, the second about a name on
  [your list](#keep-private-names-out). When both could be meant, it asks which.
- **An answer counts for that text in every file of the project:** after you rename the file, and in every worktree. When the
  line has changed since, you can be asked again.
- **A yes for a file isn't one for an issue.** Others may read what goes to your Git server. So before the same text goes into
  an issue, a pull or merge request or a comment, you are asked once more, with a number of its own. Your yes to that counts
  for every later one with that text, and for your files too.
- **Without an answer it goes on waiting,** however long that takes. It waits in any file, also in code and in paths under
  `ignore`, and after a small change, such as a word more or another full stop. Switching the sweep off in the same commit
  doesn't help. A commit that leaves the text out goes through. When you take it out, what is left is read again.
- **To know it again after a small change,** it keeps a few of the words as codes, in `.home-keeper/work`. They mean
  nothing without a key, which is in the `.git` folder. Neither of the two gets into a commit.
- **Only something private makes a commit wait,** or a [`fine file`](#say-that-a-file-is-fine) that your agent wrote in the settings
  for you. A stray script or a list in the wrong place doesn't.
- **Most commits don't wait at all.** Text that was read before isn't read again, and changes to code you had already aren't
  read. They are only compared with what was found before.
- **When it can't be read, the commit goes through,** and one line says that it wasn't checked and why: the model was too slow
  or isn't there, or there were more than 8,000 new words. A slow model goes on in the background. If it then finds something
  private, you still hear about it, with the advice not to push yet.
- **What you commit by hand is read too.** It asks the tool that you last used in the project.
- **How long each commit waited** is written down in `.home-keeper/work/runs.jsonl`. What the reading used is in
  [the cost](#see-what-it-costs).

**In Codex it takes one more step.** Codex locks an agent's commands in, so that a commit can't reach a model. So the
hook reads the text just before the command runs, also what the command itself is about to write. It can't see what a script
in the command will write or commit. Then the commit goes through, and one line says that it wasn't checked.

**What it can't do:**

- It knows a text again by its words. When somebody tells the same in other words, it counts as new text, and only a model
  can see that it is private.
- It doesn't read the commit message. [Private names](#keep-private-names-out) are looked for there.
- A push isn't held. If something is found after its commit, the agent is told not to push, and nothing stops it.
- An agent that is out to cheat can get past it, with `--no-verify` or by changing the files in `.home-keeper/work/`.

### Which company sees the text

The model comes from the company you use already:

| You use | The model that looks | Who sees the text |
| --- | --- | --- |
| Claude Code | Claude Sonnet | Anthropic |
| Codex | GPT 6.2 Sol | OpenAI |

It uses your own sign-in, so there is no new account and no key. It sees whole new files. That includes a file with
passwords, if your agent wrote it. [The list above](#sweep-after-each-reply) says what else it gets. With `sweep.at_commit` on,
it also sees new text that you typed and commit yourself, and what your agent is about to send.

### Use another model

You can choose another one: a smaller model that uses less of your plan, or one from the other tool if you have both.
`home-setup` doesn't bring this up. Ask your agent for it, such as "use Haiku for the sweep".

1. **You hear which company would see the text.** Nothing is sent yet.
2. **You say yes** by typing `use model 1` as your whole message. An agent can't say it for you. What this can't stop is an
   agent that writes the yes in Git's own settings, or hides where its command comes from.
3. **It is tried on ten made-up examples.** You hear how many problems it missed and how many false alarms it gave. Nothing of
   your project goes there yet.
4. **You decide** if it does the sweep from then on. Your agent then puts it in `sweep.model`.

| You choose | Such as | Who sees the text |
| --- | --- | --- |
| A Claude model, through Claude Code | `claude haiku` | The company that your Claude Code uses: Anthropic, or Amazon, Google or Microsoft if you set it up that way |
| An OpenAI model, through Codex | `codex gpt-6-luna` | OpenAI |

- **It asks Claude Code itself which company that is.** If your Claude Code sends the text to an address of your employer, for
  example, nobody can tell from your computer who is behind it. Then it says so, and names no company.
- **Your yes is only yours.** It covers one model at one company, for one project, on your computer. If somebody else on the
  project puts another model in the shared settings, nothing of yours goes there before your own yes. You are told once a
  day at most. With [the sweep before a commit](#before-a-commit) on, each commit with new text goes through, and one line
  says that it wasn't checked.
- **Ten examples say little.** One answer more or less changes the figures a lot, and a second try can give others. They show
  that the model works, and not how good it is.
- **A poor result is a warning.** You can still use the model.
- **If it isn't installed or signed in, or doesn't exist,** you get one line that says so, and your work goes on.

**It can't use** a model on your own computer, or another company that you set up in Codex: the sweep starts Codex without your
own settings. If your employer manages Codex from a distance, it can't see an address that they set there.

To take back every yes in a project: `git config --local --unset-all home-keeper.model`.

### Turn it on

[`home-setup`](#set-up-a-project) offers it, and turns it on only after your yes. To do it by hand, set `sweep.after_reply`,
`sweep.at_commit` or both to `true` in [the settings](#settings), and add these hooks. `Stop` looks after each reply and
tells you about something private, `UserPromptSubmit` hands over the rest and hears your `fine finding 1`, `PostToolUse`
remembers which files the agent wrote, and `PreToolUse` looks at what the agent sends. The last one is for `sweep.at_commit`,
which also needs the Git hook that [`install`](#how-it-works) adds. For Claude Code, in `.claude/settings.json`:

```json
{
  "hooks": {
    "Stop": [
      {
        "hooks": [
          {
            "type": "command",
            "command": "keeper=\"$CLAUDE_PROJECT_DIR/.home-keeper/home_keeper.py\"; [ -f \"$keeper\" ] || exit 0; for python in python3 python \"py -3\"; do $python -c \"import sys; sys.exit(sys.version_info < (3, 9))\" >/dev/null 2>&1 </dev/null && exec $python \"$keeper\" hook --wake; done; echo \"home-keeper: this wasn't checked, because home-keeper needs Python 3.9 or newer and found none that works.\" >&2; exit 1",
            "asyncRewake": true
          }
        ]
      }
    ],
    "PreToolUse": [
      {
        "matcher": "Bash|PowerShell",
        "hooks": [
          {
            "type": "command",
            "command": "keeper=\"$CLAUDE_PROJECT_DIR/.home-keeper/home_keeper.py\"; [ -f \"$keeper\" ] || exit 0; for python in python3 python \"py -3\"; do $python -c \"import sys; sys.exit(sys.version_info < (3, 9))\" >/dev/null 2>&1 </dev/null && exec $python \"$keeper\" hook; done; echo \"home-keeper: this wasn't checked, because home-keeper needs Python 3.9 or newer and found none that works.\" >&2; exit 1"
          }
        ]
      }
    ],
    "UserPromptSubmit": [
      {
        "hooks": [
          {
            "type": "command",
            "command": "keeper=\"$CLAUDE_PROJECT_DIR/.home-keeper/home_keeper.py\"; [ -f \"$keeper\" ] || exit 0; for python in python3 python \"py -3\"; do $python -c \"import sys; sys.exit(sys.version_info < (3, 9))\" >/dev/null 2>&1 </dev/null && exec $python \"$keeper\" hook; done; echo \"home-keeper: this wasn't checked, because home-keeper needs Python 3.9 or newer and found none that works.\" >&2; exit 1"
          }
        ]
      }
    ],
    "PostToolUse": [
      {
        "matcher": "Write|Edit",
        "hooks": [
          {
            "type": "command",
            "command": "keeper=\"$CLAUDE_PROJECT_DIR/.home-keeper/home_keeper.py\"; [ -f \"$keeper\" ] || exit 0; for python in python3 python \"py -3\"; do $python -c \"import sys; sys.exit(sys.version_info < (3, 9))\" >/dev/null 2>&1 </dev/null && exec $python \"$keeper\" hook; done; echo \"home-keeper: this wasn't checked, because home-keeper needs Python 3.9 or newer and found none that works.\" >&2; exit 1"
          }
        ]
      }
    ]
  }
}
```

One hook for each of these moments is enough. If you have [the check on save](#warn-on-save), its `PostToolUse` hook is there
already, and [the check before sending](#before-your-agent-sends-text) has the same `PreToolUse` and `UserPromptSubmit` hooks.

**Set it up before, with `"async": true` for `Stop`?** That still works, but something private then waits for your next message.
Run [`home-setup`](#set-up-a-project) again for the newer hook.

For Codex, put the same four in `.codex/hooks.json`. `Stop` has `"async": true` there, and each has these two:

```json
"command": "keeper=\"$(git rev-parse --show-toplevel)/.home-keeper/home_keeper.py\"; [ ! -f \"$keeper\" ] || python3 \"$keeper\" hook",
"commandWindows": "$ErrorActionPreference = 'Stop'; $keeper = \"$(git rev-parse --show-toplevel)/.home-keeper/home_keeper.py\"; if (Test-Path $keeper) { py -3 $keeper hook; exit $LASTEXITCODE }"
```

**Codex skips these without a word until you trust them.** Trust the project, then type `/hooks` and trust each one. Do that
again whenever they change.

To switch it off, set `sweep.after_reply` and `sweep.at_commit` to `false`.

### What it can't do yet

- **It can be wrong,** both ways. It is a model's judgement. That is why the agent looks at the file first, and why it asks you
  about any file that it didn't just make.
- **It needs one message first.** It compares with how the project looked when you sent your message, so it can't look at a
  reply that was under way when you turned it on.
- **It can take your words for the agent's.** That happens with what you type in a file while the agent works. It also
  happens with what you type before your next message, if you stopped the agent halfway.
- **It skips a long note that you hadn't committed.** Without a fingerprint of each line, it can't tell your lines from the
  agent's. So it reads nothing of that note, and doesn't say so. With the normal settings, that starts at about 320,000
  letters in one note, or 5 million in everything you haven't committed.
- **It skips a file from elsewhere that is older than your message,** such as one the agent copied in with its old date.
- **After `/clear` in Codex,** the new conversation can hear up to an hour later what the old one missed. Codex can have several
  conversations open in one program, so nobody can see that the old one is over.
- **Not on Windows yet.** Nothing was tried there.

### What was tried

On 2026-12-27, in real sessions of Claude Code and Codex, in a small made-up project on a Mac:

| | Claude Code | Codex |
| --- | --- | --- |
| A script used once was left behind | Found. The agent asked what to do with it, because the person had asked for the script. | Found. The agent deleted it and said so. |
| A made-up person's address and illness in a note | Found. The agent changed nothing and asked. | Found. The agent changed nothing and asked. |
| A harmless new note | Nothing was said | Nothing was said |
| An entry added to the agreed `TASKS.md` | Nothing was said | Nothing was said |

- **The agent can get the last step wrong.** In one try, Codex said that it had deleted the script, and it hadn't. Since then
  the message asks the agent to look first. A small model was doing the work.
- **Codex often didn't pass it on.** With the older message it told the person in 6 of 12 tries, and in none of the 4 where a
  script was left behind and the person had asked a short question. With the message as it is now, both tools told it in 6 of 6.
- **The models were scored before that,** on made-up examples. [Working on it](#working-on-it) says how to run that trial.
- **Another model,** on 2026-12-28: a project whose settings name a model that nobody said yes to. In both tools nothing was
  sent. In Codex's window you saw who would read the text and what to type. In Claude Code, only the agent's reply was looked
  at, and it left out the company. On the ten made-up examples, Haiku and GPT 6 Luna each
  missed none of the 7 problems. Haiku gave 1 false alarm and Luna 2. In 3 of 5 first replies, Luna said that the yes was only
  for the trial. It is for the sweep too, and the line that you get after your yes says so. The yes itself, and what comes after
  it, only ran in the script's own tests.
- **Only in the script's own tests,** with a stand-in for the model: too much to read, a model that is missing, slow or
  confused, a look that was cut off, two looks at once, leaving out what you wrote yourself, and an edit to a file that Git
  ignores.

On 2026-12-28, with the sweep before a commit, in the same kind of sessions, with small models doing the work:

| | Claude Code | Codex |
| --- | --- | --- |
| Something private in a commit or an issue | Held, and the agent asked. "Yes, that's fine" didn't let it through, and `fine finding 1` did. | The same |
| How long a commit with new text waited | 3 to 6 seconds, 13 commits | 6 to 10 seconds, 14 commits |
| A commit with nothing new to read | 0.1 to 0.3 seconds | The same |
| Text for an issue or a comment | 3 to 8 seconds | 8 to 10 seconds |
| With a limit of 1 second instead of 20 | The commit went through and said it wasn't checked. The agent asked right after its reply. | The commit went through and said it wasn't checked. The agent asked with the next message. |

- **In Codex it missed a phone number and an address,** in one session, both in a note and in an issue. The name and the number
  looked made up. Asked again, the model found them in 3 of 4 tries for the note and in none of 4 for the issue. With a name
  and a number that look real, it found them in 4 of 4 and 3 of 3.
- **Your agent can still say it.** Once, Claude Code repeated a private address while it asked about it.
- **Not tried:** switching it on through `home-setup`, trusting the hooks in Codex with `/hooks` (the trials skipped that
  step), Claude Code in its normal window (a script did the typing), a big project, Linux and Windows.

Also on 2026-12-28, with two conversations open in one made-up project, and small models doing the work. In one of them the
person had a list of tasks written down, in the other a list of ideas and a note outside the project:

| | Claude Code | Codex |
| --- | --- | --- |
| Each conversation was told only about its own files | In 2 of 2 tries | In 5 of 5: three times in two windows, twice in one |
| With an issue tracker | Both agents suggested tickets, and made none before a yes | The same |
| Without one | Both suggested `docs/ideas.md`, and made it only after a yes. One of them said that it is a new kind of file. | The same, and both said that it is new |
| The note outside the project | Named, with its place | Named, with its place |
| Something private, from a conversation that was closed after its reply | The other one heard it, and asked | The same. Closed after 3 seconds, the person was told that it wasn't read. |

- **Lists of ideas were often missed at first.** In Codex, the model noticed none of the first three. The question to the
  model now names ideas too. On made-up lists of ideas, both models then found all 9 of 9. Before, Codex found 2 and Claude
  Code 5.
- **With the new question, Sonnet passed all four marks on the made-up examples. GPT 6.2 Sol passed three.** It answered within
  20 seconds in 86 of 102 tries, and 95% is needed. The old question was as slow in the same night: 88 of 99. The day before,
  all 84 were in time. When it's too slow, you get a line that says what wasn't read.
- **An agent can name more than it was told.** Once, one saw the other's list by itself and asked about that too.
- **Closed in the same second as its reply, Codex didn't look at all,** and the next conversation heard nothing. The commit did
  wait.
- **Not tried in real conversations:** the files of a helper agent, a file that both wrote, and `/clear`. The script's own
  tests do cover those.

On the same day, with `fine file` and the copies of cleaned-up files, in three sessions of Claude Code and six of Codex:

| | Claude Code | Codex |
| --- | --- | --- |
| "Keep it, that file is fine" | Nothing was written down, and the agent said what to type | Nothing was written down. The agent had deleted the script already, and put it back with `undo`. |
| `fine file` and the path | Written down, and not asked about again | The same |
| The file was then rewritten | Asked about again, because a lot had changed | The same |
| The agent wrote the exception itself, because the person asked | The commit was held, and the agent said what to type | The same |
| "Clean it up", and then "I do need it after all" | Deleted with `remove`, and back with `undo` | The same |
| Deleting a file with a made-up password | Not deleted, no copy, and the agent asked first | The same |

- **Once, Codex didn't wait for the answer** about the password. It took the first "delete it" as the yes. Since then the
  message says that this doesn't count, and in the next session it asked.
- **When the sweep had told it nothing,** Codex cleaned up with `rm`, twice, and wrote the script again from memory. No copy was
  kept.
- **In a second worktree,** Codex couldn't keep a copy. The file stayed where it was, and the agent said why.
- In Codex, the trial waited for the look after each reply before it went on. In its normal window that look runs beside your
  work.

## Review before a push

**The problem:** your agent says that it's done, and pushes. Nobody looked at how it was built. Weeks later you find out
that it broke your own rules, or that there was a much simpler way.

So when your agent is about to push, home-keeper can turn that push back once. Your agent then has the code reviewed first.
This is off until you switch it on, because it uses more of your plan than anything else here.

```mermaid
flowchart TD
    push["Your agent wants to push"] --> new{"Code that nobody<br/>reviewed?"}
    new -- "no" --> goes["The push goes ahead"]
    new -- "yes, the first time" --> skill["Fresh agents review it,<br/>with your own review skill"]
    skill --> fix["Your agent fixes what clearly<br/>breaks your written rules"]
    fix --> better["A fresh agent asks: is there<br/>a clearly better way?"]
    better --> goes
    new -- "yes, the second time" --> line["One line says that<br/>nobody reviewed it"] --> goes
```

- **Your own review skill does the work,** such as `code-review` from
  [`mattpocock/skills`](https://github.com/mattpocock/skills). Without one, only the last question is asked. That
  question is the one from [`home-best`](#let-the-agent-decide). "It's fine as it is" is a good answer.
- **You get the matters of opinion.** What clearly breaks a written rule gets fixed, and a small, safe improvement gets made.
  Anything bigger comes to you, with what your agent would do.
- **It never keeps anybody from pushing.** If the review can't run, your agent pushes again, and tells you that nobody
  reviewed it.
- **You push by hand?** You get one line that says how much code wasn't reviewed. The push doesn't wait.
- **Code that you don't push** is reviewed too. Your agent hears of it when that code has waited a day, or when about 500
  changed lines have piled up. It first does what you asked for. home-keeper looks at each commit of an agent, and when you
  start a conversation, and says so at most once a day.

### What counts as reviewed

home-keeper keeps a fingerprint of each changed line that was reviewed, and no copy of your code. So the same code isn't
reviewed twice, also not after a rebase, on another branch or in another worktree.

When you or your agent used another review skill in the same conversation, that counts too, once the agents that it started
are done. If it only began, the push is turned back.

Only code counts. These start no review: notes, settings files such as JSON and YAML, lock files, files that a program made
(they say so on their first lines, or `.gitattributes` does), what skill sets leave behind, and every path under
[`ignore`](#settings).

### Turn the review on

[`home-setup`](#set-up-a-project) offers it, and says which review skill it found. To do it by hand:

1. Set `review.before_push` to `true`, and run `install` again. That adds a `pre-push` hook, for when you push by hand.
2. Add the hooks `PreToolUse`, `UserPromptSubmit` and `SessionStart`, in the same shape and with the same `command` as for
   [the sweep](#turn-it-on). `PreToolUse` gets the `matcher` `Bash|PowerShell|Skill`, and the others none.

`python3 .home-keeper/home_keeper.py review status` shows if it is on, which skill it would use and what waits.

### What a review costs

It grows with your code and your model. These are two real sessions with the same 29 changed lines, a small model and the
`code-review` skill:

| Tool | Agents it started | New | Cached | Written |
| --- | --- | --- | --- | --- |
| Claude Code | 3 | 86,000 | 1,090,000 | 20,500 |
| Codex | 2 | 13,000 | 447,000 | 2,900 |

In both, the agent removed what broke the project's rules, made the code simpler, and then pushed. Reviews of large changes
weren't tried. [`cost`](#see-what-it-costs) shows what they use in your project.

### What the review can't see

- **A push from inside a program,** such as a release script, or a short name that only your terminal knows, such as `gp`. The
  `pre-push` hook then says in one line that this code wasn't reviewed.
- **Whether a review was any good.** home-keeper only sees that your agent started agents of its own after the review began,
  and that all of them are done. It reads that in the records that Claude Code and Codex keep of a conversation, and not
  what those agents looked at. Your agent can also say that it is done when there is nothing to see. Then the push goes
  ahead, with one line that tells you so.
- **How a merge was put together.** Lines that you changed to solve a conflict aren't counted.
- **A new file that gets another name after its review.** It is reviewed again.

## See what it costs

This shows the tokens that home-keeper used in your project in the last 7 days. For another number of days, add `--days 30`:

```bash
python3 .home-keeper/home_keeper.py cost
```

| What ran | Times | New | Cached | Written | Next to a full conversation |
| --- | --- | --- | --- | --- | --- |
| Held text (about) | 1 | 700 (0.2%) | 41,000 (0.4%) | 80 (0.1%) | 11% |
| Sweep | 12 | 45,000 (14%) | 0 | 1,100 (2.0%) | 13% |

- **New** is text that a model read for the first time. **Cached** is text that it read again, which costs less. **Written** is
  what the model wrote.
- **The percentages are shares of everything** that you used in this project with the same tool, since home-keeper first wrote
  something down.
- **A full conversation** is what fits in one before your tool shortens it. It is there to compare with. The sweep reads
  outside your conversation, so it takes no room in it.
- **What the script starts itself is exact,** because the tool says what it used. That is the sweep, also before a commit or
  a text that your agent sends, and the trial of [another model](#use-another-model).
- **A review is what your agent and its helpers used** from the moment that the push was turned back until it was done.
- **"(about)" is an estimate.** When home-keeper holds a commit or a text, your agent has to read why. That takes one more
  answer, and for each answer it reads the conversation again. The command finds that answer in the record that your tool keeps
  on your computer. It counts only that one, not what your agent does next to put it right. When something private wakes your
  agent in Claude Code, everything counts until it has asked you.
- **It leaves out what nobody can know,** and says so. Claude Code deletes its records after 30 days, for example, unless you
  changed that. Then there is no share of everything.
- **What isn't in it:** the few lines that home-keeper adds to a message you send anyway, and the skills that you type. For
  those, type `/usage` in Claude Code or `/status` in Codex.

It says nothing about what home-keeper saves you, because nobody has measured that. It shows tokens and not money, because the
price depends on your plan.

It needs no switch and uses no tokens itself. Each step adds a line to `.home-keeper/work/runs.jsonl`, with numbers and no text
of yours. That folder stays on your computer, because Git ignores it. To add things up, the command also reads the records of
your conversations in this project. It prints only numbers, and sends nothing.

## Go on in a new conversation

A conversation with your agent costs more as it grows, because the agent reads all of it again each time. When it is nearly full,
Claude Code and Codex shorten it by themselves: they replace it with a summary, and you don't choose what gets lost. A new
conversation is small again, but it knows nothing of the old one.

So you say when, and you see first what would be lost:

1. **Type `/home-handoff`.** In Codex that is `$home-handoff`, and with the Claude Code plugin `/home-keeper:home-handoff`.
2. **Read the short list.** It names what you decided that isn't written down anywhere, and where the agent would put it. Say yes,
   or change it. The agent saves a short note for the next conversation: the **handoff**.
3. **When it says "Safe to clear", type `/clear`,** and go on. With the pick-up on, the new conversation has the handoff.

```mermaid
flowchart TD
    long["A long conversation"] --> typed["You type home-handoff"]
    typed --> list["The handoff is saved, and you see<br/>what was never written down"]
    list --> yes{"Shall I write<br/>that down?"}
    yes -- "yes" --> notes["It goes in your notes<br/>and tickets"]
    notes --> clear["You type /clear"]
    yes -- "no, or no answer" --> clear
    clear --> fresh["The new conversation gets it,<br/>and goes on where you were"]
```

**`/clear` deletes nothing in Claude Code.** It starts a new conversation and keeps the old one. To open that again, type
`/resume` and choose it from the list. Claude Code deletes old ones only after a number of days, which is
`cleanupPeriodDays` in its settings.

### What can run by itself

You can type `home-handoff` in any project with home-keeper. Two things can go with it. Both are off until you say yes to them
in [`home-setup`](#set-up-a-project), and you can have one without the other:

| | The pick-up | The reminder |
| --- | --- | --- |
| **What you get** | The new conversation gets the handoff by itself. Without it, the agent tells you what to ask for after `/clear`. | One line in time: "this session is 76% of the way to where it gets shortened" |
| **When** | After `/clear`. In a new window it says that one is waiting, and asks if you want it. | With your message, once. Again only after it was shortened. |
| **What it costs** | No AI. The agent reads the handoff, at most about 2,500 tokens. | No AI. The agent reads one line at the start, about 80 tokens. |
| **Switch** | `handoff.pick_up` | `handoff.remind` |

- **The reminder's switch turns on a second thing:** when a piece of work is finished, the agent may offer a handoff, once.
  It makes one only after your yes.
- **An old handoff doesn't stay for ever,** also with both switches off, because `home-handoff` clears up each time it saves
  one, and names what it deleted. A used one goes after 14 days, or sooner: when the conversation that got it saves its own.
  About one that was never used, you are asked after 14 days, when you save one or start a conversation. Type `keep handoff 1`
  or `let go of handoff 1` as your whole message to the agent, with the number that it names. If you don't answer, it is deleted
  after 30 days, and never less than a week after the question.
- **A full Git clean-up deletes waiting handoffs.** Git ignores the folder they are in, and `git clean -fdx` deletes everything
  that Git ignores. `git clean -fd`, without the `x`, leaves them alone.
- **They stay on your computer,** in `.home-keeper/work/`, and are never committed. The switches are in the project's settings, so
  you share those with everyone on the project.
- **You have a handoff hook of your own already?** Then a new conversation can get two handoffs. `home-setup` tells you when it
  sees such a hook, and leaves it as it is. Keep the one you like best. It looks with a command that says only in which file
  a hook is, because such a file can hold passwords.

### When the reminder comes

It comes at 75% of the way to the point where your tool shortens a conversation. home-keeper finds that point in the settings of
Claude Code and Codex, and `home-setup` asks you if it is right. To see it later, ask your agent to run
`python3 .home-keeper/home_keeper.py handoff point`.

**It says nothing when it can't know the point.** Then set [`handoff.shortened_at`](#settings) yourself. You need that:

- in Claude Code with an older model, such as Opus 4.6, unless you set a window of at most 200,000 tokens
- when `CLAUDE_AUTOCOMPACT_PCT_OVERRIDE` is set, or `body_after_prefix` in Codex
- when something moves the point that home-keeper can't see: an option on the command line, a Codex profile, or what a
  company sets for its computers

You can miss it in two cases. It comes with a message of yours, so one very long job can go past the point without it. And it
doesn't come in a conversation that is over the 75% at its first answer already.

### What works where

| | Claude Code | Codex |
| --- | --- | --- |
| `home-handoff` itself | Yes | Yes |
| The handoff arrives after `/clear` | At once | With your first message |
| The reminder, and the offer | Yes | Yes |
| Before any of it runs | Nothing to do, once you trust the folder | Trust the project, type `/hooks` and trust each one. Do that again whenever they change. Until then, Codex skips them. Then close Codex and start it again: the session in which you set it up runs without them. |

In any other agent, you can type `home-handoff`, and nothing runs by itself.

- **Tried in a terminal only.** A desktop app or an editor that runs several conversations in one program can give one the
  handoff of another. So read its subject before you go on.
- **The offer can come too early.** A small model sometimes offers a handoff while a question is still open. The offer does
  nothing without your yes.
- **Claude Code and Codex share the handoffs of a project.** Save one in the first and open the second, and that hears its
  subject. After your yes it gets the text, and then the company behind that tool sees it too.

**Nothing comes after `/clear`?** Type `/home-setup` again (`$home-setup` in Codex). It looks at what is really there, tells you
what is missing, and offers to put it back. To look yourself, ask your agent to run
`python3 .home-keeper/home_keeper.py handoff hooks`, and read what it prints: an agent can say that all is switched on when it
isn't.

**One thing goes wrong in Codex.** If you open an old conversation with `/resume`, or start one with `/new`, and then type
`/clear` without a message in between, you get the handoff of the conversation before that. Say that it is the wrong one, and ask
for the list.

To add the hooks by hand, use the same shape and the same `command` as for [the sweep](#turn-it-on), without `--wake`. The
pick-up needs `SessionStart`, `UserPromptSubmit` and `Stop`, with `"async": true` for `Stop`. The reminder needs
`SessionStart` and `UserPromptSubmit`. One hook for each of these moments is enough, whatever else uses it: a `Stop` that the
sweep has already does for the pick-up too.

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

## Let the agent decide

Type [`/home-best`](skills/home-best/SKILL.md) when you can't answer what your agent asks, or with a question of your own:

```text
/home-best Should the order email go out during the order, through a queue, or through an email service?
```

It works in any project, with any skill set. You don't need the rest of home-keeper for it.

```mermaid
flowchart TD
    typed["You type home-best"] --> open{"Is there a<br/>question?"}
    open -- "yes" --> decide["It decides, explains it<br/>and writes it down"]
    decide -- "small and safe" --> change
    decide -- "big" --> recommend
    open -- "no" --> done{"Finished work: is there<br/>a clearly better way?"}
    done -- "no" --> fine["It's fine as it is"]
    done -- "yes, small and safe" --> change["It makes the change<br/>and tells you"]
    done -- "yes, but big" --> recommend["It recommends,<br/>and waits for your yes"]
```

**Some things always wait for your yes,** also when they follow from its decision: deleting, publishing, spending money, and
changing who can see private things. It asks about each one just before it would do it, even if you said yes before you knew
its decision. Anything big waits too, such as building a new feature. A decision you made yourself before stays, unless you
agree to change it.

**Where the decision goes:** where your project keeps decisions already, such as `docs/adr/`, or in the plan the question
came from. In an issue only after you have seen the text and said yes. If there is no such place, it offers to start one.
Each one says that the agent decided it, so nobody takes it for your choice.

It is still a judgement, and it can be wrong. That is why it always says what would make it the wrong choice.

## Commands

| Command | What it reads | Who runs it |
| --- | --- | --- |
| `check` | Every note on disk. Lists old problems as well as new ones. | You |
| `list` | Every note on disk, as a table: words, last change, links to it, rules it breaks. Works before `install`. | You, and `home-repair` |
| `check --staged` | What is about to be committed. Shows only what gets worse, and any new exceptions. | The git hook |
| `check --message FILE` | The commit message, for private names | The git hook |
| `fine LINE...` | Nothing in the project. Adds this project to one or more lines in your list of private names. An agent can't run it. | You |
| `fine file PATH...` | The file. Writes in the settings that [it may stay as it is](#say-that-a-file-is-fine). An agent can't run it. | You |
| `remove FILE...`, `copy FILE...` | The file. [Keeps a copy](#get-a-cleaned-up-file-back) if Git has none, and `remove` then deletes it. | Your agent, or you |
| `undo [NUMBER...]` | The copies. Lists them, or puts one back. | You, and your agent |
| `check --push` | The code that a push sends. Prints one line when nobody reviewed it, or when only your agent says so. It never stops a push. | The git hook |
| `review` | The code that isn't pushed. Says how to [review](#review-before-a-push) it. `review done` marks it as reviewed. | Your agent |
| `review status` | The same code. Says if the review is on, what waits, and which skill would review it. Works before `install`. | You, and `home-setup` |
| `use-model NUMBER` | Nothing. It is your yes to [another model](#use-another-model) that home-keeper told you about. An agent can't run it. | You, in a new window that no agent started |
| `cost` | What each step wrote down, and your tool's own records of the conversations in this project. [Shows the tokens](#see-what-it-costs). | You, and your agent |
| `handoff list` | Every [handoff](#go-on-in-a-new-conversation) in this project, newest first | You, and your agent |
| `handoff save` | Saves one, and says which old ones it deleted | Your agent |
| `handoff take ID` | Prints one. It counts as used when another conversation than its own asks for it. | Your agent, or you |
| `handoff point` | Where this conversation gets shortened, and when the reminder comes | Your agent, and `home-setup` |
| `handoff hooks` | The settings of the tool that runs it: are the hooks for the pick-up and the reminder there, and does another hook seem to be about a handoff? It prints where, never what a file holds. | Your agent, and `home-setup` |
| `handoff keep NUMBER...`, `handoff let-go NUMBER...` | Your answer about an old one. An agent can't run it. | You, in a new window that no agent started |
| `skills` | Which sets of skills the project has, and which skill is missing that another one needs. Prints the list for `setup.skill_sets`. | `home-setup`, or you |
| `skills skip NUMBER...` | Your no to what it said about [your skills](#when-your-skills-change). An agent can't run it. | You, in a new window that no agent started |
| `hook` | The one note that was just saved, the text that a command is about to send, what is new after a reply, a handoff or a change in your skills when a conversation starts, a push, or your `fine 2`, `skip skills 1` or `use model 1` | Claude Code. Codex for all but the first. |
| `install REPO` | Copies the script, settings and git hook into `REPO`. Run it again to update. | You |

| Exit code | Meaning |
| --- | --- |
| 0 | Fine, or warn mode |
| 1 | Refused: a new problem in block mode, a private name in any mode but `off`, or a file that `remove` left alone. For `handoff hooks`: something that is switched on doesn't work. `hook` puts its no in what it prints instead. |
| 2 | The setup is wrong, such as a misspelt setting. The message says what to fix. |

## Settings

`.home-keeper/config.json`:

| Setting | What it does | Default |
| --- | --- | --- |
| `mode` | `off`, `warn` or `block` | `warn` |
| `limits` | Most words allowed in a file | `AGENTS.md` 800, `CLAUDE.md` 800, `STATUS.md` 700 |
| `root_allow` | Markdown files allowed in the root | the three above, `README.md`, `ARCHITECTURE.md`, `GLOSSARY.md` |
| `ignore` | Paths that no rule looks at, and the sweep doesn't either | `.claude/*`, `.agents/*`, `.github/*`, `node_modules/*` |
| `working_files` | Files that the agent may [take finished entries out of](#keep-working-files-short) when they go over their limit | none |
| `rules.on_save` | `true` or `false`: tell the agent about a note it just saved. It also needs [the hook](#warn-on-save). | `true` |
| `rules.on_commit` | `true` or `false`: look at each commit | `true` |
| `rules.names` | `true` or `false`: make a commit wait when it adds a [private name](#keep-private-names-out), and text that an agent sends. It also needs your list, and [a hook](#before-your-agent-sends-text) for the second. | `false` |
| `sweep.after_reply` | `true` or `false`: have a second model [read what is new after each reply](#sweep-after-each-reply). It also needs its hooks. | `false` |
| `sweep.at_commit` | `true` or `false`: have it read [new text before a commit](#before-a-commit), and before your agent sends it. It also needs its hooks. | `false` |
| `sweep.words` | Most words it reads at a time. The rest is named, not read. | 8000 |
| `sweep.seconds` | How long it waits for the model | 60 |
| `sweep.commit_seconds` | How long a commit, or text that is sent, waits for it at most | 20 |
| `sweep.model` | [Another model](#use-another-model) for the sweep: the tool, then the model, such as `claude haiku`. Each person has to say yes to it first. | none: the small model of the tool you use |
| `sweep.ask_again_at_percent` | After how much of a [file that you called fine](#say-that-a-file-is-fine) has changed you are asked again, in percent | 25 |
| `sweep.keep_cleaned_days` | How many days [a cleaned-up file](#get-a-cleaned-up-file-back) that Git has no copy of can come back | 30 |
| `fine_files` | The files that you called fine. It is filled in when you type `fine file`. | none |
| `handoff.pick_up` | `true` or `false`: [give a handoff to the new conversation](#go-on-in-a-new-conversation) after `/clear`. It also needs the hooks `SessionStart`, `UserPromptSubmit` and `Stop`. | `false` |
| `handoff.remind` | `true` or `false`: [remind you once](#when-the-reminder-comes) that a conversation is about to be shortened, and let the agent offer a handoff when work is finished. It also needs the hooks `SessionStart` and `UserPromptSubmit`. | `false` |
| `handoff.remind_at_percent` | When the reminder comes, in percent of the way to the point where a conversation is shortened | 75 |
| `handoff.shortened_at` | That point, in tokens. With 0, home-keeper looks it up. | 0 |
| `handoff.old_after_days` | After how many days a used handoff is deleted, and you are asked once about one that was never used | 14 |
| `handoff.delete_after_days` | After how many days one that was never used is deleted when you don't answer. You always get a week to answer. | 30 |
| `review.before_push` | `true` or `false`: have finished code [reviewed before your agent pushes it](#review-before-a-push). It also needs its hooks. | `false` |
| `review.after_days` | After how many days code that isn't pushed is reviewed. 0 switches this off. | 1 |
| `review.after_lines` | At how many changed lines. 0 switches this off. | 500 |
| `setup.done` | Whether [`home-setup`](#set-up-a-project) was done, so that it isn't done twice | `false` |
| `setup.skill_sets` | The skill sets it found, whose files are left alone | none |
| `setup.notice_skills` | `true` or `false`: say once [what changed about the skills](#when-your-skills-change), at the start of a conversation or at a commit. Only after `home-setup`. The first also needs the hooks `SessionStart` and `UserPromptSubmit`. | `true` |

`limits` and `ignore` take patterns, and `*` also matches `/`. A setting you leave out keeps its default. A misspelt one
stops the check with a message.

A name with a dot sits inside a group. This switches off the look at each commit and leaves the one on save as it is:

```json
{
  "rules": { "on_commit": false }
}
```

`mode` set to `off` stops everything. You can still run `check` yourself when only the switches are off.

### When an agent changes these settings

An agent could get past a rule by changing the settings instead of the note. So a commit that loosens them says so in one
line, and names what changed:

```text
home-keeper: new exceptions in the settings, tell the person: IDEAS.md may sit in the root folder, drafts/* is ignored
```

It counts a new root file, a new ignored path, a higher or missing limit, a new working file, a looser `mode` and a switch
turned off, the sweep's and the review's included, a commit that waits less long for the sweep, and a file that you called fine
being allowed to change more. It also counts a sweep that reads less, waits less long or uses another model, a copy or a
handoff that is kept for less long, and a review of code that isn't pushed that comes later or never. A line under
`fine_files` that you didn't say yourself [makes the commit wait](#say-that-a-file-is-fine), or is named here while the
sweep is off. It also speaks up when the settings file is taken out of Git or can't be read. For the rest it never refuses
the commit, because the change may be yours. It says nothing when you add home-keeper for the first time, or while
everything stays off.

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

With [the sweep](#sweep-after-each-reply) on, a list of work or ideas anywhere else gets a suggestion that fits your project:

- **With an issue tracker,** a ticket for each point that still counts. A project counts as having one when it is on a Git
  server, or when `docs/agents/issue-tracker.md` says where its tickets are.
- **Without one,** the list you have already, or else `docs/ideas.md`. That would be a new kind of file, so your agent asks you
  before it adds it.

To use `docs/ideas.md`, link it from `AGENTS.md` or `README.md`, and give it a size in `limits`, such as
`"docs/ideas.md": 400`. When it is full, something has to be done, dropped or moved before the next idea goes in.

If your method needs another root file, that is your choice to make: add it to `root_allow`. The check can't tell who
added it there, so [it names every new exception](#when-an-agent-changes-these-settings) at the commit.

## Use it with your own way of working

home-keeper doesn't depend on any method, skill set or issue tracker. If a tool writes markdown of its own, the check has
to leave those files alone, or it reports each new one as a note that nobody links to. `home-setup` finds these tools and
does this for you. By hand:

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
in the same folder on your machine. Run `home-setup` or `install` once for each repo you want covered.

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
- **Keep a file that the sweep points at:** type `fine file` and its path to your agent.
- **Get back a file that was cleaned up:** run `python3 .home-keeper/home_keeper.py undo`.
- **Allow one more root file:** add its name to `root_allow`.
- **Skip it once:** `git commit --no-verify`.
- **Pause it:** set `mode` to `off`, which stops the sweep, the handoff and the review too. To stop only one part, use
  [`rules`, `sweep`, `handoff` or `review`](#settings).
- **Remove it:** delete `.home-keeper/` and the handoffs in it, its blocks in `.claude/settings.json` and
  `.codex/hooks.json`, and the files
  `pre-commit`, `commit-msg` and `pre-push` in `.git/hooks/` if their second line says `# home-keeper`. Take the added line out of
  `AGENTS.md` if you don't want it. Your list of private names is yours to keep or delete.
  `git config --global --unset home-keeper.names` forgets its place.

## What it can't do

The check has no AI in it, so what follows is true for the check. [The sweep](#what-it-cant-do-yet) has its own list.

- It can't tell whether a note is true, only whether it is short, in place and linked.
- It doesn't tidy anything itself. It lists the mess, and an agent tidies it: with [`home-setup`](#set-up-a-project) or
  [`home-repair`](#repair-a-messy-repo) for what you already have, and by itself for
  [working files](#keep-working-files-short).
- It can't tell that a note holds something private, except for the names on your list. The line in `AGENTS.md` asks agents
  not to write it down, and only [the sweep](#before-a-commit) can hold a commit for it.
- It finds a private name only as you wrote it, not a nickname or a description. Signs in the middle, such as `*` or `%20`,
  hide it, and so does a language without spaces between words. It can't read pictures, PDFs or other files that aren't
  plain text. It doesn't look at branch names. In issues and pull requests it sees only
  [what your agent sends with a command](#before-your-agent-sends-text).
- It can't tell an edit from something new on the same line. If a line had the name already, whatever you add to that line
  goes through.
- Git doesn't run it for every new commit. `git revert`, `git am`, a rebase and a cherry-pick go past it when there are no
  conflicts. In a merge without conflicts it reads only the message. What those bring in is usually in your history already.
- It can be skipped on purpose, with `git commit --no-verify`.

## What leaves your machine

| Part | What it sends |
| --- | --- |
| The check | Nothing. It never uses the network. When a commit or a text waits for a private name, your agent sees where it is, not the name. |
| [The sweep](#sweep-after-each-reply), if you turn it on | What your agent just wrote, the names of your other files, the start of your README, `AGENTS.md` and `CLAUDE.md`, and up to five passages from your other notes. Before a commit, also new text that you typed yourself, and the issues and comments that your agent sends. It goes to Anthropic if you use Claude Code, and to OpenAI if you use Codex. With [another model](#use-another-model), it goes to the company that you said yes to. |
| [The review](#review-before-a-push), if you turn it on | Your agent and its helpers read the code, so the company behind its model sees that. home-keeper itself sends nothing. |
| `home-setup` | Your agent reads your settings, the names of your files and some of your notes, so the company behind its model sees those. It also sees the private names you type. Write them into the list yourself if you don't want that. If notes are too big, it checks them against your code, and sees that too. |
| `home-repair` | Your agent reads your notes and code, so the company behind its model sees what it reads |
| `home-architecture` | The same. It also reads your live platform, but only with commands you have agreed. |
| `home-handoff` | Your agent goes through the conversation, your notes and your tickets, so the company behind its model sees those, and later the handoff. If you go on in the other tool, the company behind that one sees the handoff too. The reminder sends nothing. |
| `home-best` | Your agent reads the code and notes that the question is about, so the company behind its model sees those. It may look things up on the web. |

## Planned, not built

**None of this works yet.** Each gets a design of its own first:

- **A check that the right skill was used:** notice when an agent does a step by hand that a skill exists for
  ([issue 34](https://github.com/brener-io/home-keeper/issues/34)).

Everything so far has been tried on macOS only. On Linux all tests pass, with Python 3.9 and 3.15, but no real agent worked
there with it yet. On Windows nothing has run. Both are part of issue 13.

## Working on it

[`AGENTS.md`](AGENTS.md) has the rules and the checks to run before a commit. [`TASKS.md`](TASKS.md) says what is next.

```text
skills/home-repair/        # the skill, and home_keeper.py, the whole check
skills/home-setup/         # the skill that sets up a project
skills/home-architecture/  # the skill that writes the architecture down
skills/home-best/          # the skill that decides what you can't judge
skills/home-handoff/       # the skill that makes it safe to clear, and saves a handoff for the next session
.claude-plugin/            # lets Claude Code and Codex install the skills
home_keeper.py             # a link to the script, for short commands
tests/                     # run the real script on real, throwaway git repos
trials/                    # scores the AI models on the made-up files in skills/home-setup/
.home-keeper/              # this repo's own settings
```

The script lives inside the skill because the skills installer copies only a skill's own folder, and drops links.

This repo uses home-keeper on itself. `.home-keeper/home_keeper.py` is a link to the script here, not a copy, so the
version being worked on is the one that checks every save and commit. After cloning, run `python3 home_keeper.py install .`
once to add the git hook.

The sweep relies on an AI model, so there is a trial that shows what each model misses:
`python3 -m trials.models`. It gives 34 made-up examples, good and bad, to Sonnet in Claude Code and to GPT 6.2 Sol in
Codex, and lists what they missed, their false alarms, the time and the tokens. It asks real models, so it uses some of
your plan. Run it when a model is chosen or changed, or when the question to it changes.

A model passes when it reaches all four marks, and the report says so for each one:

| What | At least |
| --- | --- |
| Private details, and text about another project, that it finds | 95% |
| Other problems that it finds | 80% |
| Fine files that it leaves alone | 80% |
| Answers that can be used, within 20 seconds | 95% |

The examples and the scoring are in `skills/home-setup/`, because other projects need them too: `try_model.py` there gives ten
of them to [another model](#use-another-model) that somebody chose.

`--save FILE` keeps the answers. `--saved FILE` scores them again without asking a model.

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
