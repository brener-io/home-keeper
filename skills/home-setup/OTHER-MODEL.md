# Another model for the sweep

For two cases only: the person asked for another model by themselves, or `sweep.model` in the settings names one already. The
sweep is switched on first, the way [SWEEP.md](SWEEP.md) says, with its hooks: they are what hears the person's yes.

## Which ones can be used

| Tool | Models | Who sees the text |
| --- | --- | --- |
| `claude`, for Claude Code | The Claude models, such as `haiku`, `sonnet` or a full name | The company that Claude Code is set up to use: Anthropic, Amazon, Google or Microsoft |
| `codex`, for Codex | OpenAI's models, such as `gpt-6-luna` | OpenAI. The sweep starts Codex without the person's own settings, so another company set there isn't used. |

The person can choose the model of the other tool, when that one is installed and signed in too: they work in Claude Code, and
a model of OpenAI looks. For any other model, say that the sweep can't use it.

`try_model.py` finds out the company and says it. When it says that the company can't be known, pass that on as it is, and
name nobody yourself.

## Try it

1. In the project's folder, run `python3 <this skill's folder>/try_model.py claude haiku`, with the tool and the model that
   they chose. Without a yes it sends nothing, and prints who would see the text and what the person has to type. The number in
   it exists only once the command has printed it.
2. Tell the person both in your own reply, with what the yes covers, and end the reply there: **"(Company) then sees ten made-up
   examples now. If you choose this model after that, it also sees what the sweep reads here, without another yes to
   (company)."** The yes is their whole message, such as `use model 1`. home-keeper reads it before you do, and tells you that
   it worked. Any other yes doesn't count, and you can't type it for them.
3. Run the same command again. It now asks the model ten times about made-up files, which takes about a minute and some of the
   plan of that tool. Nothing of the project goes there. If you are Codex, ask for permission to run it outside the sandbox this
   time, because the model needs the network.
4. Give the person the figures: how many problems it missed, how many false alarms it gave, and how many answers didn't come.
   Say beside them that ten examples say little, and pass on a warning if there is one. A warning is no refusal.
5. Ask: **"Shall this model do the sweep in this project from now on? (Company) then sees what the sweep reads here."** After a
   yes, set `sweep.model` to the tool and the model, such as `"claude haiku"`. To go back to the usual one, set it to `""`.

If the model gives no answer at all, the command says why, such as a tool that isn't installed or signed in, or a name that
doesn't exist. Tell the person, and leave the settings as they are. Installing and signing in is theirs to do.

**Done when** `python3 .home-keeper/home_keeper.py check` says nothing about the settings, and the person knows this:
`sweep.model` is shared through Git, and each yes isn't. Everybody else on the project is told who sees the text, and the sweep
reads nothing of theirs before their own yes.

## The settings name one already

Somebody on the project chose it, and that is no yes from this person. In the question about the sweep in
[SWEEP.md](SWEEP.md), name this model and its company in place of the usual ones: points 1 and 2 above say how. If they say no,
nothing of theirs is sent. They hear about it once a day at most, for as long as the setting is there. With `sweep.at_commit`
on, each commit with new text also says that it wasn't checked.
