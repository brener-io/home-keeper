# Offer setup, once

The person typed another home skill, in a project where home-keeper isn't set up. That skill works without setup, so this is
one question and never a condition.

Go straight on with what they asked, without a word about setup, when one of these holds:

- `setup.done` is `true` in `.home-keeper/config.json`
- you offered it earlier in this conversation
- another agent sent you to that skill, and not the person

Otherwise your whole reply is this question, with their own request in it, and then you wait:

**"home-keeper isn't set up in this project yet. Do you want to do that first? Then type `/home-setup`: it asks you a few
questions, and changes nothing before your yes. If not, I go straight on with (what they asked for)."**

In Codex, write `$home-setup`.

- **They want setup:** they type that, or you ask them to, because only they can start it. When setup is done, go on with what
  they asked for.
- **Any other answer,** such as "no", "not now" or more about their request, is a no to setup and a yes to their request.
  Do the work in this same turn, all of it, before you reply: a reply that only says you will go on leaves them with nothing.
  Leave setup out of the rest of this conversation.
