# The skill sets

## The folders to leave alone

| Skill set | Leave alone |
| --- | --- |
| `spec-kit` | `specs/*`, `.specify/*` |
| `mattpocock/skills` | `.scratch/*`, only when its tickets are files |
| Any other, also skills that the list doesn't have | Each folder that its skills say they write notes to |

For any other set, find those folders by reading its skills.

**In the plan,** add a line under the table: the skill sets you found, and that their files are left alone. That is part of "Is
this right?", and no question of its own.

## To put right

`python3 <the script> skills` prints lines under "to put right". Show the person each one, with its number if it has one and
what their yes does:

| The line says | Their yes |
| --- | --- |
| A skill set is here, and the settings don't have it | Its name goes in `setup.skill_sets`, and the folders that it writes notes to go in `ignore`, as [the first part](#the-folders-to-leave-alone) says |
| A skill set is in the settings, and isn't here any more | Its name leaves `setup.skill_sets`. A folder of its own leaves `ignore` once no file is left in it. |
| A skill isn't here, and another one needs it | You install it, the way the next part says |

Ask about all of them in one question that names each: **"Shall I (what the yes does)?"** In a new setup, it goes with the
questions of step 2. Do only what they say yes to. Setup goes on whatever they answer: a missing skill never holds it up.

## Install a missing skill

The command goes in the question, so that they see what it gets and from where:

```bash
npx skills@latest add <source> --skill <the missing skill> -a claude-code -y
```

`<source>` is what the line says the other skill came from. In Codex, `codex` goes in place of `claude-code`.

After the yes, run `npx skills@latest add <source> --list` first. If the missing skill isn't in that list, or the line named
no source, install nothing: say that you don't know where it comes from, and leave it to them. A skill with the same name from
another maker can be something else entirely.

## A no

Leave it as it is. Then tell them how to make it last, with the number from the line: **"Type `skip skills 1` as your whole
message, and home-keeper won't bring it up again."** It is kept on this computer, for them alone, and only they can say it.
A line has a number once the project is set up.

**Done when** `python3 .home-keeper/home_keeper.py skills` shows nothing under "to put right" except what they said no to, and
says that `setup.skill_sets` is right already. A skill that you just installed can need another one: ask about that too.
