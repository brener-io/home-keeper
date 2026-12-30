# Let the agent decide

[Back to the front page](../../README.md)

Your AI helper asks: "A queue, or a cron job?" Both let a program do something later, but you have never heard of them. So you
guess, or you say yes to the first thing on the list. A choice like that is quickly made and hard to undo. A month later nobody
knows why it was made.

HomeKeeper is an add-on for your AI helper, something extra that you install. It keeps the notes in your project short and true.
`home-best` is one of its skills, which are jobs that your AI helper does when you type their name. Your helper then makes the
choice itself, tells you why in plain words, and writes it down.

**A few words first:**

- **AI helper:** a program such as Claude Code or Codex, which reads and changes the files of your project. It is also called an
  **agent**.
- **Project:** the folder with everything you are building. **Code** is the part of it that a computer runs.

## When to use it

- When your helper asks something that you can't judge.
- When you have such a question of your own.
- When your helper has just finished something, and you wonder whether it could be better.

It works in any project, also when you use nothing else of HomeKeeper there.

## What you type

`/home-best`, in the window where you talk to your AI helper. In Codex it is `$home-best`. While you type, a list can appear
with a longer name, `home-keeper:home-best`. That is the same skill, so pick it.

If you type only the name, it answers the question that your helper just asked you. You can also put your own question behind
it:

```text
/home-best Should the shop send its
emails at once, or a bit later?
```

- HomeKeeper has to be on your computer first: [install it](everything.md#quick-start).
- Setting HomeKeeper up is a second step, which switches it on for one project. If that wasn't done here, your helper first asks
  if you want it. You can say no.

## What you get to see

It looks at your project first. Then, for each question, you get a short answer with these five parts:

- **Decision:** what will be done
- **Why:** the reasons that settled it
- **What it costs:** what gets harder, and how hard it is to go back
- **Turned down:** the other choices, and why not those
- **Look at it again if:** what would make this the wrong choice

If it had to guess something that only you know, such as how many people will use it, it says so.

**If you type only the name and no question is open,** it looks at the work that was just finished, and asks itself whether
there is a clearly better way. "It's fine as it is" is a good answer. If it finds a mistake, it tells you that first.

```mermaid
flowchart TD
    typed["You type<br/>home-best"] --> open{"Is there<br/>a question?"}
    open -- "yes" --> decide["It decides, and<br/>tells you why"]
    open -- "no" --> done{"Is there a<br/>better way?"}
    done -- "no" --> fine["It's fine as it is"]
    decide --> size{"Is the change<br/>small and safe?"}
    done -- "yes" --> size
    size -- "yes" --> change["It makes<br/>the change"]
    size -- "no" --> wait["It waits<br/>for your yes"]
```

## What waits for your yes

A change is **small and safe** when it belongs to the work you are doing, can be undone, needs nothing new installed, and
changes nothing for the people who use your project. Your helper makes such a change without asking. These always wait:

- **Deleting** something
- **Publishing** something, which is putting it online, or sending it to somebody
- **Spending money**
- **Changing who can see private things**
- **Anything big,** such as something new that your project can do
- **Repairing a mistake** that it found
- **Undoing a decision that you made yourself**

For deleting, publishing, money and private things it asks just before it does them. A yes that you gave before you knew the
decision doesn't count.

## Where the decision is kept

Some projects have a note or a folder for decisions. Then it goes there, or in the written plan that the question came from. If
that place is a website such as GitHub, where other people can read along, you see the text first, and it waits for your yes. If
there is no place yet, your helper offers to start one.

Each decision says that the agent made it, so that nobody takes it for yours. You can always change it.

**It can be wrong.** That is why each answer ends with what would make it the wrong choice.

## Where to go next

- [How it works](how-it-works.md): how HomeKeeper keeps the notes in your project short
- [Write the architecture down](architecture.md): so that your helper knows your project better before it decides
- [Go on in a new conversation](everything.md#go-on-in-a-new-conversation): start fresh without losing what was decided
