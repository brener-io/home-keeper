# HomeKeeper

An AI helper forgets everything between conversations, so it relies on notes. HomeKeeper keeps those notes short and true.

**One setup, and nothing changes before your yes.**

<img src="docs/guide/before-and-after.svg" width="480" alt="One setup turns long, messy notes into short, true ones.">

Notes are text files that your AI helper writes and reads.

## Start in three steps

**1. Open your project in your AI helper,** such as Claude Code or Codex. Paste this:

```text
Install HomeKeeper for me from
github.com/brener-io/home-keeper
in the way its README gives
for this tool. Then tell me what
to type next. Don't start it yet.
```

**2. Type what it tells you to.** That starts the setup.

**3. Say yes or no.** Setup shows its plan first. After your yes, it shortens notes that are too long. Later, it warns you when one is too long or out of place.

Or install it yourself:

<details>
<summary><b>Claude Code</b></summary>

In Claude Code. Press Enter on the screen that opens:

```text
/plugin install home-keeper --marketplace brener-io/home-keeper
```

Then type `/home-keeper:home-setup`.

</details>

<details>
<summary><b>Codex</b></summary>

In a terminal:

```sh
codex plugin marketplace add brener-io/home-keeper
codex plugin add home-keeper@home-keeper
```

Then open Codex and type `$home-keeper:home-setup`.

</details>

<details>
<summary><b>Another AI helper</b> (only tried with Codex)</summary>

In a terminal, in your project's folder (needs Node.js):

```sh
npx skills add brener-io/home-keeper
```

Then open it and type `/home-setup` (`$home-setup` in Codex).

</details>

## Five skills

A skill is a job that your AI helper does when you type its name.

| Skill | What it does |
| --- | --- |
| `home-setup` | Start here, once per project. |
| `home-repair` | Cleans up all your notes, if setup wasn't enough. |
| `home-architecture` | Writes down how your project fits together. |
| `home-best` | Makes a choice you can't judge, and explains it. |
| `home-handoff` | Lets a new conversation continue the last one. |

## Questions

- [How does it work?](docs/guide/everything.md#how-it-works)
- [What does it cost?](docs/guide/everything.md#see-what-it-costs)
- [What leaves my computer?](docs/guide/everything.md#what-leaves-your-machine)
- [What can't it do?](docs/guide/everything.md#what-it-cant-do)
- [Where are the settings?](docs/guide/everything.md#settings)

Old bookmark? [It's all here.](docs/guide/everything.md)

## Who made this

I'm **[Ash Brener](https://github.com/ashbrener)**. For 25 years I've designed systems, among them planetary-scale platforms where hundreds of millions of people have had hundreds of billions of conversations. I built HomeKeeper because my AI helpers kept drowning in their own notes.

Free to use, under the [MIT licence](LICENSE).
