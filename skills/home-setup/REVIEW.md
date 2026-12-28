# The review

Finished code is reviewed once before an agent pushes it. The script turns the agent's push back, and says what to do: fresh
agents review the code with the project's own review skill, and then one asks if there is a clearly better way. It works in
Claude Code and Codex. In any other agent, leave it out.

It is **off until the person says yes to it by itself**, because it uses more of their plan than anything else here. A yes to
"Is this right?" doesn't cover it. No answer means no.

## Look

Run `python3 <the script> review status`. It names the review skill that would be used, or says that there is none.

## Ask

Put this row in the table of step 2:

| What | When | What it costs | Switch |
| --- | --- | --- | --- |
| The review, **off until you say yes**: is finished code built properly, and is there a clearly better way? | Before I push code that nobody reviewed. For code that isn't pushed: after a day, or at 500 changed lines. | **The most of everything here**: several agents read the change each time. Looking if there is code to review is free. | `review.before_push` |

Then ask, with what you found filled in:

**"Shall I have finished code reviewed before I push it? This uses the most of your plan of everything here. (The skill)
reviews it, and then a fresh agent looks for a clearly better way. I fix what clearly breaks your written rules, and bring
you what is a matter of opinion. When you push by hand, you only get a reminder. It stays off if you say no."**

Without a review skill, the second sentence is: "This project has no review skill, so a fresh agent only looks for a clearly
better way."

## Switch it on

Only after that yes:

1. In `.home-keeper/config.json`, set `review.before_push` to `true`. If the settings have no `review`, or an older copy of
   the script is in the project, run `python3 <the script> install .` first: the older script stops at a setting it doesn't
   know.
2. Run `python3 <the script> install .` once the switch is on. That adds the `pre-push` hook, which reminds a person who pushes
   by hand. For somebody else's hook, add the line it prints. With a hook manager, that is the manager's own file, such as
   `.husky/pre-push`.
3. Add those of the review's three hooks that aren't there yet, the way [HOOKS.md](HOOKS.md) says. A `PreToolUse` hook that
   is there already for `Bash` gets the matcher `Bash|Skill`.

**Done when** the switch is `true`, the settings file holds all three hooks once, the `pre-push` file holds
`home_keeper.py check --push`, and `python3 .home-keeper/home_keeper.py review status` says that the review is on. It starts
with your next push, so say that you haven't seen it work yet.

## Set up already

| Switch | Hooks | Do this |
| --- | --- | --- |
| On | All three, and `pre-push` | Show its row among what runs here |
| On | One or more missing | Say which, and offer to add them: points 2 and 3. Without `PreToolUse` no push is turned back. |
| Off, or not in the settings | Any | Name it as switched off, with what it does in one sentence, and how to ask for it, such as "switch on the review". When they do, ask the question above. |
