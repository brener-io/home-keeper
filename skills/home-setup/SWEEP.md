# The sweep

A second model reads new text and points at what doesn't belong. It has two switches: one for after each reply, and one for
right before a commit or a text you send. It works in Claude Code and Codex. In any other agent, leave it out.

It is **off until the person says yes to it by itself**, because their text goes to a model and it uses their plan. A yes to
"Is this right?" doesn't cover it. No answer means no.

## Ask

Use the column of the agent you are:

| | Claude Code | Codex |
| --- | --- | --- |
| Model | Claude Sonnet | GPT 6.2 Sol |
| Who sees the text | Anthropic | OpenAI |

**Another model.** Only when the person asks for one by themselves, or `sweep.model` in the settings names one already, read
[OTHER-MODEL.md](OTHER-MODEL.md) before you go on. In all other cases, leave the subject out.

Put both rows in the table of step 2:

| What | When | What it costs | Switch |
| --- | --- | --- | --- |
| The sweep, **off until you say yes**: does something I just wrote not belong, such as a leftover script, a stray list or a private detail? | After each reply that wrote something new, in the background | Some of your plan: a few thousand tokens each time, read by the model above | `sweep.after_reply` |
| The sweep before it leaves, **off until you say yes**: is there something private in this commit, or in the issue, the pull or merge request or the comment I send? | At each commit on this computer with new text that nobody read yet, also yours, and each time I send such a text | Some of your plan, and up to 20 seconds of waiting. After that it goes on, and says that it wasn't checked. | `sweep.at_commit` |

Then ask, with the company's name in it, and with the whole list, because the yes covers only what it names:

**"Shall a second model read new text, after each reply and before each commit? (Company) then sees:**

- **every new file in full, and what is added to your notes and settings, by me or by you**
- **the issues, requests and comments that I send**
- **the names of your other files**
- **the start of your README, AGENTS.md and CLAUDE.md**
- **up to five passages from your other notes that look like the new text**

**If it finds something that may be private, the commit waits until it is out, or until you type `fine finding 1`. Nothing
else it finds holds you up. When it points at a file that you want to keep, type `fine file` and its path. You can also
choose only one of the two. Both stay off if you say no."**

Say too that with the first one you name each file you wrote outside the project, once. That comes from what your own tools
report: nobody opens those files, and no model sees them.

If they ask about files that Git ignores, such as `.env`: the model reads what the agent itself wrote in those too.
Something private in one is not reported, because such a file never reaches Git and often holds private settings on purpose.

## Switch it on

Only after that yes:

1. In `.home-keeper/config.json`, set `sweep.after_reply`, `sweep.at_commit` or both to `true`. If the settings have no
   `sweep.at_commit`, or an older copy of the script is in the project, run `python3 <the script> install .` first: the older
   script stops at a setting it doesn't know. Leave `sweep.model` as it is: empty stands for the model in the table above.
2. Add those of the sweep's hooks that aren't there yet, the way [HOOKS.md](HOOKS.md) says: four for both switches. For the
   one at a commit, the `pre-commit` hook file from step 1 has to hold the commit check too.

**Done when** the switches say what the person answered, the file holds each hook of theirs once, and
`python3 .home-keeper/home_keeper.py check` says nothing about the settings. It starts with the person's next message, so say
that you haven't seen it work yet.

## Set up already

For each of the two switches:

| Switch | Hooks | Do this |
| --- | --- | --- |
| On | All there | Show its row among what runs here |
| On | One or more missing | Ask the question above, because switching it on in Git isn't this person's yes to who sees the text. Yes: point 2. No: leave the switch, and say what doesn't work without the hook. |
| On | In Claude Code, `Stop` without `--wake` | Say that it works, and that something private is now told only with their next message. Offer the newer hook from [HOOKS.md](HOOKS.md) in its place, which lets you say it at once. |
| Off, or not in the settings | Any | Name it as switched off, with what it does in one sentence, and how to ask for it, such as "switch on the sweep before a commit". When they do, ask the question above, only for that switch. |
