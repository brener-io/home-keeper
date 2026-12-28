# The second extra: the sweep

A second model reads new text and points at what doesn't belong. It has two switches: one for after each reply, and one for
right before a commit or a text you send. Their text goes to a company and it uses their plan, so only a yes after the message
below counts.

## Ask

Use the column of the agent you are:

| | Claude Code | Codex |
| --- | --- | --- |
| Model | Claude Sonnet | GPT 6.2 Sol |
| Who sees the text | Anthropic | OpenAI |
| Tokens each time, about | 3,000 | 15,000 |

**Another model.** Only when the person asks for one by themselves, or `sweep.model` in the settings names one already, read
[OTHER-MODEL.md](OTHER-MODEL.md) before you go on. In all other cases, leave the subject out.

Send this, with the company and the figure from your column, and with the whole list, because the yes covers only what it
names:

```markdown
**Extra 2 of 3: a second model reads what I write.** It looks for private details, and for things that don't belong, such as a
leftover script or a stray list. It is off until you say yes.

- **After each reply**, or **before each commit** and before I send text. The second can take up to 20 seconds.
- **It costs** some of your plan each time: about 3,000 tokens.
- **Anthropic sees** each new file in full, what you or I add to notes and settings, the text I send, the names of your other
  files, the start of README.md, AGENTS.md and CLAUDE.md, and up to five passages from your notes that look like the new text.
- A possible private detail holds up the commit until it is gone, or until you type `fine finding 1`.

**Do you want it after each reply, before each commit, both or neither?**
```

If they ask about files that Git ignores, such as `.env`: the model reads what the agent itself wrote in those too.
Something private in one is not reported, because such a file never reaches Git and often holds private settings on purpose.

## Switch it on

Only after a yes to the message above. If you asked in other words, that yes doesn't count: send this message now, and wait.

1. Switch on `sweep.after_reply`, `sweep.at_commit` or both, the way [HOOKS.md](HOOKS.md) says. Leave `sweep.model` as it is:
   empty stands for the model in the table above.
2. For `sweep.at_commit`, the `pre-commit` hook file has to hold the commit check too.
3. Tell them two things. It starts with their next message, so you haven't seen it work yet. And with `sweep.after_reply`, you
   also name each file that you wrote outside the project, once: that comes from what your own tools report, nobody opens those
   files, and no model sees them.
4. If this setup offers the third extra too, go on with it in this same reply: open [REVIEW.md](REVIEW.md) first, because
   only that file has its message, and end with it.

**Done when** [HOOKS.md](HOOKS.md) is done for each one that they said yes to, the other one is `false`, and your reply ends with
the next extra's message.
