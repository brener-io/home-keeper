# Set up a project

With a new tool, you often can't tell what it will change, or what it will do by itself later. So HomeKeeper's setup looks at
your project first. It shows you what it would do, and changes nothing before you say yes.

A **project** is a folder with work that belongs together, such as a website, on which an AI helper works with you. You do the
setup once for each project, after you [installed HomeKeeper](install.md):

1. Open your helper in the folder of the project. In a terminal, a window for typed commands, type `cd`, a space, and the place
   of that folder, such as `cd ~/my-shop`. Then type `claude` or `codex`.
2. Type `/home-keeper:home-setup` in Claude Code, or `$home-keeper:home-setup` in Codex. Did you install it with `npx`? Then
   leave out `home-keeper:`.

Where this page says "type `home-setup`", it means that line.

These words come back on this page:

| Word | What it means |
| --- | --- |
| **Note** | A text file in your project whose name ends in `.md`. Your helper reads notes to know how your project works. |
| **`AGENTS.md`, `CLAUDE.md`** | The notes with your rules, which your helper reads at the start of every conversation |
| **Git** | A free program that remembers every saved step of your project |
| **Commit** | One such saved step |
| **Ticket** | One task on a list of tasks, usually on a website, such as GitHub's issues |
| **Limit** | How many words a note may have, such as 800 for `AGENTS.md` |
| **Skill** | A written instruction that teaches your helper one job, such as `home-setup` |

## What setup asks

```mermaid
flowchart TD
    look["It looks at your project,<br/>and changes nothing"] --> show["It shows you<br/>its plan"]
    show --> right{"Is this right?"}
    right -- "no" --> stop["Nothing changes"]
    right -- "yes" --> write["It does what<br/>the plan says"]
    write --> extras["It offers four extras,<br/>one at a time"]
```

First you get one message, the plan. It has a small drawing of your folders and a table of what will run by itself. Is something
in there unclear? Ask your helper. The plan ends with two questions:

1. **Is this right?** You can say yes, say no to one row of the table, or ask for a change.
2. **Which names must stay out of this project?** A client's name, for example. "None" is a fine answer. What you type goes to
   the company behind your helper, so you can also write the names yourself, in a file outside the project. The plan says which
   one. [More about private names](everything.md#keep-private-names-out).

Some projects get one more question:

- **Is a skill missing** that another skill needs? It asks if it may install that one.
- **Is there a list of open work,** and does your project have tickets too? See [Two lists of work](#two-lists-of-work).

**Read one row of the table with care,** if it is there: your helper takes finished entries out of files such as `STATUS.md`. A
yes to the plan means that it does this later without asking each time.
[How that works](everything.md#keep-working-files-short).

## What it changes

After your yes, your project gets:

- **A folder `.home-keeper`,** with a copy of HomeKeeper's program and its settings.
- **Two small files in Git's own folder.** They make Git run HomeKeeper's checks at each commit.
- **A few lines in your helper's settings for this project,** `.claude/settings.json` or `.codex/hooks.json`. Such a line is
  called a **hook**. It makes your helper run HomeKeeper at certain moments. Your own settings, for all your projects, aren't
  opened for this.
- **Up to three lines in your rules.** One asks your helper to leave out private details. If your project has no tickets, one
  says where ideas go. If it has **tests**, which are automatic checks of a program, and no rule about when to run them, one
  says to run only those of what changed, and all of them before the work is handed in.
- **The files that are missing:** `AGENTS.md` if you have no rules yet, and a one-line `CLAUDE.md` for Claude Code, which
  doesn't read `AGENTS.md` by itself. Without tickets or a list of ideas, also `docs/ideas.md`.

**Are some notes too long?** Then the plan says how to shorten them, and the same yes covers it. All of the setup then goes on a
separate branch, a version of the project beside the main one, so you can read it first. When it is good, ask your helper to
merge it, which makes it the real one. A second helper, starting fresh, looks for facts that got lost. For the other messy
notes, type `home-repair` afterwards.

**What you have stays:** settings that you filled in before, the hooks that are there already, and the files that
[other tools](#use-it-with-your-own-way-of-working) write. If another program has a file in Git's folder already, that file gets
one extra line, and the plan says so.

At the end, it offers to commit all this. Do you want to be rid of it later? [How to remove it](everything.md#everyday-jobs).

## What stays off until you say yes

The checks from the plan are free and use no AI. There are four extras, and each one gets a message and a yes of its own:

| Extra | What it does | What it costs |
| --- | --- | --- |
| [A note for the next conversation](everything.md#go-on-in-a-new-conversation), and a reminder to write it | You start fresh, and your helper knows where you were | Nothing, apart from reading the note |
| [A second AI model that reads along](everything.md#sweep-after-each-reply) | It points at private details and things that don't belong | Some of the AI use in your subscription, each time. The message names the company that sees the text. |
| [A review of finished code](everything.md#review-before-a-push) | Other helpers check the code before it is sent to the place where you share it | The most AI use of all four |
| [A copy that stays up to date](install.md#the-copy-in-your-project) | A newer HomeKeeper takes the place of the older one | Nothing |

"No extras" skips them all. If you want one later, ask your helper for it.

**In Codex, one thing is left for you.** Codex skips new hooks until you trust them, and doesn't tell you. Type `/hooks`,
approve each one, and then close Codex and open it again. Setup reminds you at the end.

## What you see afterwards

HomeKeeper mostly warns, and stops almost nothing. This is what you can see at a commit:

```text
home-keeper: warning only
  - AGENTS.md is 904 words, limit 800. Cut what is finished or no longer true.
  - IDEAS.md is not on the list of notes allowed in the root folder.
  - docs/old-plan.md: no other note links to it, so nobody will read it. Link it or delete it.
```

The root folder is the top folder of your project. You don't have to solve this yourself: ask your helper to do it. To see
everything that breaks a rule, also what was there before, type this in a terminal, in the folder of your project:

```sh
python3 .home-keeper/home_keeper.py check
```

- **Only something private holds up a commit,** until it is out or you say that it is fine there. That is a name on your list,
  or something that the second model found, if you switched that on.
- **Do you want the other problems to stop a commit too?** Set `mode` to `block` in `.home-keeper/config.json`, the file with
  [the settings](everything.md#settings). What was wrong already never stops one, unless it gets worse.

## Somebody else on the same project

Commit the files that setup made. The others then get HomeKeeper's program and its settings together with your other work. Git
doesn't pass on everything, so each of them does this once on their own computer:

1. [Install HomeKeeper](install.md).
2. Open the project and type `home-setup`. It sees that the project is set up, and asks only about what is missing there, such
   as the check at each commit and their own list of private names.
3. In Codex, approve the hooks, as above.

You do the same on a second computer of your own. Some projects use a program that shares Git's checks with everybody, such as
Husky. There, the check at each commit comes along by itself.

**The switches are shared too.** An extra that you switched on is on for everybody, also when it uses their subscription. So
tell them.

**Set up long ago?** Type `home-setup` again. It offers to renew what is older and to add what is missing. An extra that you
turned down doesn't come back, only one that is new.

The rest of this page is for later. Look something up when you need it. Where it tells you to change a setting, you can ask your
helper to do that.

## When your skills change

A skill can need another skill. If that one isn't there, your helper goes on without it. And if you add or remove a **skill
set**, which is a group of skills from one maker, HomeKeeper's settings no longer fit.

So HomeKeeper compares the two when a conversation starts and at each commit. It tells you each thing once on each computer. In
this example, `bake` and `knead` are made-up skills:

```text
home-keeper: about the skills in this project:
- 1: the skill knead isn't here, and bake needs it. bake came from maker/bread.
Type /home-setup to put it right, or "skip skills 1" to leave it.
```

- **To put it right,** type `home-setup`. It installs a skill only after your yes.
- **To leave it,** type `skip skills 1` as your whole message. Your helper can't say it for you, and it counts only for you, on
  this computer. To take back every such no, type `git config --unset-all home-keeper.skip-skills` in a terminal.
- **It can miss a skill,** because it names only what is certain. It leaves out what came as a plugin, an add-on of your helper.
- **It is free and uses no AI.** To switch it off, set `setup.notice_skills` to `false` in
  [the settings](everything.md#settings).

The other home skills look too. In a project without setup, they offer it once, and go on if you say no.

## Where ideas and tasks go

A list of ideas such as `TASKS.md` only grows, because nobody takes finished work out. So each kind of note gets one place:

| What you want to write down | Where it goes |
| --- | --- |
| Work to do, or an idea | A ticket, which leaves the list when it is closed |
| The same, in a project without tickets | One short list, such as `docs/ideas.md` |
| A decision, and why | The folder `docs/adr/`, one short file for each |
| A rule for your helper | `AGENTS.md` |
| How your project fits together | The folder `docs/architecture/` |
| Something else | Your helper asks you first |

- **With [the second model](everything.md#sweep-after-each-reply) on,** a list in another place gets a question: may its open
  points go to the right place? Nothing moves before your yes.
- **Does your project have tickets?** HomeKeeper thinks so when it is on a Git website such as GitHub, or when the note
  `docs/agents/issue-tracker.md` says where the tickets are.
- **Give `docs/ideas.md` a limit** if you add it yourself, such as `"docs/ideas.md": 400` under `limits` in the settings, and
  link it from `AGENTS.md` or `README.md`. When it is full, something has to go before the next idea goes in. Setup does both
  for you.
- **Do you need another note in the root folder?** Add its name to `root_allow` in the settings. HomeKeeper can't see who did
  that, you or your helper, so the next commit [names it](everything.md#when-an-agent-changes-these-settings).

### Two lists of work

If your project has tickets and also a `TASKS.md`, one of them is soon out of date. Setup asks about that once.

- **Yes:** you see every ticket before it is made, with private details left out. The list goes when all its open work is in a
  ticket or dropped. What you want to keep in it stays.
- **No:** the list stays, and you aren't asked again. An older copy of HomeKeeper in your project can't remember that no, and
  setup tells you so.
- **Not now:** setup asks again next time.

## Use it with your own way of working

Some tools and sets of skills write many notes of their own. HomeKeeper has to leave those alone, or it warns about each one.
Setup finds these tools and does that for you. To do it yourself, add their folders to `ignore` in
[the settings](everything.md#settings):

| You use | Add to `ignore` |
| --- | --- |
| [Spec-Kit](https://github.com/github/spec-kit) | `specs/*` and `.specify/*` |
| [Matt Pocock's skills](https://github.com/mattpocock/skills), with GitHub issues | nothing |
| Matt Pocock's skills, with tickets as files | `.scratch/*` |
| Another tool that writes notes | the folder that it writes to |

Your list takes the place of the usual one, so keep what is in there. For Spec-Kit it becomes:

```json
{
  "ignore": [".claude/*", ".agents/*", ".github/*", "node_modules/*", "specs/*", ".specify/*"]
}
```

Do this before you set `mode` to `block`. HomeKeeper checks nothing in such a folder, so a mess in there stays a mess.

## Projects with several repos

A **repo** is one folder that Git keeps the history of. Some projects have several, such as one for the website and one for the
app. Each repo is set up by itself, even when they are in one folder:

```mermaid
flowchart TD
    skills["HomeKeeper's skills<br/>on your computer"] -- "home-setup" --> one["Website<br/>its own copy<br/>and settings"]
    skills -- "home-setup" --> two["App<br/>its own copy<br/>and settings"]
```

So one can stop a commit while the other only warns. Start with the messiest one, and do the next when that has settled.

**Several projects in one repo?** Set it up once, in the root folder. The usual limits count only for the `AGENTS.md` and
`CLAUDE.md` there. For those in other folders, add a line such as `"*/AGENTS.md": 800` to `limits`.

## Where to go next

- [Clean up all your notes](everything.md#repair-a-messy-repo), if setup said that there is more to tidy.
- [How it works](everything.md#how-it-works), with the rules that your notes have to follow.
- [Every setting](everything.md#settings).
- [Back to the front page](../../README.md).
