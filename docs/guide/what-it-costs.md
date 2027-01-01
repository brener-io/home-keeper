# What it costs, and what leaves your computer

[Back to the front page](../../README.md)

You pay for your AI helper, and it can only do so much before you reach the limit of your plan. An add-on that quietly uses a part
of that is no help. And what an AI reads goes to the company that runs it.

HomeKeeper itself is free. **Everything it does by itself with AI is off until you say yes.**

**A few words first:**

- **AI helper:** a program such as Claude Code or Codex, which reads and changes the files of your project.
- **Note:** a text file whose name ends in `.md` or `.mdx`, which tells your helper about your project.
- **Model:** the AI inside such a program. It runs on the computers of a company.
- **Plan:** what you pay for your helper. With a subscription, you reach its limit sooner when more AI is used. If you pay for
  what you use, the bill goes up.
- **Token:** a piece of a word. AI use is counted in tokens. A page of text is several hundred of them.
- **Commit:** saving a step in the history of your project, with the program Git. A **push** sends those steps to a website such
  as GitHub.

## What is free

These use no AI, and send nothing. A small program on your own computer does them:

- the [four rules](how-it-works.md#the-four-rules) for your notes, such as how long one may be
- the search for [private names](private-names.md) from your list
- the look at how full a conversation is
- every command that you type in a terminal, a window for typed commands, except two of those that [run by
  themselves](settings-and-commands.md#what-runs-by-itself): with the sweep on, `check --staged` and `read` ask an AI model

Your helper does read what this program says. Mostly that is a few lines. When the program stops a commit, your helper has to give
one more answer.

## What uses AI

In a **sweep**, a second AI model reads what is new and says if something doesn't belong. In a **review**, new helpers check the
code that your helper wrote. A **handoff** is the short text that one conversation leaves for the next.

| What, and when it runs | AI use, each time | How long you wait | What the company sees |
| --- | --- | --- | --- |
| [A sweep after each reply](check-after-each-reply.md#after-each-reply). Off until your yes. | About 3,000 tokens in Claude Code, and 15,000 in Codex | Not at all: it runs while you read | What your helper just wrote, and [parts of your notes](#what-goes-along-with-a-sweep) |
| [A sweep before a commit](check-after-each-reply.md#before-a-commit), or before your helper sends a text. Off until your yes. | The same. Nothing if a sweep read that text already. | Mostly 3 to 10 seconds, and 20 at most | That text, also what you typed yourself, and [parts of your notes](#what-goes-along-with-a-sweep) |
| [A review before a push](check-after-each-reply.md#before-a-push). Off until your yes. | [The most of all](#what-a-review-uses) | Until the review is done. We didn't time it. | The new code, and what the new helpers open to understand it |
| [The handoff that saves itself](new-conversation.md). Off until your yes. | One or two extra steps, at most twice before a conversation is shortened. Reading it: four pages at most. | While it is saved | That handoff |
| [Trying another model](check-after-each-reply.md#use-another-model) for the sweep. Only when you ask. | Ten sweeps, once | Until it has done them | Ten made-up examples, and nothing of yours |
| [The skills](../../README.md#five-skills), jobs that you start by name. Only when you ask. | Depends on your project. We didn't measure it. | Until the job is done | [What your helper reads for it](#what-each-skill-reads) |

The figures for a sweep come from our trials, with a few short files. More text costs more. In Codex,
most of the 15,000 are its own instructions, which it reads again each time. That costs less.

### What a review uses

It grows with your code, and with the model that you use. In one trial, with 29 changed lines and a small model, Claude Code read
86,000 tokens and wrote 20,500. Codex read 13,000 and wrote 2,900. Both also read a lot of text again, which costs less: 1,090,000
tokens in Claude Code, and 447,000 in Codex. Reviews of large changes weren't tried.

## What leaves your computer

**HomeKeeper sends no usage reports,** and has no website or account that your files go to, so its makers see nothing. What an AI
reads goes through your own helper, with your own sign-in, to [the company behind it](#which-company-it-is). That company sees
what your helper reads anyway. With a part of HomeKeeper switched on, it sees more.

### Which company it is

Each sweep goes through the helper that you use already:

| You use | The model of the sweep | Who sees the text |
| --- | --- | --- |
| Claude Code | Claude Sonnet | Anthropic |
| Codex | GPT 6.2 Sol | OpenAI |

There are two exceptions:

- **Your Claude Code runs through another company.** Some employers set it up with Amazon, Google or Microsoft. Then that company
  gets the text.
- **It goes to a web address of your employer.** Your computer can't tell who is behind that, so ask them.

If you [choose another model](check-after-each-reply.md#use-another-model), you hear which company would see the text before
anything is sent, or that your computer can't tell. Only if your employer set such an address for Codex from a distance,
HomeKeeper doesn't notice it, and names OpenAI.

### What goes along with a sweep

Each sweep sends:

- **the new text:** new files from start to end, and what was added to notes and settings. That includes a file with passwords, if
  your helper wrote one.
- **the names of your other files,** at most 200, and of the notes that your settings allow
- **the start of** `README.md`, `AGENTS.md` and `CLAUDE.md`, the notes that say what your project is and what its rules are
- **up to five passages from your other notes,** the ones that look most like the new text

### What each skill reads

| You type | What the company sees |
| --- | --- |
| `home-setup` | Your settings for this project, the names of your files and some of your notes. If notes are too long, also the code that they are about. And the private names that you type to it: you can [write those in the list yourself](private-names.md#make-your-list) instead. |
| `home-repair` | Your notes and your code |
| `home-architecture` | Your notes and your code. If your project runs somewhere, such as a website, also what is set up there, but only with commands that you agreed to. |
| `home-best` | The code and notes that your question is about. It may also look something up on the web. |
| `home-handoff` | The conversation, your notes and your list of tasks |

If you save a handoff in Claude Code and go on in Codex, or the other way round, the second company sees that handoff too.

### If you install with `npx skills`

[That way to install](install.md#pick-one-way) uses a program of another company, Vercel. It tells Vercel which skills you
install, and for which helper. Everybody can see the totals on Vercel's website, skills.sh. To count nobody twice, Vercel also
makes a code from your internet address, and [says](https://www.skills.sh/privacy) that it throws it away after the hourly count.
To install without being counted, type:

```sh
DISABLE_TELEMETRY=1 npx skills add brener-io/home-keeper
```

Then you also don't see Vercel's security check of the skills.

## See what it used in your project

Ask your helper to run this:

```sh
python3 .home-keeper/home_keeper.py cost
```

You get the last 7 days. For 30 days, put ` --days 30` at the end. It looks like this, with made-up figures:

| What ran | Times | New | Cached | Written | Next to a full conversation |
| --- | --- | --- | --- | --- | --- |
| Held text (about) | 1 | 700 (0.2%) | 41,000 (0.4%) | 80 (0.1%) | 11% |
| Sweep | 12 | 45,000 (14%) | 0 | 1,100 (2.0%) | 13% |

- **Held text** is a commit or a text that was stopped, so your helper needed one more answer.
- **New** is what a model read for the first time. **Cached** is what it read again, which costs less. **Written** is its answer.
- **The percentages in brackets** are shares of all the AI that you used in this project with the same helper.
- **The last column** compares it with the most that fits in one conversation.
- **"About" means an estimate.** The rest is exact.

**What it doesn't show:** the few lines that your helper reads along with your message, and the skills that you type. For those,
type `/usage` to Claude Code, or `/status` to Codex. Claude Code throws its records away after 30 days, so older use is missing.

It shows no money, because the price depends on your plan. It reads the records of your conversations on your computer, uses no AI
and sends nothing.

Nobody has measured yet what HomeKeeper saves you.

## Is it too much?

Ask your helper to [switch a part off](check-after-each-reply.md#switch-each-one-on-or-off). Or use
[a smaller model](check-after-each-reply.md#use-another-model) for the sweep.

## Where to go next

- [The check after each reply](check-after-each-reply.md): what the sweep and the review do for you
- [When something goes wrong](when-something-goes-wrong.md)
