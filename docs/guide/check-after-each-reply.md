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

**All three are off until you say yes,** because they use some of your AI plan, which is what you pay for your helper.

**A few words first:**

- **AI helper:** a program that works on your project when you ask it to, such as Claude Code or Codex.
- **Model:** the AI inside such a program. The second one didn't take part in your conversation.
- **Note:** a text file whose name ends in `.md` or `.mdx`, which tells your helper about your project.
- **Git:** the program that keeps every version of a project. A **commit** saves a version on your computer. A **push** sends your
  commits to a website, such as GitHub, where others may see them.
- **Terminal:** a window for typed commands.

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

**It asks this about each file:** Is it a leftover, or a stray list of tasks or ideas? Is it in the right folder? Is something in
it private, or about another project? Is it written somewhere else already?

**It reads** new files, and what was added to notes and settings. It doesn't read pictures, changes to code that you had already,
or what was there before your message.

### When it finds something

When you send your next message, your helper gets the list, and ends its reply with a line about each file.

- **A clear leftover that it just made,** it cleans up. You can [get it
  back](when-something-goes-wrong.md#get-a-cleaned-up-file-back).
- **For anything else, it asks you.** Answer in your own words, such as "delete it" or "move it to the docs folder".
- **For a stray list of tasks or ideas,** it suggests [where that belongs](set-up-a-project.md#where-ideas-and-tasks-go).
- **Something private can't wait.** Claude Code asks you at once. Codex can't do that, so there you hear it with your next
  message. Tell your helper to take it out. Or, if it is fine, type `fine finding 1`, with the number that you get.

It also names each file that your helper wrote outside your project, such as in your home folder. No model reads those.

### Say that a file is fine

Do you want to keep a file that it pointed at? Type this as your whole message, with the folder and the name of your file:

```text
fine file scripts/once.py
```

The sweep then leaves that file alone, until [a good part of it](settings-and-commands.md#the-sweep) has changed. If something
private turns up in it, you are still asked.

- **For more files,** put a comma between them: `fine file a.py, b.py`. Is there a space in a name? Then put quotes round it, with
  the folder: `fine file "my notes/plan.md"`.
- **It counts for everybody on the project,** once you commit it. Your answer is a line under `fine_files` in the
  [settings](settings-and-commands.md#settings). Commit it on the computer where you typed it, because on another one that commit
  waits. To take it back, delete that line.
- **It goes along when the file gets another name,** but it doesn't count for a copy of the file.
- **Only you can say it.** If your helper writes that line for you, the next commit waits until you type it yourself.

For a list of tasks that you keep on purpose, give the file a [limit of its own](settings-and-commands.md#your-notes), such as
`"TASKS.md": 700`. The sweep then doesn't call it stray.

## Before a commit

The sweep after a reply can come too late: your helper may commit before its reply is finished. Or you commit something that you
typed yourself. So the sweep can also read new text right before a commit. The same goes for text that your helper is about to
send to a website such as GitHub: a task, a comment, or a request to add its work to the project.

```mermaid
flowchart TD
    commit["A commit, or text that is about to be sent"] --> read["A second model reads what is new, for a few seconds"]
    read --> private{"May something be private?"}
    private -- "no" --> through["It goes through"]
    private -- "yes" --> wait["It waits for your answer"]
```

If it waits, you see the file and the line. A key is a secret code that opens an account, like a password:

```text
home-keeper: this commit waits, because a second model
found something in it that may be private
  - finding 1: docs/club.md, line 3, may hold something
    private, such as details of a real person, a password
    or a key
```

- **It shouldn't be there?** Tell your helper to take it out.
- **It is fine?** Type `fine finding 1` as your whole message, with the number that you see. "Yes, that's OK" doesn't count,
  because your helper must not be able to answer for you.
- **You don't answer?** Then it goes on waiting.

Your yes counts for that text in every file of the project. The same thing in other words is new text, so then you are asked
again. You are also asked once more if the text is about to be sent to a website.

**Most commits don't wait.** A stray script or a list in the wrong place never holds one up, and text that was read before isn't
read again.

**When it can't be read, your work goes on.** The model can be too slow or missing, or there can be [too much new
text](settings-and-commands.md#the-sweep). One line then says that it wasn't checked.

## Before a push

A **review** looks at the code before it goes out: does it break your own rules, or is there a much simpler way?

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
- **Code that you don't push** gets its review too, after [some time or many changed
  lines](settings-and-commands.md#the-review-before-a-push).
- **The same code isn't reviewed twice,** and notes and settings aren't reviewed at all.

To see what waits for a review, type this in a terminal, in your project's folder:

```sh
python3 .home-keeper/home_keeper.py review status
```

## Switch each one on or off

**On:** type `home-setup`, [the way your helper wants it](install.md#type-the-name-of-a-skill), and say which one you want. It
says what each costs. In Codex, you then [trust the hooks](set-up-a-project.md#in-codex-trust-the-hooks). If you don't have
HomeKeeper yet, [install it](install.md) first.

**Off:** ask your helper to switch it off, such as "switch off the sweep before each commit". Does a commit wait already? Then
[that isn't enough by itself](when-something-goes-wrong.md#pause-it).

## What it costs, and who sees your text

See [what each one uses](what-it-costs.md#what-uses-ai) of your AI plan, and [which company sees the
text](what-it-costs.md#what-leaves-your-computer).

### Use another model

A smaller model, such as Claude Haiku, uses less of your plan. Ask your helper for it: "use Haiku for the sweep".

1. **You hear which company would see the text.** Nothing is sent yet.
2. **You say yes** by typing `use model 1` as your whole message, with the number that you get.
3. **It is tried on ten made-up examples,** and you hear how many it got wrong. That shows that it works, not how good it is.
4. **You decide** if it does the sweep from then on.

It can be a Claude model through Claude Code, or a model from OpenAI through Codex, and not one on your own computer. Your yes is
only for you, on this computer and in this project. To take back every such yes, type this in a terminal, in your project's
folder:

```sh
git config --local --unset-all home-keeper.model
```

## What it can't do

- **It can be wrong, and it can miss something.** In one trial it missed a phone number and an address that looked made up. Don't
  rely on it for passwords, or for what must stay secret.
- **It can take your words for your helper's,** if you type in a file while your helper works.
- **It doesn't warn you about files that never go into a commit.** Projects often keep their passwords in such a file on purpose.
  If the same words turn up in a commit, that commit waits.
- **It doesn't read the message that goes with a commit.** A [list of private names](private-names.md) is checked there.
- **It doesn't stop a push because of something private.** That is looked for before the commit. If it is found only later, your
  helper is told not to push, and nothing stops it.
- **It can't tell if a review was any good.** Your helper can even say that one was done when nothing shows it. Then the push goes
  ahead, and a line says so.
- **A helper that is out to cheat can get past it.**

## Where to go next

- [Keep private names out](private-names.md): a search without AI, for names that you choose
- [What it costs, and what leaves your computer](what-it-costs.md)
