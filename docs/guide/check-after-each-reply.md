# The check after each reply

[Back to the front page](../../README.md)

You ask your AI helper for something, and it does it. It can also leave things behind: a script that it needed once, a to-do
list that nobody asked for, or a customer's phone number in a note. And when it says that the work is done, nobody has looked at
how it was built.

HomeKeeper is an add-on for your AI helper that keeps a project tidy. It can have a second AI look, at three moments:

| When | What it looks at | What it looks for |
| --- | --- | --- |
| [After each reply](#after-each-reply) | What your helper just wrote | Things that don't belong, and private details |
| [Before a commit, or before text is sent](#before-a-commit) | New text that wasn't read yet | Mostly private details |
| [Before a push](#before-a-push) | New code | Broken rules, and a clearly better way |

**All three are off until you say yes,** because they use some of your AI plan: what you pay for
your AI helper.

The words on this page:

- **AI helper:** a program that works on your project when you ask it to, such as Claude Code or Codex.
- **Model:** the AI inside such a program. The second one didn't take part in your conversation.
- **Note:** a text file that tells your helper about your project.
- **Git:** the program that keeps every version of a project. A **commit** saves a version on your computer. A **push** sends your
  commits to a server, such as GitHub, where others may see them.
- **Terminal:** a window in which you type commands.
- **Settings file:** `.home-keeper/config.json`, a text file in your project that says what is on. Your helper can change it for
  you.

## After each reply

This look is called the **sweep**. You don't wait for it: it runs while you read the reply.

```mermaid
flowchart TD
    reply["Your helper finishes a reply"] --> model["A second model reads what is new"]
    model --> wrong{"Does something not belong?"}
    wrong -- "no" --> quiet["You hear nothing"]
    wrong -- "yes" --> tell["Your helper looks at it"]
    tell -- "clear" --> fix["It puts it right and tells you"]
    tell -- "not clear, or private" --> ask["It asks you"]
```

**It asks this about each file:**

- Is it a leftover, or a stray list of tasks or ideas?
- Is it in the right folder?
- Is something in it private, or about another project?
- Is it written somewhere else already?

**It reads** new files from start to end, and what was added to notes and settings. It doesn't read pictures, changes to code
that you had already, or what was there before your message.

### When it finds something

You don't have to look anywhere. When you send your next message, your helper gets the list, and ends its reply with a line about
each file.

- **A clear leftover that it just made,** it cleans up. You can [get it back](when-something-goes-wrong.md#get-a-cleaned-up-file-back).
- **For anything else, it asks you.** Answer in your own words, such as "delete it" or "move it to the docs folder".
- **For a stray list of tasks or ideas,** it suggests [where that belongs](set-up-a-project.md#where-ideas-and-tasks-go), and moves
  nothing before your yes.
- **Something private can't wait.** Claude Code asks you at once. Codex can't do that, so there you hear it with your next
  message. Tell your helper to take it out. Or, if it is fine, type `fine finding 1`, with the number that you get.

The second model can be wrong, so your helper looks at the file before it does anything.

It also names each file that your helper wrote outside your project, such as in your home folder. No model reads those.

### Say that a file is fine

Do you want to keep a file that it pointed at? Type this as your whole message, with the folder and
the name of your file:

```text
fine file scripts/once.py
```

The sweep then leaves that file alone, until about a quarter of it has changed. If something private turns up in it, you are
still asked.

- **For more files,** put a comma between them: `fine file a.py, b.py`. A path with spaces needs quotes round it.
- **It counts for everybody on the project,** once you commit it. Your answer is a line in the settings file,
  under `fine_files`. To take it back, delete that line.
- **Only you can say it.** If your helper writes that line in the settings file for you, the next commit waits until you
  type `fine file` and the name yourself.

For a list of tasks that you keep on purpose, give the file a limit of its own in [the settings](settings-and-commands.md#settings), such as
`"TASKS.md": 700` under `limits`, for at most 700 words. The sweep then doesn't call it stray.

## Before a commit

The look after a reply can come too late: your helper may commit before its reply is finished. Or you commit something that you
typed yourself. So the sweep can also read new text right before a commit.

The same goes for text that your helper is about to send to a server such as GitHub, where others can read it: a task, a comment,
or a request to add its work to the project.

```mermaid
flowchart TD
    commit["A commit, or text that is about to be sent"] --> read["A second model reads what is new, for at most 20 seconds"]
    read --> private{"May something be private?"}
    private -- "no" --> through["It goes through"]
    private -- "yes" --> wait["It waits for your answer"]
```

If it waits, you see this, with the file and the line. A key is a secret code that opens an account, like a password:

```text
home-keeper: this commit waits, because a second model
found something in it that may be private
  - finding 1: docs/club.md, line 3, may hold something
    private, such as details of a real person, a password
    or a key
```

- **It shouldn't be there?** Tell your helper to take it out.
- **It is fine?** Type `fine finding 1` as your whole message, with the number that you see. Only these words count
  here, and not "yes, that's OK", because your helper must not be able to answer for you.
- **You don't answer?** Then it goes on waiting.

Your yes counts for that text in every file of the project. If the same text is about to be sent to a server, you are asked once
more.

**Most commits don't wait.** A stray script or a list in the wrong place never holds one up, and text that was read before isn't
read again. In our trials, a commit with new text took 3 to 10 seconds longer.

**When it can't be read, your work goes on.** The model can be too slow or missing, or there can be more than 8,000 new words. One
line then says that it wasn't checked.

## Before a push

Your helper says that it's done, and pushes. Weeks later you find out that it broke your own rules, or that there was a much
simpler way. A **review** looks at the code before it goes out.

```mermaid
flowchart TD
    push["Your helper wants to push"] --> new{"Is there code that nobody reviewed?"}
    new -- "no" --> goes["The push goes ahead"]
    new -- "yes" --> review["Fresh helpers review it"]
    review --> fix["Your helper fixes what clearly breaks your rules"]
    fix --> goes
```

**You type nothing.** HomeKeeper turns the push back once. Your helper then starts new helpers that know nothing of your
conversation. They check the code, and then a fresh one asks if there is a clearly better way.

The checking needs a review skill: a set of instructions for an AI helper that you add yourself, such as `code-review` from
[`mattpocock/skills`](https://github.com/mattpocock/skills). Without one, only the last question is asked.

**You decide about the rest.** Your helper fixes what clearly breaks a rule that you wrote down, and makes small, safe
improvements. Anything bigger, and every matter of taste, it brings to you with its advice.

- **A push is never kept back for good.** If the review can't run, your helper pushes again, and a line says that nobody finished
  a review.
- **When you push by hand,** nothing is stopped. A line says how much code nobody reviewed.
- **Code that you don't push** gets its review after a day, or at about 500 changed lines.
- **The same code isn't reviewed twice,** and notes and settings aren't reviewed at all.

To see what waits for a review, run this in a terminal, in your project's folder:

```sh
python3 .home-keeper/home_keeper.py review status
```

## Switch each one on or off

**On:** type `/home-keeper:home-setup` in Claude Code, or `$home-keeper:home-setup` in Codex. It asks about the sweep first:
after each reply, before each commit, or both. Then it asks about the review. It says what each costs. If your project is set up
already, tell it which one you want. If you don't have HomeKeeper yet, begin with the [quick start](install.md).

**In Codex,** one more step is needed. Type `/hooks`: you see the commands that HomeKeeper wants to run by itself. Trust each of
them, and open Codex again.

**Off:** ask your helper to switch it off. In the settings file, that switch then says `false`, which means off:

| The switch | What it is for |
| --- | --- |
| `sweep.after_reply` | The look after each reply |
| `sweep.at_commit` | The look before a commit, and before text is sent |
| `review.before_push` | The review before a push |

You can also [switch them on by hand](settings-and-commands.md#switch-a-part-on-yourself), which takes a few more steps.

## What it costs, and who sees your text

- **Each look uses some of your AI plan.** The review uses the most: see [what a review
  costs](what-it-costs.md#what-a-review-uses), and [what everything used in your project](what-it-costs.md#see-what-it-used-in-your-project).
- **The company behind your helper sees the text:** Anthropic for Claude Code, OpenAI for Codex. That includes a file with
  passwords, if your helper wrote one. Read [which company sees what](what-it-costs.md#which-company-it-is).

### Use another model

A smaller model, such as Claude Haiku, uses less of your plan. Ask your helper for it: "use Haiku for the sweep".

1. **You hear which company would see the text.** Nothing is sent yet.
2. **You say yes** by typing `use model 1` as your whole message, with the number that you get.
3. **It is tried on ten made-up examples,** and you hear how many it got wrong. That shows that it works, not how good it is.
4. **You decide** if it does the sweep from then on.

It can be a Claude model through Claude Code, or a model from OpenAI through Codex, and not one on your own computer. Your yes is
only for you, on this computer and in this project. To take it back, run this in a terminal, in your
project's folder. It deletes every yes that you gave for another model in this project:

```sh
git config --local --unset-all home-keeper.model
```

## What it can't do

- **It can miss something.** In one trial it missed a phone number and an address that looked made up. Don't rely on it for
  passwords, or for what must stay secret.
- **It can take your words for your helper's,** if you type in a file while your helper works.
- **It doesn't warn you about files that never go into a commit.** Projects often keep their passwords in such a file on purpose.
  If the same words turn up in a commit, that commit waits.
- **It doesn't read the message that goes with a commit.** A [list of private names](private-names.md) is
  checked there.
- **It doesn't stop a push because of something private.** That is looked for before the commit. If it is found only later, your
  helper is told not to push, and nothing stops it.
- **It can't tell if a review was any good,** only that one was done.
- **A helper that is out to cheat can get past it.**
- **Nobody tried it on Windows yet.** The trials were on a Mac, in small, made-up projects.

## Where to go next

- [Get a cleaned-up file back](when-something-goes-wrong.md#get-a-cleaned-up-file-back)
- [Keep private names out](private-names.md): a check without AI, for names that you choose
- [Every setting](settings-and-commands.md#settings), such as how long a commit waits
- [Back to the front page](../../README.md)
