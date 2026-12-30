# What it costs, and what leaves your computer

[Back to the front page](../../README.md)

You pay for your AI helper, and it can only do so much before you reach the limit of your plan. An add-on that quietly uses a part
of that is no help. And what an AI reads goes to the company that runs it, so you want to know what that is.

HomeKeeper is an add-on that keeps the notes in your project short and true. The add-on itself is free. **Everything it does by
itself with AI is off until you say yes.** This page says what each part uses, and who gets to see what.

**A few words first:**

- **AI helper:** a program such as Claude Code or Codex, which reads and changes the files of your project.
- **Project:** a folder with files that you and your helper work on. A **note** is a text file in it that tells your helper how
  things work.
- **Model:** the AI inside such a program. It runs on the computers of a company, and not on yours.
- **Plan:** what you pay for your helper. With a subscription, you reach its limit sooner when more AI is used. If you pay for
  what you use, the bill goes up.
- **Token:** a piece of a word. AI use is counted in tokens. A page of text is several hundred of them.
- **Commit:** saving a step in the history of your project, with the program Git. A **push** sends those steps to a website such
  as GitHub.
- **Terminal:** a window for typed commands.

## What is free

These use no AI, and send nothing. A small program on your own computer does them:

- the [four rules](how-it-works.md#the-four-rules) for your notes, such as how long one may be
- the search for [private names](private-names.md) from your list
- the reminder that a conversation is getting full
- every command that you type in a terminal, such as `check`, `undo` and `cost`

Your helper does read what this program says. Mostly that is a few lines. When the program stops a commit, for example because it
found a private name, your helper has to give one more answer. That is all that these parts use of your plan.

## What uses AI

In a **look**, a second AI model reads what is new and says if something doesn't belong. In a **review**, new helpers check the
code that your helper wrote.

| What | When it runs | AI use, each time | How long you wait | What the company sees |
| --- | --- | --- | --- | --- |
| [A look after each reply](check-after-each-reply.md#after-each-reply) | Off until your yes | About 3,000 tokens in Claude Code, and 15,000 in Codex | Not at all: it runs while you read | What your helper just wrote, and [parts of your notes](#what-goes-along-with-a-look) |
| [A look before a commit](check-after-each-reply.md#before-a-commit), or before your helper sends a text | Off until your yes | As much as a look after a reply. Nothing if a look read that text already. | Mostly 3 to 10 seconds, and 20 at most | That text, also what you typed yourself, and [parts of your notes](#what-goes-along-with-a-look) |
| [A review before a push](check-after-each-reply.md#before-a-push) | Off until your yes | [The most of all](#what-a-review-uses) | Until the review is done. We didn't time it. | The new code, and what the new helpers open to understand it |
| [The note for a new conversation](new-conversation.md) | Off until your yes | Reading the note, at most about four pages | Not at all | That note |
| [Trying another model](check-after-each-reply.md#use-another-model) for the looks | Only when you ask for it, and say yes | Ten looks, once | Until it has done them | Ten made-up examples, and nothing of yours |
| [The skills](how-it-works.md): jobs that your helper does when you type their name to it | Only when you type it | Depends on your project. We didn't measure it. | Until the job is done | [What your helper reads for it](#what-each-skill-reads) |

**The company** is the one behind your helper: Anthropic for Claude Code, and OpenAI for Codex. There are [a few
exceptions](#which-company-it-is).

The figures for a look come from our trials, with a few short files. More text costs more. In Codex, most of the 15,000 are
Codex's own instructions. It reads those again each time, which costs less than new text.

### What a review uses

It grows with your code, and with the model that you use. These are two real sessions, with the same 29 changed lines and a small
model:

| | Helpers that it started | Tokens read | Read again, which costs less | Tokens written |
| --- | --- | --- | --- | --- |
| Claude Code | 3 | 86,000 | 1,090,000 | 20,500 |
| Codex | 2 | 13,000 | 447,000 | 2,900 |

So a review reads far more than a look, though most of it is text that it reads again. How much of your plan that is, depends on
your plan. Reviews of large changes weren't tried.

## What leaves your computer

HomeKeeper has no website or account that your files go to, so its makers see nothing. What leaves your computer goes through your
own helper, with your own sign-in, to the company behind it. That company sees what your helper reads anyway. With a part of
HomeKeeper switched on, it sees more.

### What goes along with a look

The model needs to know what your project is about. So each look, after a reply or before a commit, sends:

- **the new text:** new files from start to end, and what was added to notes and settings. That includes a file with passwords, if
  your helper wrote one.
- **the names of your other files,** at most 200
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

If you save a note for a new conversation in Claude Code and go on in Codex, or the other way round, the second company sees that
note too.

### Which company it is

You don't need a new account, because each look goes through the helper that you use already:

| You use | The model that looks | Who sees the text |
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

## See what it used in your project

Ask your helper to run this and show you the answer. Or type it yourself in a terminal, in the folder of your project:

```sh
python3 .home-keeper/home_keeper.py cost
```

You get the last 7 days. For 30 days, type the same line with ` --days 30` at the end. It looks like this, with made-up figures:

| What ran | Times | New | Cached | Written | Next to a full conversation |
| --- | --- | --- | --- | --- | --- |
| Held text (about) | 1 | 700 (0.2%) | 41,000 (0.4%) | 80 (0.1%) | 11% |
| Sweep | 12 | 45,000 (14%) | 0 | 1,100 (2.0%) | 13% |

- **Sweep** is the name for the looks. **Held text** is a commit or a text that was stopped. Stopping it was free, but your helper
  needed one more answer.
- **New** is what a model read for the first time. **Cached** is what it read again, which costs less. **Written** is its answer.
- **The percentages in brackets** are shares of all the AI that you used in this project with the same helper.
- **The last column** compares it with something you know: the most that fits in one conversation. A look takes no room in your
  own conversation.
- **"About" means an estimate.** The rest is exact.

**What it doesn't show:** the few lines that your helper reads along with your message, and the skills that you type. For those,
type `/usage` to Claude Code, or `/status` to Codex. It says so when something else is missing. Claude Code, for example, throws
its records away after 30 days.

It shows tokens and no money, because the price depends on your plan. The command itself uses no AI. To count, it reads the
records of your conversations that your helper keeps on your computer. It prints only numbers, and sends nothing.

**What HomeKeeper saves you,** because your helper has less to read, nobody has measured yet.

## Is it too much?

Ask your helper to [switch a part off](check-after-each-reply.md#switch-each-one-on-or-off). The free parts go on working. Or use
[a smaller model](check-after-each-reply.md#use-another-model) for the looks.

## Where to go next

- [The check after each reply](check-after-each-reply.md): what the looks and the review do for you
- [When something goes wrong](when-something-goes-wrong.md)
- [Back to the front page](../../README.md)
