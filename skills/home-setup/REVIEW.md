# The second extra: the review

Finished code is reviewed once before an agent pushes it. The script turns the agent's push back, and says what to do: fresh
agents review the code with the project's own review skill, and then one asks if there is a clearly better way. It uses more of
their plan than anything else here, so only a yes after the message below counts.

## Ask

Run `python3 <the script> review status` first. It names the review skill that would be used, or says that there is none. Then
send this, with that filled in:

```markdown
**Extra 2 of 3: finished code gets reviewed before I push it.** It is off until you say yes.

- **It costs the most of everything here:** a few agents read the code each time. Looking if there is code to review is free.
- `code-review` does it, and then a fresh agent looks for a clearly better way.
- I put right what clearly breaks your written rules, and bring you what is a matter of taste.
- Code that I don't push is reviewed after a day, or at 500 changed lines.
- If you push by yourself, you get a reminder and nothing is stopped.

**Do you want this review?**
```

- **Without a review skill,** the first point says "a fresh agent reads the code each time", the second is "This project has no
  review skill, so that agent only looks for a clearly better way", and the third goes.
- **Without a Git server,** add to the fourth: "This project has none to push to yet, so for now that is when it happens."

## Switch it on

Only after a yes to the message above. If you asked in other words, that yes doesn't count: send this message now, and wait.

1. Switch on `review.before_push`, the way [HOOKS.md](HOOKS.md) says.
2. Then run `python3 .home-keeper/home_keeper.py install .`, also when it ran before. With the switch on, it adds the `pre-push` hook
   file, which reminds a person who pushes by hand. For somebody else's hook, add the line it prints. With a hook manager, that is the manager's own file,
   such as `.husky/pre-push`.
3. Tell them that it starts with your next push, so you haven't seen it work yet.
4. If this setup offers the third extra too, go on with it in this same reply: open [RENEWAL.md](RENEWAL.md) first,
   because only that file has its message, and end with it. If not, go on with step 6 of [SKILL.md](SKILL.md).

**Done when** [HOOKS.md](HOOKS.md) is done for it, the `pre-push` file holds `home_keeper.py check --push`, and
`python3 .home-keeper/home_keeper.py review status` says that the review is on, and your reply ends with the
third extra's message, or with step 6 when that extra isn't offered.
