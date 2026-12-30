# Set up a project

[Back to the front page](../../README.md)

With a new tool, you often can't tell what it will change, or what it will do by itself later. So HomeKeeper's setup looks at
your project first. It shows you what it would do, and changes nothing before you say yes.

A **project** is a folder with work that belongs together, such as a website, on which an AI helper works with you. You do the
setup once for each project, after you [installed HomeKeeper](install.md):

1. Open your helper in the folder of the project. In a terminal, a window for typed commands, type `cd`, a space, and the place
   of that folder, such as `cd ~/my-shop`. Then type `claude` or `codex`.
2. Type `home-setup`, [the way your helper wants it](install.md#type-the-name-of-a-skill).

**Would you rather see the result first?** You can [try it in a separate
folder](settings-and-commands.md#try-it-before-you-decide), and compare that with your own.

**A few words first:**

- **Note:** a text file whose name ends in `.md` or `.mdx`, which tells your helper about your project. It reads
  `AGENTS.md` or `CLAUDE.md`, the notes with your rules, at the start of every conversation.
- **Git:** a free program that remembers every saved step of your project. Such a step is a **commit**.
- **Ticket:** one task on a list, usually on a website, such as GitHub's issues.
- **Skill:** a written instruction that teaches your helper one job, such as `home-setup`.

## What setup asks

```mermaid
flowchart TD
    look["It looks at your project,<br/>and changes nothing"] --> show["It shows you<br/>its plan"]
    show --> right{"Is this right?"}
    right -- "no" --> stop["Nothing changes"]
    right -- "yes" --> write["It does what<br/>the plan says"]
    write --> extras["It offers four extras,<br/>one at a time"]
```

First you get the plan, because a tool that you don't understand soon gets switched off. It has a small drawing of your folders,
and a table of what will run by itself. Is something unclear? Ask your helper. The plan ends with two questions:

1. **Is this right?** You can say yes, say no to one row of the table, or ask for a change.
2. **Which names must stay out of this project?** A client's name, for example. "None" is a fine answer.
   [More about private names](private-names.md), also if you don't want to type them to your helper.

It can also ask if it may install a skill that another one needs, and what to do with [two lists of work](#two-lists-of-work).

**Read one row of the table with care,** if it is there: your helper takes finished entries out of files such as `STATUS.md`. A
yes to the plan means that it does this later without asking each time.
[How that works](clean-up-notes.md#keep-working-files-short).

## What it changes

After your yes, your project gets:

- **A folder `.home-keeper`,** with a copy of HomeKeeper's program and its settings. Later it can get a folder `work` inside,
  with old notes and copies that you may want back. That one stays on your computer.
- **Two small files in Git's own folder,** and a third with the review of finished code. They make Git run **home-check**, the
  part of HomeKeeper that looks at new work by itself. If another program has such a file already, that one gets an extra line,
  and the plan says so.
- **A few lines in your helper's settings for this project,** `.claude/settings.json` or `.codex/hooks.json`. Such a line is
  called a **hook**. It makes your helper run HomeKeeper at certain moments. Your own settings, for all your projects, stay as
  they are. HomeKeeper only looks there for a hook of another tool that also passes on a summary to a new conversation.
- **Up to three lines in your rules.** One asks your helper to leave out personal details and other projects. If you have no
  tickets, one says where ideas go. If you have **tests**, which are automatic checks of a program, and no rule about when to
  run them, one says to run only those of what changed, and all of them before the work is handed in.
- **The files that are missing:** `AGENTS.md` if you have no rules yet, and a one-line `CLAUDE.md` for Claude Code, which
  doesn't read `AGENTS.md` by itself. Without tickets or a list of ideas, also `docs/ideas.md`.

**Are some notes too long?** Then the plan says how to shorten them, and the same yes covers it. All of the setup then goes on a
**branch**, a version of the project beside the main one, so you can read it first. When it is good, ask your helper to merge
it, which makes it the real one. A second helper, starting fresh, looks for facts that got lost. For other messy notes, type
[`home-repair`](clean-up-notes.md) afterwards.

**What you have stays:** settings that you filled in before, other hooks, and the files that
[other tools](#use-it-with-your-own-way-of-working) write. At the end, it offers to commit all this. Do you want to be rid of
it later? [Take it out](when-something-goes-wrong.md#take-it-out).

## What stays off until you say yes

With only the plan, home-check watches [four rules](how-it-works.md#the-four-rules). That is free and uses no AI, and mostly you
only [get a warning](how-it-works.md#what-happens-when-a-note-breaks-a-rule). There are four extras, and each gets a yes of its
own:

| Extra | What it does | AI use |
| --- | --- | --- |
| [The handoff](new-conversation.md), a short text for the next conversation, and a reminder to make it | You start fresh, and your helper knows where you were | Only reading that text |
| [The sweep](check-after-each-reply.md), a second AI model that reads along | It points at private details and things that don't belong | Some, each time |
| [The review](check-after-each-reply.md#before-a-push) of finished code | Other helpers check the code before it is shared | The most of all four |
| [A copy that stays up to date](install.md#the-copy-in-your-project) | A newer HomeKeeper takes the place of the older one | None |

"No extras" skips them all. If you want one later, ask your helper for it. [What each one costs](what-it-costs.md#what-uses-ai).

### What happens later without asking each time

Everything else waits for your yes. These don't, and you can get most of it back:

- Your helper takes finished entries out of [working files](clean-up-notes.md#keep-working-files-short), if you said yes to that
  row.
- With the sweep on, it [deletes a leftover](check-after-each-reply.md#when-it-finds-something) that it just made.
- With the review on, it [fixes what clearly breaks your rules and makes small, safe
  improvements](check-after-each-reply.md#before-a-push), and commits them.
- [Old handoffs](new-conversation.md#what-happens-to-old-handoffs) are deleted. Those are gone.
- With the last extra on, the copy of HomeKeeper is renewed.
- When you type `home-best`, it makes [small, safe changes](let-the-agent-decide.md#what-waits-for-your-yes).

### In Codex, trust the hooks

One thing is left for you in Codex. It skips new hooks until you trust them, and doesn't tell you. Type `/hooks` and approve each
one. Then close Codex and open it again. Do this again whenever a hook changes. Claude Code only asks once if you trust the
folder.

## Somebody else on the same project

Commit the files that setup made. The others then get HomeKeeper's program and settings with your other work. Git doesn't pass on
everything, so each of them does this once, and so do you on a second computer:

1. [Install HomeKeeper](install.md).
2. Open the project and type `home-setup`, as above. It asks only about what is missing there, such as home-check at each commit
   and their own list of private names.
3. In Codex, trust the hooks.

**The switches are shared.** An extra that you switched on is on for everybody, also when it uses their AI plan. So tell them.

**Set up long ago?** Type `home-setup` again. It offers to renew what is older and to add what is missing. An extra that you
turned down doesn't come back.

The rest of this page is for later. Where it tells you to change a setting, you can ask your helper to do that.

## When your skills change

A skill can need another skill. If that one isn't there, your helper goes on without it. So HomeKeeper tells you once, without AI,
when one is missing, or when a **skill set** comes or goes: a group of skills from one maker. Here, `bake` and `knead` are
made-up skills:

```text
home-keeper: about the skills in this project:
- 1: the skill knead isn't here, and bake needs it. bake came from maker/bread.
Type /home-setup to put it right, or "skip skills 1" to leave it.
```

- **To put it right,** type `home-setup`. It installs a skill only after your yes.
- **To leave it,** type `skip skills 1` as your whole message. It counts only for you, on this computer. To take back every such
  no, type `git config --unset-all home-keeper.skip-skills` in a terminal.

## Where ideas and tasks go

A list of ideas such as `TASKS.md` only grows, because nobody takes finished work out. So each kind of note gets one place:

| What you want to write down | Where it goes |
| --- | --- |
| Work to do, or an idea | A ticket, which leaves the list when it is closed |
| The same, in a project without tickets | One short list, such as `docs/ideas.md` |
| A decision, and why | The folder `docs/adr/`, one short file for each |
| A rule for your helper | `AGENTS.md` |
| How your project fits together | The folder [`docs/architecture/`](architecture.md) |
| Something else | Your helper asks you first |

### Two lists of work

If your project has tickets and also a `TASKS.md`, one of them is soon out of date. HomeKeeper thinks that you have tickets when
the project is on a website such as GitHub, or when the note `docs/agents/issue-tracker.md` says where they are. Setup then asks
once:

- **Yes:** you see every ticket before it is made, with private details left out. The list goes when all its open work is in a
  ticket or dropped. What you want to keep in it stays.
- **No:** the list stays, and you aren't asked again.
- **Not now:** setup asks again next time.

## Use it with your own way of working

Some tools and skill sets write many notes of their own. HomeKeeper has to leave those alone, or it warns about each one.
Setup finds these tools and does that for you. To do it yourself, add their folders to
[`ignore`](settings-and-commands.md#your-notes):

| You use | Add to `ignore` |
| --- | --- |
| [Spec-Kit](https://github.com/github/spec-kit) | `specs/*` and `.specify/*` |
| [Matt Pocock's skills](https://github.com/mattpocock/skills), with GitHub issues | nothing |
| Matt Pocock's skills, with tickets as files | `.scratch/*` |
| Another tool that writes notes | the folder that it writes to |

The rules, the sweep and the review don't read such a folder, so a mess in it stays a mess. Only a private name, or private text
that was found before, still stops a commit there. Fill in `ignore` before you set `mode` to `block`, or the notes of those tools
can stop your commits.

## Projects with several repos

A **repo** is one folder that Git keeps the history of. Some projects have several, such as one for the website and one for the
app. Set up each one by itself, even when they are in one folder. Each gets its own copy and settings, so one can stop a commit
while the other only warns. Start with the messiest one.

**Several projects in one repo?** Set it up once, in the main folder, the top one. The usual limits count only for the `AGENTS.md`
and `CLAUDE.md` there. For those in other folders, add a line such as `"*/AGENTS.md": 800` to `limits`.

## Where to go next

- [How it works](how-it-works.md), with the rules that your notes have to follow
- [Clean up all your notes](clean-up-notes.md), if setup said that there is more to tidy
