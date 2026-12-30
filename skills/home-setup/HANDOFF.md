# The first extra: the handoff

`/home-handoff` saves a short note for the next session. Two switches go with it: the **pick-up** gives that note to the next
session by itself, and the **reminder** says when it is time for one. The person can say yes to one and no to the other.

## Look

1. **The skill.** Look for `<this skill's folder>/../home-handoff/SKILL.md`. If it isn't there, say that `home-handoff` has to
   be installed first, the same way as this skill, and go on with the next extra.
2. **The point.** `python3 <the script> handoff point` says where this session gets shortened, and when the reminder comes.
3. **Matt Pocock's `handoff`.** `/home-handoff` follows it for the text, and works without it too. Step 2 of `home-handoff`
   has the command that finds it, and three signs that a skill is his. One of them is enough. Run that command as it is: it
   also looks in the person's home folder, where his skill mostly is.
4. **Old handoff hooks.** `python3 <the script> handoff hooks` lists each hook about a handoff that isn't HomeKeeper's: the
   project's, the person's own and those of plugins, in Claude Code and in Codex. It says where each one is, when it runs,
   what it does and how to switch it off. Those settings and scripts can hold passwords and keys, and what you read goes to
   the company behind your model. So go by what it prints, and leave the files themselves closed.

**Done when** you have the point or know that the script can't say it, know whose `handoff` skill is there, and have the list
of old handoff hooks or the line that there is none.

## Ask

Send this, with your own figures and days. In Codex, write `$home-handoff`:

```markdown
**Extra 1 of 4: a note for the next session.** When a session gets long, you type `/home-handoff`, and I write down where we
are. Then you type `/clear` and start fresh. Two things can help with that. Both are off until you say yes:

- **The pick-up** gives that note to the next session by itself.
- **The reminder** tells you when it is time, at about 150,000 tokens. This session gets shortened at about 200,000.

Both are free, apart from reading the note. A used note is deleted after 14 days. About an unused one I ask you after 14 days,
and without an answer it goes after 30.

**Do you want the pick-up, the reminder, both or neither? And is 200,000 right?**
```

Change it only for what applies:

- **The script couldn't say the point:** tell them so, and ask at how many tokens a session gets shortened. Without a figure
  the reminder stays silent, and is no use.
- **There are old handoff hooks:** add **"You already have hooks for this:"** and every `Old hook` line, each as one plain
  sentence with its number: its file, when it runs, what it does, what else it does, and how to switch it off. Where nobody can
  tell what it does, say just that, and ask them what it is for. Say that with the pick-up on, one session can get two
  handoffs. They choose which to keep, and switch theirs off themselves.
- **The script was refused, or couldn't look in a file:** ask "Do you have a hook of your own that keeps or gives a summary of
  a session?"
- **Matt Pocock's `handoff` isn't there:** add **"Shall I also install Matt Pocock's `handoff`, for you and not for this
  project? It says how to write a good note."**, with the command from [Switch it on](#switch-it-on). If they have another
  skill named `handoff`, that command would write over it: leave out the question, and say why.
- **You are Codex:** add that the note comes with the first message after `/clear`, and not before it.

## Switch it on

Only what they said yes to:

1. If they gave another point than the script did, put it in `handoff.shortened_at`, in tokens. Say that it then counts for
   everyone on the project, and in both tools. If the script's was right, leave the `0`, which looks it up each time.
2. Switch on `handoff.pick_up`, `handoff.remind` or both, the way [HOOKS.md](HOOKS.md) says.
3. With a yes to Matt Pocock's `handoff`, run this. In Codex, `codex` goes in place of `claude-code`:

   ```bash
   npx skills@latest add mattpocock/skills --skill handoff -g -a claude-code -y
   ```

   If it fails, say so and go on: `/home-handoff` works without it.
4. **`handoff.save_by_itself` is on, and an `Old hook` line says that its script can stay quiet:** run
   `python3 .home-keeper/home_keeper.py handoff quiet NUMBER`. Send the person the file and every line that it prints
   for it, ask about that one script, and wait. Each script needs its own yes, after its own lines. With a yes, run the
   `--apply` command that it ended with, and pass on where the copy is and how to undo it. Without one, or when it says
   that nothing was changed, say how to switch that hook off. What it prints is all you need of the script.
5. If this setup offers the second extra too, go on with it in this same reply: open [SWEEP.md](SWEEP.md) first, because
   only that file has its message, and end with it.

**Done when** [HOOKS.md](HOOKS.md) is done for each one, `python3 .home-keeper/home_keeper.py handoff hooks` says that its hooks
are there, and your reply ends with the next extra's message.
