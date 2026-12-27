# Offer setup, once

The person typed another home skill, in a project where home-keeper isn't set up. That skill works without setup, so this is
one question and never a condition.

Go straight on with what they asked, without a word about setup, when one of these holds:

- `setup.done` is `true` in `.home-keeper/config.json`
- you offered it earlier in this conversation
- another agent sent you to that skill, and not the person

Otherwise your whole reply is this question, with their own request in it, and then you wait:

**"home-keeper isn't set up in this project yet. Setup asks you a few questions, and changes nothing before your yes. Shall I
do that first, or go straight on with (what they asked for)?"**

- **Set it up:** follow [SKILL.md](SKILL.md). When it is done, go on with what they asked for.
- **Any other answer,** such as "no", "not now" or more about their request, is about setup only: do what they asked for now,
  all of it, and leave setup out of the rest of this conversation.
