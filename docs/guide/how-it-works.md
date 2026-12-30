# How it works

[Back to the front page](../../README.md)

Your AI helper forgets everything between conversations, so it relies on notes in your project. It writes them quickly, and
nobody tidies up. No single note looks like a mistake, so nobody stops it. A few weeks later the notes are long, some are no
longer true, and your helper believes them all.

HomeKeeper is an add-on for your AI helper, something extra that you install. It stops this in two ways. The part called
**home-check** looks at new notes by itself. And there are skills, which are jobs that your AI helper does when you type their
name to it.

```mermaid
flowchart TD
    mess["The notes<br/>you have now"] -- "home-repair<br/>tidies them" --> good["Short,<br/>true notes"]
    code["Your code"] -- "home-architecture<br/>describes it" --> good
    good --> check["home-check<br/>warns you when<br/>they get worse"]
```

The skill `home-setup` [switches home-check on](set-up-a-project.md). The rest of this page is about home-check.

**A few words first:**

- **AI helper:** a program such as Claude Code or Codex, which reads and changes the files of your project. It is also called an
  **agent**.
- **Project:** the folder with everything you are building.
- **Note:** a text file whose name ends in `.md` or `.mdx`, which tells your helper about your project.
- **Main folder:** the top folder of your project. In messages it is called the root.
- **Git:** the program that keeps the history of your project. A **commit** is one saved step in it.

## The four rules

A small program on your own computer checks these rules. It uses no AI and costs nothing.

1. **Some notes have a word limit.** `AGENTS.md` and `CLAUDE.md` hold the rules for your helper. It reads them at the start of a
   conversation, and follows long ones badly. So they may have 800 words. `STATUS.md`, which says where the work stands, may
   have 700.
   *To put it right:* take out what is finished or no longer true. Move details to another note, and link to it.
2. **Only notes on a list may be in the main folder.** That is where stray notes pile up.
   *To put it right:* move the note into another folder, delete it, or add it to the list.
3. **Every other note needs a link from another note.** Nobody finds a note that nothing leads to.
   *To put it right:* link to it from a place where people would look, or delete it.
4. **Private names stay out.** You make the list of names, such as clients. Without a list, this rule does nothing.
   *To put it right:* take the name out, or say that it is fine here. [More about private names](private-names.md)

You can change the limits and the list for the main folder in [the settings](settings-and-commands.md#your-notes).

## What counts as a link

Any of these, in another note:

```text
[Opening hours](docs/hours.md)
`docs/hours.md`
docs/hours.md
@docs/hours.md
```

- `docs/hours.md` means: the note `hours.md` in the folder `docs`. Start from the main folder, or from the folder of the note
  you are writing in.
- You can also name a whole folder, with a slash at the end, such as `docs/recipes/`. That is a link to each note in it, but not
  to notes in folders inside it.
- `AGENTS.md` and `CLAUDE.md` never need a link, because AI helpers look for them by name.

## When it looks

| When | What it looks at |
| --- | --- |
| Your helper saves a note (only in Claude Code) | The first three rules, for that note |
| You or your helper make a commit | All four rules |
| Your helper posts a text on a website such as GitHub, where projects are kept | Private names |

You can also have [the sweep](check-after-each-reply.md): a second AI model that reads along. It is off until you say yes.

## What happens when a note breaks a rule

**When your helper saves it,** your helper hears what is wrong, and can put it right at once. The note is saved all the same.

**At a commit,** you see something like this. You can ask your helper to put it right:

```text
home-keeper: warning only
  - AGENTS.md is 904 words, limit 800. Cut what is finished or no longer true.
  - IDEAS.md is not on the list of notes allowed in the root folder.
  - docs/old-plan.md: no other note links to it, so nobody will read it. Link it or delete it.
```

```mermaid
flowchart TD
    found["A note<br/>breaks a rule"] --> old{"Was it so at<br/>the last commit?"}
    old -- "yes, and it's<br/>no worse" --> leave["Nothing happens"]
    old -- "no, or it's<br/>worse now" --> mode{"Which mode<br/>is on?"}
    mode -- "warn" --> go["You are warned.<br/>The commit<br/>is made."]
    mode -- "block" --> stop["The commit<br/>is refused"]
```

- **It starts by only warning.** To have it refuse, set `mode` to `block` in [the settings](settings-and-commands.md#your-notes).
- **A private name is stricter:** it stops the commit in both modes.
- **An old problem is never refused,** so you can start in a messy project today. A note that is too long may stay as long as it
  is, or get shorter, but not longer. If you give a note another name, it counts as a new note.

To see the old problems too, type this in a terminal, a window for typed commands, in the folder of your project:

```sh
python3 .home-keeper/home_keeper.py check
```

## How much your helper is sent to read

Many short notes can still be a lot to read. The rules in `AGENTS.md` and `CLAUDE.md` link to notes, and those link to others.
This command counts all their words together, and shows the longest first:

```sh
python3 .home-keeper/home_keeper.py reading-map
```

- **It shows what your helper can reach,** not what it really read. Claude Code loads only `CLAUDE.md` by itself, and Codex only
  `AGENTS.md`.
- **Your `README.md` is for people,** so it is counted apart, with the notes that you can only reach from there.
- **It counts** a note that is pulled in with `@`, such as `@docs/hours.md`. **It leaves out** links to a whole folder, links in a
  block of code, notes outside the project, and rules in other files, such as `.claude/rules/`.

## What you get from it

Your helper starts from facts, so it guesses less, and you explain less. How much better the code gets, we haven't measured.

It can't tell whether a note is true. [What it can't do](when-something-goes-wrong.md#what-it-cant-do) has the whole list.

## Where to go next

- [Install HomeKeeper](install.md), and then [set up your project](set-up-a-project.md)
- [Clean up the notes you have now](clean-up-notes.md)
