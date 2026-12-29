# A task list beside the tickets

For a project that has a tracker and keeps a **task list** in a note as well. You offer to move what is open into tickets, and
then to remove the note. It takes two answers: one to the offer, and one to the tickets themselves.

## Look

A task list is a note that is mainly entries of work to do, or of ideas, and at least one of them is still open. Read each
working file, and each note whose name or first lines sound like one, such as `TODO.md` or `docs/backlog.md`. Leave out:

- a note that says where the work stands, also with a line or two about what comes next
- a plan or a design for one piece of work
- what a skill set or another tool writes, and tickets that are files
- each path in `setup.kept_lists` in the settings: the person was asked about that one, and keeps it

**Done when** you can name each task list, with how many of its entries are open, or know that there is none. With none, or
without a tracker, this file is finished: say nothing about it. Until the person's yes, a task list is a working file like any
other, in the row about those and in the settings.

## Offer

One message for all the task lists together, after the setup itself. If the person said already what they want with the list, such
as "leave it", that is their answer: skip the message. Send it word for word, with only the [square brackets] filled in.
Its first line has the reason, which the person needs to choose:

```markdown
**`TASKS.md` is a list of open work, and this project has [GitHub issues] too. With two lists, one gets out of date.** I can
turn the [5] open entries into tickets and then remove `TASKS.md`. You see every ticket before I create any.

**Shall I write those tickets out for you?** With a no, `TASKS.md` stays as it is, and I don't ask again.
```

- **Yes:** go on with the next part. A yes counts for the lists that it names, or for all of them when it names none.
- **No, or no clear yes:** put the path in `setup.kept_lists` in `.home-keeper/config.json`, and change nothing else. The list
  stays the working file that it is.

## Show the tickets

Read the whole list, and the tickets that exist, closed ones too. Every entry gets one of these:

| The entry is | What happens |
| --- | --- |
| Open | A ticket, in the entry's own words. What isn't clear stays a question in it. |
| Open, and a ticket has it already | No second one. Name that ticket. |
| Finished | No ticket. It goes with the note, and Git keeps it. |
| Something else that still matters, such as a decision | No ticket. Name the note where it goes. |
| Not clear whether it is finished | Ask, by its number |

Then search the project for the note's name: links to it, and rules for agents that send work there. Those lines change too.

Show all of it in one message, and create nothing yet:

````markdown
These are the tickets I would create in [GitHub issues], where [everybody who can open this project] can read them.

1. **[Title]**
   [The whole text of the ticket]
2. ...

No ticket for: [each other entry, in a few words, with its reason from the table].

Then `TASKS.md` goes. [`README.md` and `AGENTS.md` name it, and I change those lines to: "..."]

**Shall I create these [5] tickets, and remove `TASKS.md` once they are all there?** Name a number to change it or leave it out.
````

If the note has changes that aren't committed, say in that message that you commit it first, so that Git keeps it.

- **Yes, to these tickets as they are:** go on with the next part. The yes to the offer isn't this one.
- **A change:** show the changed tickets, and ask again.
- **One left out:** it is dropped only when they say so. Otherwise ask: drop it, or keep it in the note? With one kept, the note
  stays with only that in it, and its path goes in `setup.kept_lists`.
- **A no to all of them:** the same as a no to the offer.

## Move it

1. Commit the note by itself, if you said so.
2. Create the tickets the way `docs/agents/issue-tracker.md` says, or with the Git server's own tool, such as `gh`. Write down the
   number or the path of each.
3. List the tickets again, and check that every open entry is in one of them.
4. Put what still matters in the notes you named, and change the lines that name the list. In closed rules, keep the line for
   the person.
5. Remove the note.
6. Take its path out of `working_files`, `limits`, `root_allow`, `fine_files` and `setup.kept_lists` in
   `.home-keeper/config.json`. From then on, the sweep takes a new list like it for a stray one, and suggests a ticket.

**A ticket that can't be created** stops this at point 2: the note and its settings stay. Take out of the note only the entries
that have a ticket now, so that nothing is written down twice. Say which are left and why. The next `home-setup` asks about those.

**Done when** each open entry is in a ticket that you saw in the tracker or was dropped by the person, the note is gone, no other
file names it, and `python3 .home-keeper/home_keeper.py check` finds nothing new. Then name the tickets in one line, and
offer to commit with the rest of setup.
