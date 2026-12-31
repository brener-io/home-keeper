# HomeKeeper

An AI helper forgets everything between conversations, so it relies on notes. HomeKeeper keeps those notes short and true.

**One setup, and nothing changes before your yes.**

<img src="docs/guide/before-and-after.svg" width="480" alt="One setup turns long, messy notes into short, true ones.">

Notes are text files for your AI helper.

## Start in three steps

First check [what you need](docs/guide/install.md#what-you-need).

**1. Open your project in your AI helper,** such as Claude Code or Codex. Paste this:

```text
Install HomeKeeper for me from
github.com/brener-io/home-keeper
in the way its README gives
for this tool. Then tell me what
to type next. Don't start it yet.
```

**2. Type what it tells you to.** That starts the setup.

**3. Say yes or no to its plan.** After your yes, it shortens long notes. Later, it warns about long or misplaced notes.

**Not sure? [Take a first look](docs/guide/first-look.md)**: it changes nothing. Or [try it first](docs/guide/try-it-first.md).

Or install it yourself. A terminal is a window for typed commands.

<details>
<summary><b>Claude Code</b></summary>

```text
/plugin install home-keeper --marketplace brener-io/home-keeper
```

Press Enter for all your projects. Or in a terminal:

```sh
claude plugin install home-keeper --marketplace brener-io/home-keeper
```

Then type `/home-keeper:home-setup`. Unknown? Reopen Claude Code.

</details>

<details>
<summary><b>Codex</b></summary>

In a terminal:

```sh
codex plugin marketplace add brener-io/home-keeper
codex plugin add home-keeper@home-keeper
```

Reopen Codex and type `$home-keeper:home-setup`.

</details>

<details>
<summary><b>Another AI helper</b> (only tried with Codex)</summary>

In a terminal, in your project's folder, with [Node.js](https://nodejs.org) (free):

```sh
npx skills add brener-io/home-keeper
```

Pick all five, keep pressing Enter, but refuse `find-skills`. Reopen your helper and type `/home-setup` (`$home-setup` in Codex).

</details>

## Five skills

Type a name to start one, often with `home-keeper:` in front.

Skill | What it does
--- | ---
[`home-setup`](docs/guide/set-up-a-project.md) | Start here, once per project.
[`home-repair`](docs/guide/clean-up-notes.md) | Cleans up all your notes.
[`home-architecture`](docs/guide/architecture.md) | Describes how your project fits together.
[`home-best`](docs/guide/let-the-agent-decide.md) | Makes a choice you can't judge.
[`home-handoff`](docs/guide/new-conversation.md) | Lets a new conversation continue the last one.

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
