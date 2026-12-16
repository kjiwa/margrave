"""What the host decides about a player's words: whether they name someone, and how a
command is typed."""

from collections.abc import Callable
from typing import NamedTuple

__all__ = ["TextPolicy"]


class TextPolicy(NamedTuple):
    """The host's rules for a player's words. `names_someone(text)` is true when `text`
    carries a personal identifier, which keeps it out of what the game stores.
    `command(noun, verb, *values)` is the command as a player types it, for messages
    that tell a player what to type.
    """

    names_someone: Callable[[str], bool]
    command: Callable[..., str]
