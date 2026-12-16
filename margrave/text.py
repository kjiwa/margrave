"""What the host decides about a player's words: whether they name someone, and how a
command is typed."""

from collections.abc import Callable
from typing import NamedTuple

__all__ = ["TextPolicy"]


def _names_no_one(text: str) -> bool:
    return False


def _words(noun: str, verb: str = "", *values: object) -> str:
    return " ".join(str(word) for word in (noun, verb, *values) if word != "")


class TextPolicy(NamedTuple):
    """The host's rules for a player's words. `names_someone(text)` is true when `text`
    carries a personal identifier, which keeps it out of what the game stores; by
    default nothing does. `command(noun, verb, *values)` is the command as a player
    types it, for messages that tell a player what to type; by default its words,
    joined by spaces.
    """

    names_someone: Callable[[str], bool] = _names_no_one
    command: Callable[..., str] = _words


def printable(text: str) -> bool:
    """Whether every character of `text` is printable ASCII."""
    return all(" " <= c <= "~" for c in text)
