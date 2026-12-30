# Write the architecture down

[Back to the front page](../../README.md)

Nobody can say anymore how your whole project fits together, or the page that explains it is out of date. Your AI helper doesn't
know either. So it changes one part, and breaks another that it had never heard of.

The **architecture** is how a project is built: its parts, and how they work together. HomeKeeper is an add-on for your AI
helper, something extra that you install. It keeps your notes short and true. `home-architecture` is one of its skills, which
are jobs that your AI helper does when you type their name. It finds out from your code how things really are, and writes that
down in a few short pages with pictures. You and your helper can then see what a change will touch, before you make it.

**A few words first:**

- **AI helper:** a program such as Claude Code or Codex, which reads and changes the files of your project.
- **Project:** the folder with everything you are building. **Code** is the part of it that a computer runs.
- **Note:** a text file in your project whose name ends in `.md`, such as an explanation or a list.

## When to use it

- When there is no such description, or nobody trusts the one there is.
- Again, when the project has changed. Only the pages about parts with changed code are then written again.

## What you type

`/home-architecture`, in the window where you talk to your AI helper. In Codex it is `$home-architecture`. While you type, a
list can appear with a longer name, `home-keeper:home-architecture`. That is the same skill, so pick it.

- HomeKeeper has to be on your computer first: [install it](everything.md#quick-start).
- Setting HomeKeeper up is a second step, which switches it on for one project. If that wasn't done here, your helper first asks
  if you want it. You can say no.

## What you get to see

```mermaid
flowchart TD
    code["It reads<br/>your code"] --> compare["It shows what<br/>doesn't match"]
    live["It looks at the<br/>running program,<br/>after your yes"] --> compare
    compare --> map["The map:<br/>all parts<br/>on one page"]
    map --> page["A page<br/>for each part"]
```

1. **What it will look at,** and what it can't look at, such as a computer that it has no password for.
2. **Where things don't match.** The code says one thing, and the running program or an old note says another. It asks you only
   what it can't look up.
3. **The map:** one page with all the parts, how they connect, and the rules that hold everywhere.
4. **A page for each part,** such as payments or signing in. The one that changes most comes first. A small project needs only
   the map.

You end up with these notes. The first only has a link to the map:

```text
ARCHITECTURE.md      a link to the map
docs/architecture/
  README.md          the map
  billing.md         a page for one part
```

Your project has a note with rules for your helper, `AGENTS.md` or `CLAUDE.md`. That note then says: read the page about a part
before you change that part.

## What waits for your yes

- **Looking at the running program:** your project while people use it, for example on a rented computer. You first see a list
  of what your helper wants to look at. It changes nothing there. It asks for the names of passwords and settings, never for
  what is in them. If you say no, it uses only the code, and the pages say what wasn't checked.
- **Each page.** You see it before it is saved.
- **Shortening an old description.** The new pages take its place. You first see each fact that isn't in the new pages, and
  would be lost.
- **Word limits for these pages,** if HomeKeeper is set up. With your yes, it
  [warns when a page gets too long](how-it-works.md).
- **Installing a small tool** that tests the pictures. They are written as text, and a mistake in it gives no picture at all. If
  you say no, your helper tells you that they weren't tested.

## What you can count on

- **Everything on the pages was seen,** in the code or in the running program. What an old note says is only a hint. What it
  couldn't check is listed as not checked.
- **What is only planned** is marked as planned.
- **A security problem isn't written on the pages,** because strangers may read those. You hear it at once, in the conversation.

## Where to go next

- [Clean up notes](clean-up-notes.md): what to do with the old descriptions
- [Let the agent decide](let-the-agent-decide.md): when your helper asks something that you can't answer
- [How it works](how-it-works.md): how HomeKeeper keeps notes short
