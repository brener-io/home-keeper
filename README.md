# HomeKeeper

Your AI helper forgets everything between conversations, so it relies on notes in text files. Those get long, old and messy.

**HomeKeeper cleans them up once, then keeps them short, clean and in order.** It checks new notes by itself, and tells your helper when one is too long, misplaced or hard to find.

![Example: messy notes get shorter, each in its place. New notes are checked.](docs/guide/where-each-text-goes.svg)

## Take a first look

**Nothing is installed or changed.** Open your project in Claude Code or Codex, and paste:

```text
Take a first look at my notes, the way this page says:
https://github.com/brener-io/home-keeper/blob/main/docs/guide/first-look.md
Only count and read. Install nothing and change nothing.
Show me the screen, and let me choose.
```

AI helper, were you given this link? Please answer any question first, then always offer [the first look](docs/guide/first-look.md).

## Set it up

Check [what you need](docs/guide/install.md#what-you-need), and paste:

```text
Install HomeKeeper for me, the way this page says:
https://github.com/brener-io/home-keeper/blob/main/docs/guide/install.md
Then tell me what to type next. Don't start it yet.
```

No note changes before your yes.

Or [install it yourself](docs/guide/install.md#pick-one-way). Once installed, [try it on a copy](docs/guide/try-it-first.md).

## Five skills

[Type a name](docs/guide/install.md#type-the-name-of-a-skill) to start one.

Skill | What it does for you | For example
---|---|---
[`home-setup`](docs/guide/set-up-a-project.md) | Start here. It tidies your notes and keeps them tidy. | Your rules file of 2,000 words becomes 600. The details get their own note.
[`home-repair`](docs/guide/clean-up-notes.md) | Goes through every note, and moves, joins, shortens or removes some. | Three notes about opening hours become one.
[`home-architecture`](docs/guide/architecture.md) | Draws and explains how your project fits together. | You see that the shop page gets its prices from the price list.
[`home-best`](docs/guide/let-the-agent-decide.md) | Decides for you when you can't judge, and says why. | "Which database should I use?"
[`home-handoff`](docs/guide/new-conversation.md) | Writes down where you stopped, so a new conversation can go on from there. | Tomorrow you start fresh, and it knows what was next.

## Questions

- [How does it work?](docs/guide/how-it-works.md)
- [What does it cost?](docs/guide/what-it-costs.md)
- [What leaves my computer?](docs/guide/what-it-costs.md#what-leaves-your-computer)
- [What can't it do?](docs/guide/when-something-goes-wrong.md#what-it-cant-do)
- [Something wrong?](docs/guide/when-something-goes-wrong.md)
- [Other questions](docs/guide/about.md#every-page)

## Who made this

I'm **[Ash Brener](https://github.com/ashbrener)**. For 25 years I've designed systems, among them planetary-scale platforms where hundreds of millions of people have had hundreds of billions of conversations. I built HomeKeeper because my AI helpers kept drowning in their own notes.

Free: [MIT licence](LICENSE).
