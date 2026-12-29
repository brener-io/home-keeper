"""
The one kind of error that a person can fix.
"""

from __future__ import annotations


class SetupError(Exception):
    """
    Something is wrong with the setup, not with the notes.
    """
