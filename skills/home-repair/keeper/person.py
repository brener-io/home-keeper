"""
What an agent is told when only the person may do something.
"""

from __future__ import annotations

from keeper.errors import SetupError
from keeper.settings import OWN_COMMAND
from keeper.wording import start_sentence


def explain_typing(typed: str, command: str, project: str = "") -> str:
    return (
        f'They type "{typed}" as their whole message to you, and you are told when it worked. If you aren\'t told,'
        f" {explain_terminal(command, project)}"
    )


def explain_terminal(command: str, project: str = "") -> str:
    return (
        f"they run this in {project or 'the project'}, in a new terminal window that no agent started:"
        f" {OWN_COMMAND} {command}"
    )


def refuse_an_agent(how: str) -> SetupError:
    """
    What an agent gets that answers for the person, with how the person can do it.
    """
    return SetupError(f"Only the person can say this. {start_sentence(how)}")
