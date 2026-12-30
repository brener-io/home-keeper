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

The skill `home-setup` [switches home-check on](everything.md#set-up-a-project). The rest of this page is about home-check.

**A few words first:**

- **AI helper:** a program such as Claude Code or Codex, which reads and changes the files of your project. It is also called an
  **agent**.
- **Project:** the folder with everything you are building. **Code** is the part of it that a computer runs.
- **Note:** a text file whose name ends in `.md` or `.mdx`.
- **Main folder:** the top folder of your project. In messages it is called the root.
- **Git:** the program that keeps the history of your project. A **commit** is one saved step in it.

## The four rules

A small program on your own computer checks these rules. It uses no AI and costs nothing.

1. **Some notes have a word limit.** For `AGENTS.md` and `CLAUDE.md` it is 800 words, and for `STATUS.md` 700. `AGENTS.md` and
   `CLAUDE.md` hold the rules for your helper. It reads them at the start of a conversation, and follows long ones badly.
   `STATUS.md` says where the work stands. You can change these limits, and give other notes one.
   *To put it right:* take out what is finished or no longer true. Move details to another note, and link to it.
2. **Only notes on a list may be in the main folder.** That is where stray notes pile up.
   *To put it right:* move the note into another folder, delete it, or add it to the list.
3. **Every other note needs a link from another note.** Nobody finds a note that nothing leads to.
   *To put it right:* link to it from a place where people would look, or delete it.
4. **Private names stay out.** You make the list of names, such as clients. Without a list, this rule does nothing. Git keeps
   every version, so a name that was in a commit once is hard to take out again.
   *To put it right:* take the name out, or say that it is fine here.
   [More about private names](everything.md#keep-private-names-out)

The limits and the list for the main folder are in [the settings](everything.md#settings), a file in your project.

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

More can be switched on: a second AI that [reads along](everything.md#sweep-after-each-reply), and a
[review of finished code](everything.md#review-before-a-push). Those do use AI.

## What happens when a note breaks a rule

**When your helper saves it,** your helper hears what is wrong, and can put it right at once. The note is saved all the same.

**At a commit,** it depends on whether the problem is new:

```mermaid
flowchart TD
    found["A note<br/>breaks a rule"] --> old{"Was it so at<br/>the last commit?"}
    old -- "yes, and it's<br/>no worse" --> leave["Nothing happens"]
    old -- "no, or it's<br/>worse now" --> mode{"Which mode<br/>is on?"}
    mode -- "warn" --> go["You are warned.<br/>The commit<br/>is made."]
    mode -- "block" --> stop["The commit<br/>is refused"]
```

- **It starts by only warning.** To have it refuse, set `mode` to `block` in the settings.
- **A private name is stricter:** it stops the commit in both modes.
- **An old problem is never refused,** so you can start in a messy project today. A note that is too long may stay as long as it
  is, or get shorter, but not longer. If you give a note another name, it counts as a new note.

To see the old problems too, type this in a terminal, which is a window for typed commands. Do it in the folder of your project:

```sh
python3 .home-keeper/home_keeper.py check
```

## How much your helper is sent to read

Many short notes can still be a lot to read. The rules in `AGENTS.md` and `CLAUDE.md` link to notes, and those link to others.
This command counts all their words together, and shows the longest first. It uses no AI:

```sh
python3 .home-keeper/home_keeper.py reading-map
```

- **It shows what your helper can reach,** not what it really read.
- **Your `README.md` is for people,** so it is counted apart, with the notes that you can only reach from there. If the rules
  say `@README.md`, your helper always reads it, and then it counts like the others.
- **It leaves out** links to a whole folder, links in examples of code, notes outside the project, and other files with rules,
  such as those in `.claude/rules/`.
- **It counts both files with rules,** but Claude Code loads only `CLAUDE.md`, and Codex only `AGENTS.md`.

## What it adds to your project

- **`.home-keeper/`:** the program and your settings. Commit this folder, so that everybody who works on the project has it.
- **One line in `AGENTS.md`,** or in `CLAUDE.md` if that is all you have. It asks AI helpers to leave out personal details and
  other projects. If you take it out, it stays out.
- **Two small files in `.git/hooks/`,** a folder that belongs to Git. They start the check at each commit. The review of
  finished code adds a third. If another tool has such a file already, that one stays, and `home-setup` adds a line to it after
  your yes.
- **A few lines in the settings of your AI helper** for this project, which start the other checks. You can also
  [add those yourself](everything.md#switch-a-part-on-yourself).

Git doesn't copy `.git/hooks/` to other computers. So each person types the name of `home-setup` once on their own computer.

`.home-keeper/work/` appears when more is switched on. It stays on your own computer, because Git leaves it out of your commits.
It holds [notes for a next conversation](everything.md#go-on-in-a-new-conversation),
[copies of files that were cleaned up](everything.md#get-a-cleaned-up-file-back), and your answers when home-check asked if
something is private. You can delete it when you need none of those. Then it asks you about the private things again.

**No Python 3.9 or newer on the computer?** Python is a free program that home-check needs. Without it the commit is made all
the same, and one line tells you that it wasn't checked and what to do. Your helper is told to ask you before it installs
Python.

## What you get from it

Your helper starts from facts, so it guesses less. Its rules are short enough to be followed. You explain less at the start of a
conversation, and the next person finds their way too. How much better the code gets, we haven't measured.

It can't tell whether a note is true. [What it can't do](everything.md#what-it-cant-do) has the whole list.

## Where to go next

- [Install HomeKeeper](everything.md#quick-start), and then [switch it on](everything.md#set-up-a-project)
- [Clean up the notes you have now](clean-up-notes.md)
- [Write the architecture down](architecture.md), so that your helper knows how your project fits together
- [Let the agent decide](let-the-agent-decide.md) what you can't judge
