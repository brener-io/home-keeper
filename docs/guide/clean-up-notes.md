# Clean up notes

[Back to the front page](../../README.md)

Your project is full of notes. Some are old, some are wrong, and some say the same thing twice. Your AI helper reads them and
believes them. You would like to throw half of them away, but you are afraid to lose the one that mattered.

HomeKeeper, an add-on for your AI helper, has a skill for this. A **skill** is a job that your helper does when you type its
name. This one, `home-repair`, reads every note, checks it against your code, and shows you a plan. **Nothing changes before
your yes.**

**A few words first:**

- **AI helper:** a program such as Claude Code or Codex, which reads and changes the files of your project.
- **Code:** the part of your project that a computer runs.
- **Note:** a text file whose name ends in `.md` or `.mdx`, which tells your helper about your project.
- **Git:** the program that keeps the history of your project. A **commit** is one saved step in it.
- **Branch:** a separate version of your project, where changes wait. To **merge** them is to add them to the main version.

## When to use it

- Once, in a project that already has a lot of notes.
- Again later, if the notes have become a mess again.

You don't need it for a few notes that are only too long: [the setup](set-up-a-project.md) offers to shorten or split those. Is a
note long and a mess? Then take `home-repair`.

## What you type

1. [Install HomeKeeper](install.md), if you haven't yet.
2. Ask your helper to commit your work. If something isn't committed yet, `home-repair` stops and says so.
3. Type `home-repair`, [the way your helper wants it](install.md#type-the-name-of-a-skill).

## What you get to see

```mermaid
flowchart TD
    read["It reads<br/>every note"] --> plan["You see a plan<br/>with numbers"]
    plan --> yes{"Which numbers<br/>do you want?"}
    yes -- "none" --> stop["Nothing changes"]
    yes -- "all, or some" --> work["It does those<br/>on a branch"]
    work --> second["A second helper<br/>looks for<br/>lost facts"]
    second --> you["You read it<br/>and merge it"]
```

**First, what looks private.** Personal details, other projects, passwords and private conversation often end up in notes. Each
one gets a letter. You hear where it is and what kind of thing it is, but it isn't repeated.

**Then one table with every note.** Each has a number and a **verdict**, which is what should happen to it:

| Verdict | What it means |
| --- | --- |
| Keep | It is fine as it is |
| Fix | Something in it is wrong, or no other note has a link to it |
| Move | It is true, but in the wrong place |
| Merge | Another note says the same, so they become one |
| Split | It is about several things, so it becomes a folder of short notes |
| Cut | It stays, but gets shorter: parts of it are finished, repeated or untrue |
| Issue | It is work that still has to be done, so it goes to your list of tasks |
| Delete | The whole note goes: it is finished, untrue, or says only what you can see in the code |

Under the table is each fact that would go, and why that is safe.

## What waits for your yes

- **The plan.** Answer with numbers, such as "all", "all except 4" or "only 1 to 6". What you don't agree to stays as it is.
- **What looks private.** Answer for each letter: does it stay, move or go? Without an answer, that text stays.
- **Putting tasks on a website** such as GitHub, because other people see them there.
- **The result.** It waits on a branch. You read it, and merge it or ask your helper to.

## How it keeps facts safe

- It keeps a list of every fact in the notes that it changes, and checks that each one reached its new place.
- A second helper, which doesn't know the plan, compares the old notes with the new ones. What got lost goes back in.
- It never deletes a note that Git has no copy of.
- It never rewords notes that say why something was decided. At most it moves them, or takes out something private that you
  agreed on.
- **The old text stays in Git.** At the end it tells you how to get a deleted note back. Later, ask your helper, for
  example: "Show me what `docs/plan.md` said before the clean-up."

## What to watch out for

- **It can be wrong.** What looks private is a judgement, so it can miss something.
- **Taking private text out of a note doesn't take it out of Git's history.** That is a separate job.
- **Was a password in a note?** Change that password, whatever happens to the note.

## Keep working files short

A **working file** is a note with entries that get finished, such as a to-do list or `STATUS.md`, which says where the work
stands. It fills up with finished work, because nobody takes that out. Your helper then reads all of it, every time.

So the setup asks once whether your helper may take finished entries out of the working files that it names. After that yes, your
helper does so without asking each time, and tells you in one line.

```mermaid
flowchart TD
    over["A working file<br/>gets too long"] --> copy{"Is a safe<br/>copy in Git?"}
    copy -- "not yet" --> stay["It stays for now"]
    copy -- "yes" --> done{"Finished, and<br/>not private?"}
    done -- "yes" --> out["It comes out,<br/>and you hear it"]
    done -- "no, or<br/>not sure" --> ask["It stays, and<br/>you are asked"]
```

- **You can get it back.** The line that you get names the command that shows the old text.
- **What a safe copy is:** if your project is also on a website such as GitHub, the main version there has to hold the entry,
  because other branches are often deleted. If your project is only on your computer, a commit is enough.
- **A working file that is too long never stops a commit,** even when HomeKeeper is set to refuse. An entry needs a commit
  before it has a safe copy.
- **Your rules are safe.** `AGENTS.md` and `CLAUDE.md`, the files with the rules for your helper, can't be working files.
- **It can be wrong,** because your helper judges what is finished.

To switch it off, ask your helper to empty the list [`working_files`](settings-and-commands.md#your-notes) in the settings of
HomeKeeper.

## Where to go next

- [How it works](how-it-works.md): how home-check, another part of HomeKeeper, looks at new notes from then on
- [Write the architecture down](architecture.md): one true description of your project, instead of many old ones
