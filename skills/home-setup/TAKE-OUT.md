# Take home-keeper out

For a person who wants home-keeper out of this project. The script does the work and knows every part that was put in. You show
its plan and ask. There are up to three questions, and each needs a yes of its own. This page calls them by name:

- **Take it out:** what Git can bring back, or what home-keeper can write again.
- **Nowhere else:** what nothing can bring back, such as handoffs that no session used.
- **Old notes:** only after a try-out that was kept, the notes as they were before its clean-up.

`<the script>` is the one from "The script" in step 1 of [SKILL.md](SKILL.md), and "Python" there says how to start it. The
project's own copy goes away halfway, so only the one beside this skill can finish the work and check it.

## 1. Look

Run this in the project's folder. It changes nothing:

```bash
python3 <the script> uninstall --all
```

- **It says that nothing was taken out, and why:** pass that on and stop. The project is home-keeper itself, for example, or this
  is the folder of a try-out.
- **"There is nothing of home-keeper to take out":** say so, with what it says stays. Stop there, unless it lists old notes: then
  go on with the question about old notes alone.

**Old notes that changed during the try-out, or since:** the script gives a `then` and a `now` for each, and between them what
the project made of it during the try-out. Read them all, so that you can say in a line how they differ. When the note is gone
now, look which other note has its text, and whether that one goes back too.

**New notes that were split off from an old one:** the old one comes back whole. The new ones have its text, and stay
unless the script says "goes" or the person wants that. Read each change that the script gives for one, so that you can say what would
be lost with it.

**Done when** you have its whole list: what goes, what stays, what is nowhere else, and each old note.

## 2. Show it and ask

One message, in plain words, with everything that the script named:

- **What goes,** each part with its file. What is nowhere else belongs only in the question about that.
- **What stays,** with the reason. Say it clearly when something there can stop a commit or an agent once home-keeper is gone.
- **What it means for others** on the project, if the script says something about that.
- **Old notes that can't come back,** and changes during the try-out that can't all be told, with the reason that the script gives.
- That nothing is committed: they can look at the change first.

End with the questions, in this order. Ask about "nowhere else" only when the script lists something under "This is nowhere
else", and about old notes only when it lists some that can come back or that changed, or new notes of a split. **Number what you
ask 1, 2, 3, without a gap:** old notes are number 2 when nothing is nowhere else. Name each thing in them, as the script does:

```markdown
1. **Shall I take home-keeper out of this project?** What the other questions name stays for now.
2. **May these be deleted too? They are only on this computer, and nothing can bring them back:**
   - [1 handoff that no session used: "The oven page", of 30 December]
3. **Shall I put your old notes back, as they were before the try-out?**
   - [`PLAN.md` comes back, and `docs/plan.md` goes]
   - [`docs/oven.md` changed since. Then: one hour to get warm. Now: two on Mondays. It stays as it is now, unless you want the
     old one. Which one?]
   - [Somebody changed `docs/prices.md` during the try-out. Then: a cake costs 10. They made it 12. Now: the note is gone. It
     stays gone, unless you want the old one, with 10.]
   - [`docs/shop.md` comes back whole. `docs/shop/opening.md` and `docs/shop/orders.md` were split off from it and have the
     same text. In `docs/shop/orders.md` somebody wrote since that orders close at four. They stay, unless you want them gone
     too. Do they go?]
```

Then wait. What they asked for before they saw this list, such as "take it out completely", answers none of the questions.

**What an answer covers:**

| They say | Do |
| --- | --- |
| "Yes", "go ahead", "do it" | A yes to "take it out" only |
| "Yes to all", "delete the handoff too", "the old notes too" | A yes to each question that it names |
| A yes to old notes, without a word about one that changed | That note stays as it is now |
| They want the old one of a note that changed | Name that note after `--old-notes`. Each one needs its own choice. |
| A yes to old notes, without a word about the new notes of a split | Those stay |
| They want new notes of a split gone too | Name each of those after `--old-notes`. The script's line "Without the new notes of a split too" names all that can go now, with the old notes that have to come back for it. Name those old ones in your question. One that isn't in that line has to be committed first. |
| They want to keep or read something that is nowhere else | Show it or copy it to where they say. Then ask about the rest again. |
| A yes to old notes and none to "take it out" | Change nothing. Say that the old notes come back only together with taking it out. |
| No, or nothing clear about "take it out" | Change nothing |
| Only a number | It means the question that had that number in your message |

## 3. Take it out

Run one of these, by itself:

```bash
python3 <the script> uninstall --apply                    # a yes to "take it out"
python3 <the script> uninstall --apply --lose-changes     # and to "nowhere else"
python3 <the script> uninstall --apply --old-notes        # and to old notes
python3 <the script> uninstall --apply --old-notes docs/oven.md     # and they chose the old one of this note
```

`--lose-changes` and `--old-notes` go together after a yes to all three.

**In Codex,** this needs permission, because the sandbox keeps `.git` and `.codex` closed. Ask for this command alone, and read
[IN-CODEX.md](IN-CODEX.md) for the commands after it.

**It is refused,** by your tool's permissions or by the person: stop at that. Give them the command, with the full path of
`<the script>`, to run in their own terminal. **It stopped halfway:** pass on the reason. Once that is solved, the same command
takes out the rest. **An old note "would be lost":** the version of now is in no commit. Ask whether to commit it first.

## 4. Check it and say what is left

Run `python3 <the script> uninstall --all` again, and `git status`. Then say in a few lines:

- what is gone, and which old notes are back
- what stays, and what they have to do about it by hand, if anything. A Git hook that still has home-keeper's line: offer to take
  it out, with `:` in its place where the shell needs a command, and make a commit to see that the hook still runs.
- what is nowhere else and still there: where it is, and that you delete it after a yes. End with that question if they didn't
  answer it.
- old notes that they said nothing about: that those can come back until this change is committed
- each note of the clean-up that stays beside an old one with the same text: name both, say what only the newer one has, and ask
  which of them may go

**A note or another file that names a note that went:** the script listed these, the other files with the line. Read each line and
say what it does: a script that opens that note fails from now on. Show how you would put each one right, and do it after their
yes.

Offer to commit the change, with only the files that this changed. Work of their own that wasn't committed stays out of it.

**Done when** the second look names nothing more that they said yes to, and the person knows what is left.
