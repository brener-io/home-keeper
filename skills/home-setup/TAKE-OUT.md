# Take home-keeper out

For a person who wants home-keeper out of this project. The script does the work and knows every part that was put in. You show
its plan, ask, and pass on what it says. There are two questions, and each needs a yes of its own:

1. **Take it out?** That goes for what Git can bring back, or what home-keeper can write again.
2. **Lose what is nowhere else?** Handoffs that no session used, for example. Nothing can bring those back.

`<the script>` is the one from "The script" in step 1 of [SKILL.md](SKILL.md), and "Python" there says how to start it. The
project's own copy goes away halfway, so only the one beside this skill can finish the work and check it.

## 1. Look

Run this in the project's folder. It changes nothing:

```bash
python3 <the script> uninstall --all
```

- **It says that nothing was taken out, and why:** pass that on and stop. The project is home-keeper itself, for example, or this
  is the folder of a try-out.
- **"There is nothing of home-keeper to take out":** say so, with what it says stays, and stop.

**Done when** you have its whole list: what goes, what stays, and what is nowhere else.

## 2. Show it and ask

One message, in plain words, with everything that the script named:

- **What goes,** each part with its file. What is nowhere else belongs only in question 2.
- **What stays,** with the reason. Say it clearly when something there can stop a commit or an agent once home-keeper is gone.
- **What it means for others** on the project, if the script says something about that.
- That nothing is committed: they can look at the change first.

End with the questions, numbered. The second one is only there when the script lists something under "This is nowhere else". Name
each thing in it, as the script does:

```markdown
1. **Shall I take home-keeper out of this project?** What is named in question 2 stays for now.
2. **May these be deleted too? They are only on this computer, and nothing can bring them back:**
   - [1 handoff that no session used: "The oven page", of 30 December]
```

Then wait. What they asked for before they saw this list, such as "take it out completely", answers neither question.

**What an answer covers:**

| They say | Do |
| --- | --- |
| "Yes", "go ahead", "do it" | A yes to question 1 only |
| "Yes to both", "2 as well", "delete the handoff too" | A yes to both |
| They want to keep something from question 2, or read it first | Show it or copy it to where they say. Then ask question 2 again. |
| No, or nothing clear about question 1 | Change nothing |

## 3. Take it out

Run one of these, by itself:

```bash
python3 <the script> uninstall --apply                    # a yes to question 1
python3 <the script> uninstall --apply --lose-changes     # a yes to both
```

**In Codex,** ask for permission to run it outside the sandbox: it writes in `.git` and `.codex`, which the sandbox keeps closed.

**It is refused,** by your tool's permissions or by the person: stop at that. Give them the command, with the full path of
`<the script>`, to run in their own terminal. **It stopped halfway:** pass on the reason. Once that is solved, the same command
takes out the rest.

## 4. Check it and say what is left

Run `python3 <the script> uninstall --all` again, and `git status`. Then say in a few lines:

- what is gone
- what stays, and what they have to do about it by hand, if anything
- what is nowhere else and still there: where it is, and that you delete it after a yes to question 2. End with that question if
  they didn't answer it.

Offer to commit the change, with only the files that this changed. Work of their own that wasn't committed stays out of it.

**Done when** the second look names nothing more that they said yes to, and the person knows what is left.
